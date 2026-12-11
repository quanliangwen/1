#pragma once
#include "model.hpp"
#include "rng.hpp"
#include <gmpxx.h>
#include <map>

namespace s10 {
// Process-wide immutable configuration after CLI parsing; inherited by native fork.
inline mpq_class search_probability_target(99,100), output_probability_target(99,100);
inline bool sfe_archive_enabled=false;
inline std::string probability_variant_name(){
 if(sfe_archive_enabled)return "B1_v2_4_Eval_FFT_CDF_NoSubCap+SFE";
 if(search_probability_target!=mpq_class(99,100))return "B1_v2_4_Eval_FFT_CDF_NoSubCap+Tightened";
 return "B1_v2_4_Eval_FFT_CDF_NoSubCap";
}

mpq_class rational_decimal(std::string value);

struct Certificate {
    mpz_class lower, upper, denominator;
    int bins = 0;
    double seconds = 0;
    bool accepted() const { return lower * search_probability_target.get_den() >= denominator * search_probability_target.get_num(); }
    bool infeasible() const { return upper * search_probability_target.get_den() < denominator * search_probability_target.get_num(); }
    double probability() const;
    Json json(const Selection& selection) const;
};

class ExactOracle {
public:
    ExactOracle(const Instance& instance, const std::string& capacity);
    const Selection& quantized(int item, int bins, bool up);
    std::pair<mpz_class, mpz_class> count(const Selection& selection, int bins, bool up);
    Certificate certify(const Selection& selection, int bins);
    int calls = 0;
    double seconds = 0;
private:
    const Instance& instance;
    mpq_class capacity;
    std::map<int, std::vector<mpq_class>> ratios;
    std::map<std::tuple<int, int, bool>, Selection> cache;
};

Groups native_checks(int samples, int groups);
Groups lss_checks(int samples, int groups, ccmckp::LegacyRandom& numpy, ccmckp::PythonRandom& python);
class LssEvaluator {
public:
    LssEvaluator(const Instance& instance, double capacity, std::uint32_t seed, std::size_t draws = 1000000);
    double evaluate(const Selection& selection);
    const Groups& quick_checks() const { return checks; }
private:
    const Instance& instance;
    double capacity;
    std::size_t draws;
    bool exact;
    ccmckp::LegacyRandom numpy;
    Groups checks;
};
} // namespace s10
