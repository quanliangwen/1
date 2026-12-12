#include "be_ro_time_budget.hpp"
#include "search.hpp"
#include "ellipsoid.hpp"
#include "costfront.hpp"
#include "dominance.hpp"
#include "riskmaster.hpp"
#include "corecuts.hpp"
#include "block_mitm.hpp"
#include "block_bounds.hpp"
#include "block_schedule.hpp"
#include "convolution_tree.hpp"
#include "fft.hpp"
#include "partition.hpp"
#include "third_party/picosha2.h"
#include <array>
#include <cmath>
#include <numeric>
#include <tuple>

namespace s10 {
namespace {
constexpr double inf = std::numeric_limits<double>::infinity();
constexpr int guide_bins = 16384;

template <class T> std::vector<T> impulse(int bins) {
    std::vector<T> h(bins);
    h[0] = 1;
    return h;
}
template <class T> std::vector<T> reverse_cdf(const std::vector<T>& pdf) {
    std::vector<T> result(pdf.size());
    std::partial_sum(pdf.begin(), pdf.end(), result.rbegin());
    return result;
}
Vector negated(Vector values) {
    for (double& v : values) v = -v;
    return values;
}
Vector weights(int bins) {
    Vector result(bins);
    for (int i = 0; i < bins; ++i) result[i] = std::exp(-16. * i / bins);
    return result;
}
Freq<double> weighted_transform(Vector histogram, const Vector& weight) {
    for (std::size_t i = 0; i < weight.size(); ++i) histogram[i] *= weight[i];
    return forward(histogram);
}
double unweighted_sum(const Freq<double>& freq, const Vector& weight) {
    auto pdf = inverse(freq, false);
    for (std::size_t i = 0; i < pdf.size(); ++i) pdf[i] /= weight[i];
    return sum(pdf);
}
template <class T>
T dot(const std::vector<T>& a, const std::vector<T>& b) {
    return std::inner_product(a.begin(), a.end(), b.begin(), T(0));
}

std::string hash_text(const picosha2::hash256_one_by_one& hash) {
    std::vector<unsigned char> digest(32);
    hash.get_hash_bytes(digest.begin(), digest.end());
    return picosha2::bytes_to_hex_string(digest.begin(), digest.end());
}
std::string join(const Selection& values) {
    std::string result;
    for (int v : values) {
        if (!result.empty()) result += ',';
        result += std::to_string(v);
    }
    return result;
}
} // namespace

Search::Search(const Instance& instance, Options options, double started)
    : instance(instance), options(std::move(options)), started(started),
      deadline(started + this->options.seconds - std::min(this->options.search_flow=="be_ro_pure"?B1FinalBudget::tail(this->options.seconds):(this->options.search_flow=="quality_dual_gated"||this->options.search_flow=="adaptive_dual_gated")?120.:170., this->options.seconds * .3)),
      oracle(instance, this->options.capacity_text), model(instance, this->options.seed),
      checks(native_checks(instance.sample_count, instance.m())) {
    if(this->options.search_flow=="block_winf_dro"||this->options.search_flow=="block_winf_transport")dro=std::make_unique<WinfProduct>(instance,this->options.capacity_text);
    if(this->options.search_flow=="block_winf_transport")transport=std::make_unique<TransportCuts>(dro->shifted);
    if(this->options.search_flow=="budget_robust")budget_ro=std::make_unique<BudgetRO>(instance,this->options.capacity_text);
    if(this->options.search_flow=="dual_budget_gated"||this->options.search_flow=="cvar_budget_calibrated"||this->options.search_flow=="cvar_budget_polish") {
        calibrated=std::make_unique<CalibratedBudget>(instance,this->options.capacity_text);
        calibration_solver=std::make_unique<PoolModel>(instance,this->options.seed);
    }
    if(this->options.search_flow=="dual_budget_gated"||this->options.search_flow=="entropy_cdf_calibrated") {
        entropic=std::make_unique<EntropicModel>(instance,this->options.capacity_text);
        entropic_solver=std::make_unique<PoolModel>(instance,this->options.seed);
    }
    if(this->options.search_flow=="quality_dual_gated"||this->options.search_flow=="adaptive_dual_gated") {
        calibrated=std::make_shared<R06Budget>(instance,this->options.capacity_text);
        calibration_solver=std::make_unique<PoolModel>(instance,this->options.seed);
        entropic=std::make_unique<EntropicModel>(instance,this->options.capacity_text);
        entropic_solver=std::make_unique<PoolModel>(instance,this->options.seed);
    }
    ccmckp::Pcg64 rng(this->options.seed);
    indices = rng.integers16(static_cast<std::uint16_t>(instance.sample_count), std::size_t(instance.m()) * 60000);
}

Json Search::Candidate::json() const {
    return {{"selection", selection}, {"cost", cost}, {"certificate", certificate.json(selection)},
            {"source", source}, {"found_seconds", found_seconds}};
}

Groups Search::binary(const Vector& objective, const std::vector<LinearRow>& rows, double seconds, int count) {
    if (remaining() < 5) return {};
    const double begin = now();
    auto out = model.solve(objective, rows, std::min(seconds, remaining() - 3), count);
    ++models;
    model_seconds += now() - begin;
    return out;
}

Groups Search::mip(const Vector& weights, double rhs, std::optional<double> vcap,
                   int trust, const Selection& center, double seconds, int count) {
    std::vector<LinearRow> rows;
    if (best) rows.push_back({instance.costs, -inf, best->cost - 1e-7});
    rows.push_back({weights, -inf, rhs});
    if (vcap) rows.push_back({instance.variance, -inf, *vcap});
    if (!center.empty()) {
        Vector row(instance.n());
        for (int j : center) row[j] = 1;
        rows.push_back({std::move(row), double(instance.m() - trust), inf});
    }
    return binary(instance.costs, rows, seconds, count);
}

Selection Search::minimum(const Vector& objective) const {
    Selection s;
    for (const auto& g : instance.groups)
        s.push_back(*std::min_element(g.begin(), g.end(), [&](int a, int b) { return objective[a] < objective[b]; }));
    return s;
}

Groups Search::cost_order(const std::set<Selection>& selections) const {
    std::vector<std::pair<double, Selection>> keyed;
    for (const auto& s : selections) keyed.emplace_back(instance.cost_of(s), s);
    std::sort(keyed.begin(), keyed.end());
    Groups result;
    for (auto& entry : keyed) result.push_back(std::move(entry.second));
    return result;
}

double Search::accept(const Selection& s, std::string source, const Certificate& c) {
    if (!c.accepted()) throw std::logic_error("Raw .99 certificate required");
    Candidate record{s, instance.cost_of(s), c, std::move(source), now() - started};
    const double p = c.probability();
    pool.insert_or_assign(s, record);
    decisions[s] = p;
    if (!best || record.cost < best->cost - 1e-8) {
        best = record;
        events.push_back({{"event", "raw_certified_incumbent"}, {"cost", record.cost},
                          {"elapsed", record.found_seconds}, {"source", record.source}});
        if (now() - last_save > 10) save("running");
    }
    return p;
}

std::pair<double, double> Search::float_bounds(const Selection& selection, int bins) {
    const auto weight = weights(bins);
    double bounds[2] = {};
    for (int i = 0; i < 2; ++i) {
        Freq<double> freq(bins + 1, 1);
        for (int j : selection) {
            const auto& indices = search_oracle().quantized(j, bins, i == 0);
            Vector h(bins);
            for (int k : indices) if (k < bins) h[k] += 1;
            for (double& v : h) v /= indices.size();
            multiply(freq, weighted_transform(std::move(h), weight));
        }
        bounds[i] = unweighted_sum(freq, weight);
    }
    return {bounds[0], bounds[1]};
}

double Search::native_check(const Selection& s, const std::string& source) {
    instance.validate(s);
    if (auto it = pool.find(s); it != pool.end()) return it->second.certificate.probability();
    if (remaining() < 5) return 0;
    if (auto it = decisions.find(s); it != decisions.end()) return it->second;
    if(transport&&transport->excludes(s,source))return decisions[s]=0; // exclusion sentinel, never a probability estimate
    if (const auto c = search_oracle().certify_integer_lattice(s)) {
        if (c->accepted()) return accept(s, source, *c);
        if (!c->infeasible()) throw std::logic_error("Lattice point certificate must decide");
        infeasible_proofs.insert_or_assign(s, *c);
        if (transport) transport->add_native(s, *c);
        return decisions[s] = c->probability();
    }
    for (int bins : {1024, 4096, 16384, 65536, 262144, 1048576}) {
        if (remaining() < 5 || (bins >= 262144 && remaining() < 45)) break;
        const auto [lo, hi] = float_bounds(s, bins);
        if (hi < .99 - 1e-7 || lo >= .99 + 1e-8 || bins >= 262144) {
            const auto c = search_oracle().certify(s, bins);
            if (c.infeasible()) {
                infeasible_proofs.insert_or_assign(s,c);
                if(transport)transport->add_native(s,c);
                return decisions[s] = c.probability();
            }
            if (c.accepted() && (lo >= .99 + 1e-8 || bins >= 262144)) return accept(s, source, c);
        }
    }
    return decisions[s] = 0;
}

void Search::init_frontier() {
    const auto& work=search_data();
    const auto minmu = minimum(work.mean), mincost = minimum(instance.costs);
    const auto variance = [&](const Selection& s) {
        Vector terms;
        for (int j : s) terms.push_back(instance.variance[j]);
        return sum(terms);
    };
    const double v0 = std::max(1e-9, variance(minmu)), v1 = std::max(2 * v0, variance(mincost));
    frontier_candidates = {minmu, mincost};
    for (int i = 0; i < 20 && remaining() >= 20; ++i) {
        const double v = i == 0 ? v0 * .5 : i == 19 ? v1 * 1.5 :
            std::pow(10., std::log10(v0 * .5) + (std::log10(v1 * 1.5) - std::log10(v0 * .5)) / 19 * i);
        const auto proposals = mip(work.mean, options.capacity - 2.4 * std::sqrt(v), v, 0, {}, 2, 4);
        frontier_candidates.insert(proposals.begin(), proposals.end());
    }
    for (const auto& s : cost_order(frontier_candidates)) native_check(s, "independent_mean_variance_frontier");
    Vector low_risk = work.mean;
    for (int j = 0; j < instance.n(); ++j) low_risk[j] += 3 * instance.sd[j];
    if (!best) {
        const double max_cost = *std::max_element(instance.costs.begin(), instance.costs.end());
        auto proposals = binary(low_risk, {{instance.costs, -inf, max_cost * instance.m()}}, 3, 8);
        const auto score = [&](const Selection& s) {
            Vector values;
            for (int j : s) values.push_back(low_risk[j]);
            return std::make_tuple(sum(values), instance.cost_of(s), s);
        };
        std::sort(proposals.begin(), proposals.end(), [&](const auto& a, const auto& b) { return score(a) < score(b); });
        for (const auto& s : proposals) {
            native_check(s, "original_low_risk_fallback");
            if (best) break;
        }
    }
    const double end = std::min(deadline - 20, now() + std::min(100., options.seconds * .2));
    auto center = minimum(low_risk);
    native_check(center, "raw_sample_low_risk_anchor");
    for (double level : {.9999, .999, .997, .995, .993, .992, .991, .9901}) {
        if (now() > end) break;
        for (int i = 0; i < 2 && now() <= end; ++i) {
            auto [p, w] = gradients(center);
            auto incumbent = std::move(best);
            best.reset();
            const auto proposals = mip(negated(w), p - level, {}, std::min(16, instance.m()), center, .7, 4);
            best = std::move(incumbent);
            for (const auto& q : proposals) {
                if (now() > end) break;
                native_check(q, "unconstrained_cost_risk_portfolio");
            }
            const Candidate* eligible = nullptr;
            // The original visits all accepted records here and caches their CDF scores.
            for (const auto& [s, record] : pool)
                if (guide_probability(s) >= level &&
                    (!eligible || std::tie(record.cost, s) < std::tie(eligible->cost, eligible->selection)))
                    eligible = &record;
            if (eligible) center = eligible->selection;
        }
    }
}

std::vector<Vector> Search::histograms(int bins, double delta) const {
    std::vector<Vector> result;
    for (const auto& samples : search_data().samples) {
        Vector h(bins);
        int top = 0;
        for (double x : samples) {
            const double scaled = std::nearbyint(x / options.capacity * bins);
            const int idx = scaled >= bins ? bins : static_cast<int>(scaled);
            if (idx < bins) h[idx] += 1;
            top = std::max(top, idx);
        }
        for (double& v : h) v /= samples.size();
        double left = delta;
        for (double& v : h) {
            if (v == 0) continue;
            const double moved = std::min(left, v);
            v -= moved;
            left -= moved;
            if (left <= 1e-15) break;
        }
        if (top < bins) h[top] += delta - left;
        result.push_back(std::move(h));
    }
    return result;
}

std::pair<double, Vector> Search::gradients(const Selection& s) {
    if (guide_hist.empty()) guide_hist = histograms(guide_bins, 0);
    const int m = instance.m();
    std::vector<Vector> pref{impulse<double>(guide_bins)}, suff(m + 1);
    suff[m] = pref.front();
    for (int j : s) pref.push_back(convolve(pref.back(), guide_hist[j]));
    for (int g = m - 1; g >= 0; --g) suff[g] = convolve(guide_hist[s[g]], suff[g + 1]);
    const double p = sum(pref.back());
    Vector w(instance.n());
    for (int g = 0; g < m; ++g) {
        const auto cdf = reverse_cdf(convolve(pref[g], suff[g + 1]));
        for (int j : instance.groups[g]) w[j] = dot(guide_hist[j], cdf) - p;
    }
    return {p, std::move(w)};
}

double Search::guide_probability(const Selection& s) {
    if (auto it = guide_cache.find(s); it != guide_cache.end()) return it->second;
    if (guide_fft.empty()) {
        if (guide_hist.empty()) gradients(s);
        guide_weight = weights(guide_bins);
        for (const auto& h : guide_hist) guide_fft.push_back(weighted_transform(h, guide_weight));
    }
    Freq<double> freq(guide_bins + 1, 1);
    for (int j : s) multiply(freq, guide_fft[j]);
    return guide_cache[s] = std::clamp(unweighted_sum(freq, guide_weight), 0., 1.);
}

void Search::local_search(double seconds) {
    if (!best) return;
    const double end = std::min(deadline - 10, now() + seconds);
    std::set<Selection> queue{best->selection}, visited;
    for (const auto& s : frontier_candidates)
        if (instance.cost_of(s) < best->cost && guide_probability(s) >= .975) queue.insert(s);
    const auto priority = [&](const Selection& s) {
        return instance.cost_of(s) + std::max(0., .99 + .00015 - guide_probability(s)) * best->cost * 25;
    };
    const auto better = [&](const Selection& a, const Selection& b) {
        return std::make_pair(priority(a), a) < std::make_pair(priority(b), b);
    };
    int rounds = 0;
    while (now() < end && !queue.empty() && rounds < 100) {
        const auto it = std::min_element(queue.begin(), queue.end(), better);
        const auto center = *it;
        queue.erase(it);
        if (!visited.insert(center).second) continue;
        ++rounds;
        auto [p, w] = gradients(center);
        w = negated(std::move(w));
        std::set<Selection> proposals;
        for (int trust : {2, 4, 8, 16}) {
            if (now() > end) break;
            for (double target : {.975, .98, .985, .988, .9901, .992, .995, .999}) {
                if (now() > end) break;
                target = std::min(.99995, target + .99 - .99);
                const auto rows = mip(w, p - target, {}, trust, center, .5, 4);
                proposals.insert(rows.begin(), rows.end());
            }
        }
        const double old = best->cost;
        for (const auto& q : cost_order(proposals)) {
            if (now() > end) break;
            if (instance.cost_of(q) >= best->cost - 1e-8) continue;
            const double prob = guide_probability(q);
            if (prob >= .99 - .00035 && !decisions.count(q)) native_check(q, "CDF_sequential_local_model");
            if (!visited.count(q) && prob >= .982) queue.insert(q);
        }
        if (best->cost < old) queue.insert(best->selection);
        if (queue.size() > 100) {
            Groups ordered(queue.begin(), queue.end());
            std::sort(ordered.begin(), ordered.end(), better);
            queue = {ordered.begin(), ordered.begin() + 100};
        }
    }
    locals.push_back({{"rounds", rounds}, {"visited", visited.size()},
                      {"pending", queue.size()}, {"unique_guides", guide_cache.size()}});
}
std::vector<Search::HalfState> Search::prune(std::vector<HalfState> states) const {
    const int width = std::max(1024, std::min(4096, (40960 / instance.m()) / 512 * 512));
    if (states.size() <= static_cast<std::size_t>(width)) return states;
    const auto bounds = std::minmax_element(states.begin(), states.end(), [](const auto& a, const auto& b) {
        return a.cost < b.cost;
    });
    const double low = bounds.first->cost, range = std::max(1e-9, bounds.second->cost - low);
    Selection buckets, order(states.size());
    for (const auto& s : states) buckets.push_back(std::min(511, int((s.cost - low) / range * 512)));
    std::iota(order.begin(), order.end(), 0);
    std::array<int, 512> counts{};
    std::vector<bool> seen(states.size());
    std::vector<HalfState> result;
    const auto take = [&](int field, int maximum) {
        std::sort(order.begin(), order.end(), [&](int a, int b) {
            const auto key = [&](int k) {
                const auto& s = states[k];
                return std::make_tuple(buckets[k], field == 1 ? -s.p0 : field == 2 ? -s.p1 : 0.f, s.cost, k);
            };
            return key(a) < key(b);
        });
        for (int k : order) {
            if (seen[k] || counts[buckets[k]] >= maximum) continue;
            seen[k] = true;
            ++counts[buckets[k]];
            result.push_back(std::move(states[k]));
        }
    };
    const int slots = width / 512;
    take(0, 1);
    take(1, std::max(2, (slots + 1) / 2));
    take(2, slots);
    if (result.size() > static_cast<std::size_t>(width)) result.resize(width);
    return result;
}

std::vector<Search::HalfState> Search::build_half(const Selection& groups, const Selection& other,
        const std::vector<std::vector<float>>& hist) {
    constexpr int bins = 512;
    const double cap = best->cost;
    const auto minimum_cost = [&](int g) {
        double c = inf;
        for (int j : instance.groups[g]) c = std::min(c, instance.costs[j]);
        return c;
    };
    double rest_min = 0;
    for (int g : other) rest_min += minimum_cost(g);
    std::vector<Vector> suffix(groups.size() + 1);
    suffix.back() = impulse<double>(bins);
    Vector min_suffix(groups.size() + 1);
    for (std::size_t k = groups.size(); k-- > 0;) {
        const int g = groups[k];
        std::vector<float> cdf(bins);
        for (int j : instance.groups[g]) {
            float cumulative = 0;
            for (int b = 0; b < bins; ++b) {
                cumulative += hist[j][b];
                cdf[b] = std::max(cdf[b], cumulative);
            }
        }
        for (int b = bins - 1; b > 0; --b) cdf[b] -= cdf[b - 1];
        suffix[k] = convolve(Vector(cdf.begin(), cdf.end()), suffix[k + 1]);
        min_suffix[k] = min_suffix[k + 1] + minimum_cost(g);
    }
    // Frozen S10 never sets the optional second anchor.
    auto completed = impulse<double>(bins);
    for (int g : other) {
        const auto& row = hist[best->selection[g]];
        completed = convolve(completed, Vector(row.begin(), row.end()));
    }
    std::vector<HalfState> states{{0., 1.f, 1.f, impulse<float>(bins), Selection(instance.m(), -1)}};
    for (std::size_t depth = 0; depth < groups.size(); ++depth) {
        if (remaining() < 5) return {};
        const int g = groups[depth];
        const auto tail = reverse_cdf(convolve(suffix[depth + 1], completed));
        const std::vector<float> cdf(tail.begin(), tail.end());
        const auto& items = instance.groups[g];
        std::vector<Freq<float>> spectra;
        for (int j : items) spectra.push_back(forward(hist[j]));
        std::vector<HalfState> next;
        for (std::size_t i = 0; i < states.size(); ++i) {
            if (i % 64 == 0 && remaining() < 5) return {};
            const auto& state = states[i];
            const auto parent = forward(state.pdf);
            for (std::size_t k = 0; k < items.size(); ++k) {
                const int j = items[k];
                const double cost = state.cost + instance.costs[j];
                if (cost >= cap - rest_min - min_suffix[depth + 1] - 1e-8) continue;
                auto freq = parent;
                multiply(freq, spectra[k]);
                auto pdf = inverse(freq, true);
                const float p = std::clamp(dot(pdf, cdf), 0.f, 1.f);
                auto selection = state.selection;
                selection[g] = j;
                next.push_back({cost, p, p, std::move(pdf), std::move(selection)});
            }
        }
        if (next.empty()) return {};
        states = prune(std::move(next));
    }
    return states;
}

void Search::matching(double delta, const Selection& left, const Selection& right) {
    constexpr int bins = 512;
    std::vector<std::vector<float>> hist;
    for (const auto& row : histograms(bins, delta)) hist.emplace_back(row.begin(), row.end());
    const auto a = build_half(left, right, hist);
    if (a.empty()) return;
    const auto b = build_half(right, left, hist);
    if (b.empty()) return;
    Vector reversed_cdf(bins * b.size());
    for (std::size_t j = 0; j < b.size(); ++j) {
        double p = 0;
        for (int k = 0; k < bins; ++k) {
            p += b[j].pdf[k];
            reversed_cdf[(bins - k - 1) * b.size() + j] = p;
        }
    }
    struct Proposal { std::size_t a, b; double probability, cost; };
    std::vector<Proposal> proposals;
    std::set<std::pair<std::size_t, std::size_t>> seen;
    const double cap = best->cost;
    for (std::size_t first = 0; first < a.size(); first += 64) {
        if (remaining() < 5) break;
        const std::size_t last = std::min(first + 64, a.size()), width = b.size();
        Vector probabilities((last - first) * width), costs(probabilities.size());
        for (std::size_t i = first; i < last; ++i) {
            double* row = probabilities.data() + (i - first) * width;
            for (int k = 0; k < bins; ++k) {
                const double mass = a[i].pdf[k];
                const double* cdf = reversed_cdf.data() + k * width;
                for (std::size_t j = 0; j < width; ++j) row[j] += mass * cdf[j];
            }
            for (std::size_t j = 0; j < width; ++j) {
                row[j] = std::clamp(row[j], 0., 1.);
                costs[(i - first) * width + j] = a[i].cost + b[j].cost;
            }
        }
        for (double fraction : {0., .001, .0025, .005, .01, .02, .03, .05}) {
            Vector scores(costs.size(), -inf);
            int count = 0;
            for (std::size_t k = 0; k < costs.size(); ++k) {
                if (costs[k] >= cap * (1 - fraction) - 1e-8) continue;
                scores[k] = probabilities[k];
                ++count;
            }
            if (count == 0) continue;
            Selection order(scores.size());
            std::iota(order.begin(), order.end(), 0);
            const int split = static_cast<int>(order.size()) - std::min(48, count);
            partition_indices(scores, order.data(), static_cast<int>(order.size()), split);
            for (std::size_t pos = split; pos < order.size(); ++pos) {
                const std::size_t k = order[pos], i = first + k / width, j = k % width;
                if (seen.emplace(i, j).second) proposals.push_back({i, j, probabilities[k], costs[k]});
            }
        }
    }
    std::stable_sort(proposals.begin(), proposals.end(), [](const Proposal& a, const Proposal& b) {
        return std::make_pair(-a.probability, a.cost) < std::make_pair(-b.probability, b.cost);
    });
    const std::string source = "robust_mitm_delta" + Json(delta).dump() + "_left" + join(left);
    int checked = 0;
    for (const auto& q : proposals) {
        if (remaining() < 3 || checked >= 1800) break;
        if (q.probability < .975) continue;
        auto s = a[q.a].selection;
        for (int g : right) s[g] = b[q.b].selection[g];
        native_check(s, source);
        ++checked;
    }
    matches.push_back({{"delta", delta}, {"left", left}, {"right", right}, {"left_states", a.size()},
        {"right_states", b.size()}, {"pair_count", a.size() * b.size()}, {"shortlist", proposals.size()},
        {"checked", checked}, {"remaining", remaining()}});
    save("running");
}

Json Search::shortlist() const {
    std::vector<const Candidate*> ordered;
    for (const auto& entry : pool) ordered.push_back(&entry.second);
    std::sort(ordered.begin(), ordered.end(), [](const auto* a, const auto* b) {
        return std::tie(a->cost, a->selection) < std::tie(b->cost, b->selection);
    });
    Json result = Json::array();
    if (ordered.empty()) return result;
    const auto score = [&](const Candidate* c) {
        const auto it = guide_cache.find(c->selection);
        return it != guide_cache.end() ? it->second : c->certificate.probability();
    };
    std::set<const Candidate*> keep;
    for (std::size_t i = 0; i < std::min<std::size_t>(32, ordered.size()); ++i) keep.insert(ordered[i]);
    const auto cover = [&](double start, double stop, double step) {
        const int n = static_cast<int>(std::ceil((stop - start) / step));
        const double increment = (start + step) - start;
        for (int i = 0; i < n; ++i) {
            const double level = start + i * increment;
            const auto it = std::find_if(ordered.begin(), ordered.end(), [&](const auto* c) { return score(c) >= level; });
            if (it != ordered.end()) keep.insert(*it);
        }
    };
    cover(.80, .975, .005);
    cover(.975, 1., .00025);
    const auto spacing = std::min<std::size_t>(24, ordered.size());
    if (spacing == 1) keep.insert(ordered[0]);
    else {
        for (std::size_t i = 0; i + 1 < spacing; ++i)
            keep.insert(ordered[std::size_t(i * (double(ordered.size() - 1) / (spacing - 1)))]);
        keep.insert(ordered.back());
    }
    auto high = ordered;
    std::stable_sort(high.begin(), high.end(), [&](const auto* a, const auto* b) {
        return std::make_pair(-score(a), a->cost) < std::make_pair(-score(b), b->cost);
    });
    for (std::size_t i = 0; i < std::min<std::size_t>(8, high.size()); ++i) keep.insert(high[i]);
    for (const auto* c : ordered) {
        if (!keep.count(c)) continue;
        auto record = c->json();
        record["ordering_score"] = score(c);
        result.push_back(std::move(record));
    }
    return result;
}

void Search::final_check() {
    const auto& c = best->certificate;
    const auto pair = search_oracle().count(best->selection, c.bins, true);
    if (pair.first != c.lower || pair.second != c.denominator) throw std::logic_error("Integer recount mismatch");
    recomputed = true;
}

Json Search::save(const std::string& status) {
    last_save = now();
    picosha2::hash256_one_by_one digest;
    for (const auto& [s, r] : pool) {
        const auto encoded = Json::array({s, r.cost, r.certificate.lower.get_str(), r.certificate.denominator.get_str()}).dump();
        digest.process(encoded.begin(), encoded.end());
    }
    digest.finish();
    Json proofs=Json::array();
    for(const auto& entry:infeasible_proofs) proofs.push_back(entry.second.json(entry.first));
    Json selected;
    if (best) {
        selected = best->json();
        selected["probability"] = best->certificate.probability();
        selected["probability_evaluator"] = selected["certificate"]["method"];
        if (recomputed) selected["final_exact_recomputed"] = true;
    }
    Json data = {{"schema", "CCMCKP_S10_raw_constraint_portfolio"}, {"status", status}, {"seed", options.seed},
        {"instance", instance.name}, {"capacity", options.capacity}, {"selected", selected},
        {"candidate_shortlist", status == "completed" ? (options.search_flow=="be_ro_pure"?be_ro_final_shortlist():shortlist()) : Json::array()},
        {"raw_certified_pool_count", pool.size()}, {"raw_pool_sha256", hash_text(digest)},
        {"events", events}, {"models", models}, {"model_seconds", model_seconds}, {"match_history", matches},
        {"block_history",block_history},{"local_history", locals}, {"ellipsoid_history", ellipsoid_history},
        {"native_infeasible_proofs",proofs},{"dominance_cuts",dominance_cuts},
        {"search_flow", options.search_flow}, {"exhaustive", nullptr}, {"ordering_metadata", Json::array()},
        {"auxiliary_grid", nullptr}, {"certificate_calls", oracle.calls}, {"certificate_seconds", oracle.seconds},
        {"runtime_before_save", now() - started},
        {"config", {{"nominal_CL", .99}, {"raw_threshold", ".99"}, {"all_original_samples", true},
            {"tail_hard_gate", false}, {"tail_changes_to_input", false}, {"tail_use", "removed_entirely"},
            {"real_probability_reporting", false}, {"sampling_population", "all_L_samples"},
            {"no_dist_metadata_in_optimizer", true}, {"no_cross_run_solutions", true},
            {"search_budget", options.seconds}, {"validation_outside_search_clock", false}, {"LSS_reserve_seconds", std::min(170.,options.seconds*.3)}, {"deadline_clock", "launch_to_exit_total_wall"},
            {"ellipsoid_is_final_constraint", false}, {"ellipsoid_gamma", options.ellipsoid_gamma},
            {"ellipsoid_slice", options.ellipsoid_slice},
            {"ellipsoid_variance_definition", "unchanged_instance_variance_ddof0"},
            {"ellipsoid_radius_is_probability_guarantee", false}}}};
    data["certificate_scope"]=dro?"exact_worst_case_shifted_product_probability":"nominal_empirical_product_probability";
    data["DRO_model"]=dro?dro->metadata:Json(nullptr);
    data["search_certificate_calls"]=search_oracle().calls;
    data["search_certificate_seconds"]=search_oracle().seconds;
    data["DRO_transport_statistics"]=transport?transport->statistics():Json(nullptr);
    data["DRO_transport_prunes"]=transport?transport->evidence():Json::array();
    data["budget_RO_model"]=budget_ro?budget_ro->metadata:Json(nullptr);
    data["budget_RO_proposals"]=budget_ro?budget_ro->proposals:Json::array();
    data["budget_RO_subproblems"]=budget_ro?budget_ro->subproblems:Json::array();
    data["budget_RO_statistics"]=budget_ro?budget_ro->statistics():Json(nullptr);
    data["adaptive_RO_model"]=calibrated?calibrated->metadata:Json(nullptr);
    data["adaptive_RO_proposals"]=calibrated?calibrated->proposals:Json::array();
    data["adaptive_RO_queries"]=calibrated?calibrated->queries:Json::array();
    data["adaptive_RO_cost_cuts"]=calibrated?calibrated->cost_cuts:Json::array();
    data["adaptive_RO_incumbents"]=calibrated?calibrated->incumbents:Json::array();
    data["adaptive_RO_statistics"]=calibrated?calibrated->statistics():Json(nullptr);
    if(calibrated){
        double maximum=0;for(const auto& q:pool)maximum=std::max(maximum,q.second.certificate.probability());
        data["stage1_model"]={{"deviation_type","empirical_ES95"},{"gamma_max_exact",calibrated->gamma_max.get_str()},{"preparation_seconds",calibrated->preparation_seconds}};
        data["stage2_ro_candidates"]=calibrated->statistics();
        data["stage3_internal_cdf_and_polish"]={{"ro_passed_native_cdf_count",pool.size()},{"best_ro_native_cdf_cost",best?Json(best->cost):Json(nullptr)},
            {"max_ro_native_cdf_prob",pool.empty()?Json(nullptr):Json(maximum)},{"polish_seeds_used",0},{"polish_seconds",0},{"post_polish_passed_native_cdf_count",0}};
    }
    data["entropic_model"]=entropic?entropic->metadata:Json(nullptr);
    data["entropic_proposals"]=entropic?entropic->proposals:Json::array();
    data["entropic_queries"]=entropic?entropic->queries:Json::array();
    data["entropic_cost_cuts"]=entropic?entropic->cost_cuts:Json::array();
    data["entropic_incumbents"]=entropic?entropic->incumbents:Json::array();
    data["entropic_statistics"]=entropic?entropic->statistics():Json(nullptr);
    if(entropic){
        double maximum=0;for(const auto& q:pool)maximum=std::max(maximum,q.second.certificate.probability());
        data["stage1_model"]={{"deviation_type","directed_interval_entropic_risk"},{"tables_prepared",entropic->tables.size()},{"preparation_seconds",entropic->preparation_seconds}};
        data["stage2_ro_candidates"]=entropic->statistics();
        data["stage3_internal_cdf_and_polish"]={{"ro_passed_native_cdf_count",pool.size()},{"best_ro_native_cdf_cost",best?Json(best->cost):Json(nullptr)},
            {"max_ro_native_cdf_prob",pool.empty()?Json(nullptr):Json(maximum)},{"polish_seeds_used",0},{"polish_seconds",0},{"post_polish_passed_native_cdf_count",0}};
    }
    if(dro&&best)data["selected_transport_shift_rational"]=dro->shift(best->selection).get_str();
    r04_save_fields(data);
    r05_save_fields(data);
    r06_save_fields(data);
    r07_save_fields(data);
    be_ro_save_fields(data);
    write_json(options.output, data);
    return data;
}

void Search::dominance_search() {
    if(!best || remaining()<5)return;
    const double table_started=now();
    DominanceTable table(instance);
    const bool core_enabled=options.search_flow=="ellipsoid_corecuts";
    const bool moment_enabled=options.search_flow=="ellipsoid_momentbound"||core_enabled;
    const bool costfirst=options.search_flow=="ellipsoid_costpriority"||moment_enabled;
    RiskDominanceMaster master(instance,options.seed,options.ellipsoid_gamma,best->selection,costfirst,moment_enabled?options.capacity_text:"");
    std::unique_ptr<CoreExtractor> cores;
    if(core_enabled)cores=std::make_unique<CoreExtractor>(instance,options.capacity_text);
    const auto add_proof_cut=[&](const Selection& s,const Certificate& c) {
        if(!c.infeasible())throw std::logic_error("A complete upper-bound infeasibility proof is required");
        const auto groups=table.worse_sets(s);
        if(cores) {
            const auto core=cores->reduce(s,c);
            if(core.groups.size()<std::size_t(instance.m())) {
                if(master.add_core_cut(groups,core.groups))dominance_cuts.push_back({{"selection",s},{"worse_sets",groups},{"certificate",c.json(s)},
                    {"core_groups",core.groups},{"core_certificate",core.certificate.json(s)},
                    {"rhs",int(core.groups.size())-1},{"elapsed",now()-started},
                    {"proof_type","exact_empirical_quantile_lower_envelope_core"},
                    {"core_grid",1024},{"core_attempts",core.attempts},{"core_seconds",core.seconds},{"core_timed_out",core.timed_out}});
                return;
            }
        }
        if(master.add_dominance_cut(groups)) {
            dominance_cuts.push_back({{"selection",s},{"worse_sets",groups},{"certificate",c.json(s)},
                {"rhs",instance.m()-1},{"elapsed",now()-started},
                {"proof_type","exact_empirical_FOSD_quantile_coupling"}});
        }
    };
    for(const auto& entry:decisions)master.exclude_processed(entry.first);
    for(const auto& entry:infeasible_proofs)add_proof_cut(entry.first,entry.second);
    ellipsoid_history.push_back({{"event","dominance_master_initialized"},{"risk_objective",!costfirst},{"cost_primary_objective",costfirst},{"necessary_mean_bound",master.necessary_mean_bound_specification()},{"objective_order",costfirst?"cost_then_ellipsoid_risk":"ellipsoid_risk_only"},
        {"native_SOC",true},{"hard_risk_capacity_constraint",false},{"risk_cap",nullptr},
        {"self_generated_start",best->selection},{"initial_dominance_cuts",master.dominance_cut_count()},
        {"core_cut_generation_enabled",core_enabled},{"core_extraction_total_budget",40},{"core_extraction_per_proof_budget",2},{"table_and_master_seconds",now()-table_started},{"LSS_is_only_final_acceptance",true},
        {"FOSD_domain","independent_uniform_empirical_marginals"}});
    while(remaining()>=5) {
        const double bound=best->cost-1e-7;master.set_cost_bound(bound);
        auto q=master.next_candidate(std::min(options.ellipsoid_slice,remaining()-3));
        auto r=q.json();r["bound_scope"]=costfirst?"multiobjective_bound_unavailable_no_CCMCKP_global_bound":"unvisited_native_ellipsoid_risk_only_not_CCMCKP_cost";
        r["event"]="candidate_query";r["candidate_cost_bound"]=bound;r["elapsed"]=now()-started;
        if(q.has_candidate) {
            const double old=best->cost,begin=now();
            r["shared_check_return"]=native_check(q.selection,"ellipsoid_dominance_candidate");
            r["shared_check_seconds"]=now()-begin;r["raw_certificate_accepted"]=pool.count(q.selection)!=0;
            r["incumbent_improved"]=best->cost<old-1e-8;
            if(auto proof=infeasible_proofs.find(q.selection);proof!=infeasible_proofs.end())add_proof_cut(proof->first,proof->second);
            if(decisions.count(q.selection))r["new_enumeration_exclusion"]=master.exclude_processed(q.selection);
            else {r["evaluation_unfinished"]=true;ellipsoid_history.push_back(r);break;}
        }
        r["dominance_cut_count"]=master.dominance_cut_count();r["core_cut_count"]=master.core_cut_count();r["core_total_seconds"]=cores?cores->spent:0;ellipsoid_history.push_back(r);
        if(now()-last_save>10)save("running");
        if(q.exhausted)break;
    }
}

void Search::costfront_search() {
    if(!best || remaining()<5) return;
    // The risk cap is constructed solely from this run's data and initial incumbent.
    const double cap=std::max(options.capacity,ellipsoid_risk(instance,best->selection,options.ellipsoid_gamma));
    const Selection self_start=best->selection;
    CostFrontMaster master(instance,options.seed,options.ellipsoid_gamma,cap,self_start);
    for(const auto& entry:decisions) master.exclude_processed(entry.first);
    ellipsoid_history.push_back({{"event","costfront_initialized"},{"risk_cap",cap},
        {"self_generated_start",self_start},{"cost_objective",true},{"native_SOC",true},
        {"LSS_is_only_final_acceptance",true},{"proposal_domain_is_not_all_LSS_feasible_solutions",true}});
    while(remaining()>=5) {
        const double bound=best->cost-1e-7;master.set_cost_bound(bound);
        auto q=master.next_candidate(std::min(options.ellipsoid_slice,remaining()-3));
        auto r=q.json();r["bound_scope"]="cost_in_unvisited_ellipsoid_proposal_domain_only";
        r["event"]="candidate_query";r["risk_cap"]=cap;r["candidate_cost_bound"]=bound;r["elapsed"]=now()-started;
        if(q.has_candidate) {
            const double old=best->cost,begin=now();
            const auto p=native_check(q.selection,"ellipsoid_costfront_candidate");
            r["shared_check_seconds"]=now()-begin;r["shared_check_return"]=p;
            r["raw_certificate_accepted"]=pool.count(q.selection)!=0;
            r["incumbent_improved"]=best->cost<old-1e-8;
            if(decisions.count(q.selection))r["new_enumeration_exclusion"]=master.exclude_processed(q.selection);
            else {r["evaluation_unfinished"]=true;ellipsoid_history.push_back(r);break;}
        }
        ellipsoid_history.push_back(r);
        if(now()-last_save>10)save("running");
        if(q.exhausted)break;
    }
}

void Search::ellipsoid_search() {
    if (remaining() < 5) {
        ellipsoid_history.push_back({{"event", "no_work_budget_after_common_initialization"}});
        return;
    }
    EllipsoidMaster master(instance, options.seed, options.ellipsoid_gamma);
    for (const auto& entry : decisions) master.exclude_processed(entry.first);
    if (best) master.add_support_cut(best->selection);
    Vector maximum_costs;
    for (const auto& group : instance.groups) {
        double c = -inf;
        for (int j : group) c = std::max(c, instance.costs[j]);
        maximum_costs.push_back(c);
    }
    const double nonbinding_bound = sum(maximum_costs);
    ellipsoid_history.push_back({{"event", "master_initialized"},
        {"gamma", options.ellipsoid_gamma}, {"initial_cuts", master.cut_count()},
        {"shared_processed_exclusions", master.excluded_count()},
        {"hard_ellipsoid_capacity_constraint", false},
        {"cost_improvement_margin", 1e-7},
        {"exclusion_semantics", "processed_vector_enumeration_not_probability_infeasibility_cut"}});
    while (remaining() >= 5) {
        const double bound = best ? best->cost - 1e-7 : nonbinding_bound;
        master.set_cost_bound(bound);
        auto query = master.next_candidate(std::min(options.ellipsoid_slice, remaining() - 3));
        auto record = query.json();
        record["event"] = "candidate_query";
        record["candidate_cost_bound"] = bound;
        record["elapsed"] = now() - started;
        record["support_cut_count"] = master.cut_count();
        if (!query.has_candidate) {
            record["exclusion_count"] = master.excluded_count();
            ellipsoid_history.push_back(std::move(record));
            if (query.exhausted) break;
            continue;
        }
        const auto& s = query.selection;
        instance.validate(s);
        const double old = best ? best->cost : inf;
        const double check_started = now();
        const int prior_calls = oracle.calls;
        // All acceptance, grid refinement and cache behavior remain in the shared evaluator.
        const double p = native_check(s, "ellipsoid_oa_candidate");
        record["shared_check_seconds"] = now() - check_started;
        record["certificate_calls_added"] = oracle.calls - prior_calls;
        record["shared_check_return"] = p;
        record["raw_certificate_accepted"] = pool.count(s) != 0;
        record["incumbent_improved"] = best && best->cost < old - 1e-8;
        record["shared_processed"] = decisions.count(s) != 0;
        // A negative/undecided cached result is not promoted to a proof of infeasibility.
        if (decisions.count(s)) {
            record["new_enumeration_exclusion"] = master.exclude_processed(s);
        } else {
            record["new_enumeration_exclusion"] = false;
            record["evaluation_unfinished"] = true;
        }
        record["exclusion_count"] = master.excluded_count();
        ellipsoid_history.push_back(std::move(record));
        if (now() - last_save > 10) save("running");
        if (!decisions.count(s)) break;
        if (query.exhausted) break;
    }
}

Json Search::run() {
    try { return run_impl(); }
    catch (const BudgetExpired&) {
        events.push_back({{"event","search_phase_deadline"},{"elapsed",now()-started},
            {"partial_evaluation_is_not_a_probability",true}});
        return save("completed");
    }
}


void Search::block_search() {
    if(!best||remaining()<15)return;
    const double original_deadline=phase_deadline;
    const int bins=4096;
    std::vector<Vector> hist(instance.n(),Vector(bins));
    for(int j=0;j<instance.n();++j) {
        check_budget();
        for(int k:oracle.quantized(j,bins,false))if(k<bins)hist[j][k]+=1./instance.sample_count;
    }
    ConvolutionTree tree(hist,best->selection);
    BlockBounds bounds(instance,options.capacity_text);
    std::set<Selection> visited;
    int anchors=0,total_checks=0,total_pairs=0;
    const double initial_cost=best->cost;
    while(remaining()>40 && anchors<12) {
        // Fresh best first, followed by same-run cheapest and high-margin anchors.
        Selection center;
        if(!visited.count(best->selection))center=best->selection;
        else {
            std::vector<const Candidate*> choices;
            for(const auto& entry:pool)if(!visited.count(entry.first))choices.push_back(&entry.second);
            if(choices.empty())break;
            const bool margin=anchors%2==0;
            std::sort(choices.begin(),choices.end(),[&](auto a,auto b){
                if(margin&&a->certificate.probability()!=b->certificate.probability())return a->certificate.probability()>b->certificate.probability();
                return std::tie(a->cost,a->selection)<std::tie(b->cost,b->selection);
            });center=choices.front()->selection;
        }
        visited.insert(center);++anchors;
        const double anchor_start=now();
        // Each anchor gets a bounded slice; all slices share the original clock.
        phase_deadline=std::min(original_deadline-30,anchor_start+75);
        try {
            tree.update(center);
            auto gradient=gradients(center).second;
            auto schedule=block_schedule(instance,center,gradient);
            int blocks=0;
            for(const auto& block:schedule) {
                check_budget();double before=best->cost;
                Json row={{"anchor",center},{"block",block},{"best_before",before},{"delta",0},{"quantization","floor_ranking_only"}};
                if(blocks<8) {
                    row["bound"]=bounds.prove(center,block,before);
                    std::string status=row["bound"]["status"];
                    if(status=="cost_infeasible"||status=="integer_probability_infeasible") {
                        row["pruned"]=true;block_history.push_back(std::move(row));++blocks;continue;
                    }
                }
                const double begin=now();
                int cut=block.size()/2;
                Selection left(block.begin(),block.begin()+cut),right(block.begin()+cut,block.end());
                auto a=block_half(instance,left,hist),b=block_half(instance,right,hist);
                auto pairs=block_scores(a,b,tree.complement(block));
                total_pairs+=pairs.size();
                double outside=instance.cost_of(center);for(int g:block)outside-=instance.costs[center[g]];
                // Floating scores select/rank a finite heuristic shortlist only.
                // They never issue a probability infeasibility certificate.
                std::set<int> shortlist;
                for(double fraction:{0.,.001,.0025,.005,.01,.02,.03,.05}) {
                    Selection order;
                    for(int i=0;i<int(pairs.size());++i)if(outside+pairs[i].cost<before*(1-fraction)-1e-8)order.push_back(i);
                    std::sort(order.begin(),order.end(),[&](int i,int j){return std::make_pair(-pairs[i].probability,pairs[i].cost)<std::make_pair(-pairs[j].probability,pairs[j].cost);});
                    for(int i=0;i<std::min(8,int(order.size()));++i)shortlist.insert(order[i]);
                }
                Selection order(shortlist.begin(),shortlist.end());
                std::sort(order.begin(),order.end(),[&](int i,int j){return std::make_pair(-pairs[i].probability,pairs[i].cost)<std::make_pair(-pairs[j].probability,pairs[j].cost);});
                int checked=0;
                for(int index:order) {
                    check_budget();const auto& pair=pairs[index];
                    if(outside+pair.cost>=best->cost-1e-8)continue;
                    Selection q=center;
                    for(int i=0;i<int(left.size());++i)q[left[i]]=a[pair.left].items[i];
                    for(int i=0;i<int(right.size());++i)q[right[i]]=b[pair.right].items[i];
                    if(decisions.count(q))continue;
                    native_check(q,"B01_nominal_block"+std::to_string(block.size()));++checked;++total_checks;
                    if(best->cost<before-1e-8)break;
                }
                row["pruned"]=false;row["pair_count"]=pairs.size();row["shortlist"]=order.size();row["checked"]=checked;
                row["best_after"]=best->cost;row["seconds"]=now()-begin;block_history.push_back(std::move(row));++blocks;
                if(best->cost<before-1e-8)break; // Re-anchor after a certified improvement.
            }
        }catch(const BudgetExpired&) {
            block_history.push_back({{"event","anchor_slice_expired"},{"anchor",center},{"seconds",now()-anchor_start},{"unknown_is_not_infeasible",true}});
        }
        phase_deadline=original_deadline;
        save("running");
    }
    phase_deadline=original_deadline;
    // One original zero-radius full-group MITM jump; fixed larger move, no
    // historical starts. May use the remaining clock, not an extra budget.
    if(remaining()>20) {
        Selection left,right;
        for(int g=0;g<instance.m();++g)(g%2?right:left).push_back(g);
        matching(0.,left,right);
    }
    block_history.push_back({{"event","block_summary"},{"anchors",anchors},{"pairs",total_pairs},{"integer_checks",total_checks},
        {"initial_cost",initial_cost},{"final_cost",best->cost},{"bounds_seconds",bounds.spent},{"all_kopt_scanned",false}});
}


void Search::insurance_search() {
    if(!best||remaining()<15)return;
    const auto& work=search_data();
    const double original_deadline=phase_deadline;
    const double collection_cap=best->cost; // Same-run model-feasible initial cap.
    const double initial_cost=best->cost;
    constexpr int bins=4096;
    std::vector<Vector> hist(instance.n(),Vector(bins));
    for(int j=0;j<instance.n();++j){check_budget();for(int k:search_oracle().quantized(j,bins,false))if(k<bins)hist[j][k]+=1./instance.sample_count;}
    ConvolutionTree tree(hist,best->selection);BlockBounds bounds(work,options.capacity_text);
    std::set<Selection> visited;int anchors=0,total_checks=0,total_pairs=0;
    const auto label=dro?"D01_DRO_block":"C01_insurance_block";
    while(remaining()>40&&anchors<12) {
        Selection center;
        if(!visited.count(best->selection))center=best->selection;
        else {
            std::vector<const Candidate*> choices;
            for(const auto& q:pool)if(!visited.count(q.first))choices.push_back(&q.second);
            if(choices.empty())break;
            bool margin=anchors%2==0;
            std::sort(choices.begin(),choices.end(),[&](auto a,auto b){if(margin&&a->certificate.probability()!=b->certificate.probability())return a->certificate.probability()>b->certificate.probability();return std::tie(a->cost,a->selection)<std::tie(b->cost,b->selection);});
            center=choices.front()->selection;
        }
        ++anchors;visited.insert(center);double begin_anchor=now();phase_deadline=std::min(original_deadline-30,begin_anchor+75);
        try {
            tree.update(center);auto grad=gradients(center).second;auto original=block_schedule(instance,center,grad);
            Groups by_size[3],schedule;
            for(const auto& block:original)by_size[block.size()-2].push_back(block);
            for(std::size_t i=0;i<24;++i)for(auto& group:by_size)if(i<group.size())schedule.push_back(group[i]);
            int blocks=0;
            for(const auto& block:schedule) {
                check_budget();double before=best->cost;
                Json row={{"anchor",center},{"block",block},{"best_before",before},{"collection_cap",collection_cap},
                    {"model",dro?"positive_Winf":"nominal"},{"rank_only",true}};
                if(blocks<8) {
                    row["bound"]=bounds.prove(center,block,collection_cap);std::string st=row["bound"]["status"];
                    if(st=="cost_infeasible"||st=="integer_probability_infeasible"){row["pruned"]=true;block_history.push_back(std::move(row));++blocks;continue;}
                }
                double begin=now();int cut=block.size()/2;Selection left(block.begin(),block.begin()+cut),right(block.begin()+cut,block.end());
                auto a=block_half(instance,left,hist),b=block_half(instance,right,hist);auto pairs=block_scores(a,b,tree.complement(block));total_pairs+=pairs.size();
                double outside=instance.cost_of(center);for(int g:block)outside-=instance.costs[center[g]];
                std::set<int> shortlist;
                for(double fraction:{0.,.001,.0025,.005,.01,.02,.03,.05}) {
                    Selection order;
                    for(int i=0;i<int(pairs.size());++i)if(outside+pairs[i].cost<=collection_cap*(1-fraction)+1e-8)order.push_back(i);
                    std::sort(order.begin(),order.end(),[&](int i,int j){return std::make_pair(-pairs[i].probability,pairs[i].cost)<std::make_pair(-pairs[j].probability,pairs[j].cost);});
                    for(int i=0;i<std::min(8,int(order.size()));++i)shortlist.insert(order[i]);
                }
                // A second queue preserves cost-efficient probability-margin tiers.
                Selection margins;
                for(double level:{.99,.99025,.9905,.991,.992,.995,.999}) {
                    int winner=-1;
                    for(int i=0;i<int(pairs.size());++i)if(outside+pairs[i].cost<=collection_cap+1e-8&&pairs[i].probability>=level&&
                        (winner<0||pairs[i].cost<pairs[winner].cost))winner=i;
                    if(winner>=0&&std::find(margins.begin(),margins.end(),winner)==margins.end())margins.push_back(winner);
                }
                Selection ordered(shortlist.begin(),shortlist.end());
                std::sort(ordered.begin(),ordered.end(),[&](int i,int j){return std::make_pair(-pairs[i].probability,pairs[i].cost)<std::make_pair(-pairs[j].probability,pairs[j].cost);});
                Selection checks;
                for(std::size_t i=0;i<std::max(margins.size(),ordered.size());++i) {
                    if(i<margins.size()&&std::find(checks.begin(),checks.end(),margins[i])==checks.end())checks.push_back(margins[i]);
                    if(i<ordered.size()&&std::find(checks.begin(),checks.end(),ordered[i])==checks.end())checks.push_back(ordered[i]);
                }
                int checked=0;
                for(int index:checks) {
                    check_budget();if(checked>=12)break;const auto& p=pairs[index];
                    Selection q=center;for(int i=0;i<int(left.size());++i)q[left[i]]=a[p.left].items[i];for(int i=0;i<int(right.size());++i)q[right[i]]=b[p.right].items[i];
                    if(decisions.count(q))continue;
                    // Do not discard an insurance candidate just because another
                    // candidate in this block has already improved the incumbent.
                    native_check(q,std::string(label)+std::to_string(block.size()));++checked;++total_checks;
                }
                row["pruned"]=false;row["pairs"]=pairs.size();row["checked"]=checked;row["best_after"]=best->cost;
                row["seconds"]=now()-begin;block_history.push_back(std::move(row));++blocks;
                if(best->cost<before-1e-8)break;
            }
        }catch(const BudgetExpired&){block_history.push_back({{"event","anchor_slice_expired"},{"anchor",center},{"unknown_is_not_infeasible",true}});}
        phase_deadline=original_deadline;save("running");
    }
    phase_deadline=original_deadline;
    // Original global jump uses the same active worst-case marginals in the DRO
    // arm. Its incumbent cap is original behavior; coverage is retained above.
    if(remaining()>20){Selection left,right;for(int g=0;g<instance.m();++g)(g%2?right:left).push_back(g);matching(0.,left,right);}
    block_history.push_back({{"event","insurance_summary"},{"positive_DRO",bool(dro)},{"anchors",anchors},{"checks",total_checks},
        {"pairs",total_pairs},{"collection_cap",collection_cap},{"initial_cost",initial_cost},{"final_cost",best->cost},{"pool_count",pool.size()}});
}

void Search::budget_proposal(const Selection& s,const mpq_class& gamma,const mpq_class& theta,const std::string& origin) {
    if(budget_ro->generated.count(s))return;
    Json proof=budget_ro->witness(s,gamma,theta,origin);
    // Store the exact robust witness before any potentially interrupted CDF call.
    proof["native_evaluation_completed"]=false;
    const auto index=budget_ro->proposals.size();budget_ro->proposals.push_back(std::move(proof));
    if(!budget_ro->proposals[index]["robust_feasible"].get<bool>()||!budget_ro->proposals[index]["fixed_theta_feasible"].get<bool>()) {
        budget_ro->proposals[index]["decision"]="rejected_exact_robust_row";return;
    }
    budget_ro->generated.insert(s);
    native_check(s,origin);
    auto& record=budget_ro->proposals[index];record["native_evaluation_completed"]=true;
    record["decision"]=pool.count(s)?"nominal_CDF_accepted":infeasible_proofs.count(s)?"nominal_CDF_infeasible":"nominal_CDF_unknown_or_budget";
    record["found_seconds"]=now()-started;
}

void Search::budget_initialization() {
    Selection own;
    for(const auto& group:instance.groups)own.push_back(*std::min_element(group.begin(),group.end(),[&](int a,int b){
        if(budget_ro->upper[a]!=budget_ro->upper[b])return budget_ro->upper[a]<budget_ro->upper[b];
        return std::tie(instance.costs[a],a)<std::tie(instance.costs[b],b);
    }));
    budget_proposal(own,mpq_class(instance.m()),mpq_class(0),"R01_self_generated_full_budget_anchor");
}

void Search::budget_search() {
    struct Entry {std::size_t theta;double rank;};
    std::vector<Vector> coefficients;coefficients.reserve(budget_ro->thresholds.size());
    for(const auto& theta:budget_ro->thresholds){check_budget();coefficients.push_back(budget_ro->row(theta));}
    const double rank_begin=now();std::vector<std::vector<Entry>> decks;
    for(const auto& gamma:budget_ro->gammas) {
        std::vector<Entry> deck;
        for(std::size_t i=0;i<coefficients.size();++i){check_budget();deck.push_back({i,BudgetRO::rank(instance,coefficients[i],budget_ro->rhs(gamma,budget_ro->thresholds[i]))});}
        std::stable_sort(deck.begin(),deck.end(),[](const Entry& a,const Entry& b){return std::tie(a.rank,a.theta)<std::tie(b.rank,b.theta);});
        decks.push_back(std::move(deck));
    }
    budget_ro->ranking_seconds=now()-rank_begin;
    std::vector<std::size_t> cursor(decks.size());std::vector<int> quotas(decks.size());bool progressed=true;
    while(progressed&&remaining()>10) {
        progressed=false;
        for(std::size_t g=0;g<decks.size()&&remaining()>10;++g) {
            if(quotas[g]>=16||cursor[g]>=decks[g].size())continue;
            progressed=true;const auto entry=decks[g][cursor[g]++];const auto& theta=budget_ro->thresholds[entry.theta];const auto& gamma=budget_ro->gammas[g];
            std::vector<LinearRow> rows{{coefficients[entry.theta],-inf,budget_ro->rhs(gamma,theta)}};
            // Exclude only proposals already generated in THIS run. This is
            // enumeration, not an assertion that they are mathematically infeasible.
            for(const auto& seen:budget_ro->generated){Vector no_good(instance.n());for(int j:seen)no_good[j]=1;rows.push_back({std::move(no_good),-inf,double(instance.m()-1)});}
            const double begin=now();auto proposals=binary(instance.costs,rows,1.,std::min(2,16-quotas[g]));
            Json task={{"gamma",gamma.get_str()},{"theta",theta.get_str()},{"rank_only_lower_bound",entry.rank},
                {"rhs_double",rows[0].upper},{"current_run_no_good_count",budget_ro->generated.size()},
                {"solutions_returned",proposals.size()},{"MIP_seconds",now()-begin},{"completed_before_native_gate",true}};
            budget_ro->subproblems.push_back(std::move(task));
            for(const auto& s:proposals){if(remaining()<6)break;if(budget_ro->generated.count(s))continue;++quotas[g];budget_proposal(s,gamma,theta,"R01_budget_threshold_MCKP");}
        }
    }
    budget_ro->metadata["processed_thresholds_by_budget"]=cursor;
    budget_ro->metadata["generated_by_budget"]=quotas;
    budget_ro->metadata["finished_all_thresholds"]=std::equal(cursor.begin(),cursor.end(),decks.begin(),[](std::size_t n,const auto& deck){return n==deck.size();});
}

Json Search::run_impl() {
    if(options.search_flow=="be_ro_pure")return be_ro_run();
    if(options.search_flow=="adaptive_dual_gated")return r07_run();
    if(options.search_flow=="quality_dual_gated")return r06_run();
    if(options.search_flow=="dual_budget_gated")return r05_run();
    if(options.search_flow=="cvar_budget_polish")return r04_run();
    const auto record = [&](const char* phase, Json metadata, const auto& action) {
        const auto prior = best ? Json(best->cost) : Json(nullptr);
        const auto count = pool.size();
        const double begin = now();
        action();
        metadata["phase"] = phase;
        metadata["elapsed"] = now() - begin;
        metadata["best_before"] = prior;
        metadata["best_after"] = best ? Json(best->cost) : Json(nullptr);
        metadata["candidates_added"] = pool.size() - count;
        phase_records.push_back(std::move(metadata));
    };
    const auto local = [&](const char* phase, double seconds) {
        const bool enabled = options.local_phases == "both" || options.local_phases == phase;
        const std::string name = std::string("local_") + phase;
        record(name.c_str(), {{"enabled", enabled}}, [&] { if (enabled) local_search(seconds); });
    };
    if(calibrated){
        record("initialization",{{"own_raw_sample_initialization",true}},[&]{calibrated_initialization();});
        record("ES95_budget_CDF_localization",{{"LSS_calls",0},{"localization_is_heuristic",true}},[&]{calibrated_search();});
        if(best&&remaining()>2)final_check();return save("completed");
    }
    if(entropic){
        record("initialization",{{"own_raw_sample_initialization",true}},[&]{entropic_initialization();});
        record("entropic_CDF_localization",{{"LSS_calls",0},{"localization_is_heuristic",true}},[&]{entropic_search();});
        if(best&&remaining()>2)final_check();return save("completed");
    }
    record("initialization", Json::object(), [&] { if(budget_ro)budget_initialization();else init_frontier(); });
    if(budget_ro) {
        record("budget_RO_threshold_decomposition",{{"positive_budgets_only",true},{"LSS_calls",0}},[&]{budget_search();});
        if(best&&remaining()>2)final_check();
        return save("completed");
    }
    local("pre", std::min(140., options.seconds * .3));
    if(options.search_flow=="block_insurance"||options.search_flow=="block_winf_dro"||options.search_flow=="block_winf_transport") {
        record("model_insurance_blocks",{{"positive_DRO",bool(dro)},{"model",dro?Json("weighted_Winf_product"):Json("nominal")}},[&]{insurance_search();});
        if(best)final_check();
        return save("completed");
    }
    if(options.search_flow=="block_mitm") {
        record("block_mitm",{{"delta",0},{"block_sizes",{2,3,4}},{"quotas",{24,16,12}}},[&]{block_search();});
        if(best)final_check();
        return save("completed");
    }
    if ((options.search_flow == "ellipsoid_dominance" || options.search_flow == "ellipsoid_costpriority" || options.search_flow == "ellipsoid_momentbound" || options.search_flow == "ellipsoid_corecuts")) {
        record("ellipsoid_dominance", {{"gamma",options.ellipsoid_gamma}}, [&] { dominance_search(); });
        if(best)final_check();
        return save("completed");
    }
    if (options.search_flow == "ellipsoid_costfront") {
        record("ellipsoid_costfront", {{"gamma",options.ellipsoid_gamma}}, [&] { costfront_search(); });
        if (best) final_check();
        return save("completed");
    }
    if (options.search_flow == "ellipsoid_oa") {
        record("ellipsoid_oa", {{"gamma", options.ellipsoid_gamma},
            {"query_slice_seconds", options.ellipsoid_slice}}, [&] { ellipsoid_search(); });
        if (best && remaining() > 20) local("post", std::min(30., remaining() - 10));
        if (best) final_check();
        return save("completed");
    }
    if (best) {
        const int m = instance.m();
        Groups left(3), right(3);
        Selection ordered(m);
        Vector range(m);
        std::iota(ordered.begin(), ordered.end(), 0);
        for (int g = 0; g < m; ++g) {
            auto bounds = std::minmax_element(instance.groups[g].begin(), instance.groups[g].end(),
                [&](int a, int b) { return instance.costs[a] < instance.costs[b]; });
            range[g] = instance.costs[*bounds.first] - instance.costs[*bounds.second];
        }
        // The frozen costs have distinct group ranges.
        std::stable_sort(ordered.begin(), ordered.end(), [&](int a, int b) { return range[a] < range[b]; });
        for (int g = 0; g < m; ++g) {
            (g % 2 ? right[0] : left[0]).push_back(g);
            (g < m / 2 ? left[1] : right[1]).push_back(g);
            (g % 2 ? right[2] : left[2]).push_back(ordered[g]);
        }
        const Vector radii=options.search_flow=="frontier_mitm_zero"?Vector{0.,0.,0.,0.}:Vector{.00025,0.,.0005,0.};
        for (double delta : radii) {
            for (int part = 0; part < 3 && remaining() >= 15; ++part)
                record("MITM", {{"delta", delta}, {"left", left[part]}, {"right", right[part]}},
                    [&] { matching(delta, left[part], right[part]); });
            if (remaining() < 15) break;
        }
        if (remaining() > 20) local("post", std::min(30., remaining() - 10));
    }
    if (best) final_check();
    return save("completed");
}
} // namespace s10

