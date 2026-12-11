#include "search.hpp"
#include "be_ro_linear.hpp"
#include "be_ro_radius_grid.hpp"
#include "be_ro_adaptive_lambda.hpp"
#include "be_ro_sum_forward.hpp"
#include "be_ro_final_policy.hpp"
#include "isolated_native.hpp"
#include <tuple>

namespace s10 {
Json Search::be_ro_run(){
 const double target_probability=search_probability_target.get_d();
 BEROWitness w(instance,options.capacity_text);
 BESumForward forward(instance,w);BEROWitness w_fwd=forward.witness;
 BELinearMath math(instance,w),math_fwd(instance,w_fwd);BELinearSolver solver(instance,options.seed);
 const BEROWitness*active_w=&w;const BELinearMath*active_math=&math;
 std::string active_metric="sym";
 PolishFFT fft(instance.samples,instance.groups,options.capacity,8192,12);
 const double fft_setup_seconds=fft.seconds;
 const AdaptiveLambdaConfig lam_cfg(math.sigma_min,math.sigma_max),lam_fwd(math_fwd.sigma_min,math_fwd.sigma_max);
 const AdaptiveLambdaConfig*active_cfg=&lam_cfg;
 double epsilon=B1_INIT_EPS,mipseconds=0,resource_seconds=0,nativeseconds=0;
 std::set<Selection>tried;
 struct Entry{Selection s;mpq_class omega,lambda;std::string kind,metric;Json proof;double score;Json origins;};
 std::map<Selection,Entry>archive;
 be_ro_log={{"model","BE_RO_Pure_B1_v2"},{"subproblem_wall_cap_policy","global_remaining_only"},{"revision","B1_v2_4_Eval_FFT_CDF_NoSubCap"},{"algorithm_version","B1_v2_4_Eval_FFT_CDF_NoSubCap"},{"dispersion_mode","dual_sym_sumfwd"},{"theta_sum",forward.theta_sum},{"forward_dispersion",forward.metadata},{"ro_sweeps",Json::array()},{"adaptive_lambda_config",lam_cfg.json()},{"lambda_batches",Json::array()},{"certification_frames",Json::array()},{"stage2_enabled",false},{"implementation_revision","B1-v2.4-Eval-FFT-CDF-only"},
  {"global_time_limit_sec",options.seconds},{"lss_tail_reserve_sec",0.},{"io_tail_reserve_sec",B1FinalBudget::tail(options.seconds)},{"eval_mode","fft_plus_exact_cdf_only"},{"lss_called",false},
  {"stage1_anchor_calls",0},{"stage1_tier1_calls",0},{"stage1_tier2_calls",0},
  {"stage1_safe_anchor_certified",false},{"stage1_safe_anchor_cost",nullptr},
  {"shortlist_safe_anchor_protected",false},{"global_coarse_retained",true},
  {"top1_choice_only",true},{"local_bisection_monotonicity_guarantee",false},
  {"grid_resolution_is_complete",false},{"beta","19/20"},{"K",1},{"tail_count",w.tail_count},
  {"samples_per_item",instance.sample_count},{"items",w.items},{"radius_is_probability_guarantee",false},
  {"radius_localization_is_heuristic",true},{"CDF_solution_probability_monotonicity_claim",false},
  {"finite_lambda_grid_is_exact_optimizer",false},{"omega_max_is_exact_claim",false},
  {"external_MIPstarts",false},{"historical_solution_inputs",false},{"local_search_enabled",false},
  {"private_FFT_is_certificate",false},{"initialization","own raw samples; fixed-lambda linear BE rows only"},
  {"sigma_min",math.sigma_min.get_str()},{"sigma_max",math.sigma_max.get_str()},
  {"queries",Json::array()},{"candidates",Json::array()},{"native_calls",Json::array()},
  {"calibration",Json::array()},{"resource_probes",Json::array()},{"escape",Json::array()},
  {"timing",{{"load_and_model",now()-started}}}};
 auto kth=[&]()->double{
  if(pool.size()<5)return INFINITY;
  std::set<Selection>keys;for(const auto&q:pool)keys.insert(q.first);
  return pool.at(cost_order(keys)[4]).cost;
 };
 auto query=[&](const BELinearRow&row,int count,const std::string&phase,bool exclude,double seconds=1.){
  check_budget();const double begin=now();const double cap=B1FinalBudget::mip_cap(options.seconds,begin-started,seconds);if(cap<=0)throw BudgetExpired();
  Json log;auto found=solver.solve(row,cap,count,exclude?tried:std::set<Selection>{},kth()-1e-6,log);
  log["default_mip_limit_sec"]=nullptr;log["effective_mip_cap_sec"]=cap;log["remaining_search_at_launch"]=B1FinalBudget::remaining(options.seconds,begin-started);
  mipseconds+=now()-begin;if(row.feasible)++models;
  log["start"]=begin-started;log["finish"]=now()-started;log["phase"]=phase;log["metric_tag"]=active_metric;
  log["returned"]=Json::array();log["archive_processing_complete"]=false;Groups good;std::map<Selection,Json>new_proofs;
  for(const auto&s:found){
   const auto existing=archive.find(s);
   if(existing!=archive.end()){
    log["returned"].push_back({{"selection",s},{"omega",row.omega.get_str()},{"witness_metric",active_metric},
     {"duplicate_existing",true},{"reused_witness_metric",existing->second.metric},{"reused_witness_omega",existing->second.omega.get_str()}});
    good.push_back(s);continue;
   }
   auto proof=active_w->evaluate(s,row.omega);proof["witness_metric"]=active_metric;log["returned"].push_back(proof);
   if(!proof["robust_feasible"].get<bool>())continue;
   new_proofs.emplace(s,proof);good.push_back(s);
  }
  const std::size_t qi=be_ro_log["queries"].size();be_ro_log["queries"].push_back(log);
  for(const auto&s:good){
   Json origin={{"query_index",qi},{"phase",phase},{"omega",row.omega.get_str()},
    {"lambda",row.lambda.get_str()},{"kind",row.kind},{"metric_tag",active_metric},{"row",row.proof(s)}};
   auto it=archive.find(s);
   if(it==archive.end()){
    archive.emplace(s,Entry{s,row.omega,row.lambda,row.kind,active_metric,new_proofs.at(s),-1,Json::array({origin})});
   }else it->second.origins.push_back(origin);
  }
  for(const auto&s:good){auto&a=archive.at(s);if(a.score<0){check_budget();a.score=fft.probability(s);}}
  be_ro_log["queries"][qi]["archive_processing_complete"]=true;return good;
 };
 auto radius_query=[&](const mpq_class&omega,int count,const std::string&phase,bool exclude,double seconds=1.){
  std::set<Selection>keys;
  const auto lambdas=build_adaptive_lambda_grid(*active_math,omega,*active_cfg);
  const auto bi=be_ro_log["lambda_batches"].size();
  be_ro_log["lambda_batches"].push_back({{"phase",phase},{"metric_tag",active_metric},{"omega",omega.get_str()},
   {"lambda_grid",lambda_values(lambdas)},{"grid_length",lambdas.size()},{"zero_radius_singleton",omega<=0},
   {"spacing_bound_satisfied",lambda_spacing_bound(lambdas)},{"query_begin",be_ro_log["queries"].size()},{"complete",false}});
  for(const auto&lambda:lambdas){
   check_budget();auto row=active_math->row(omega,lambda);
   auto found=query(row,count,phase,exclude,seconds);keys.insert(found.begin(),found.end());
  }
  be_ro_log["lambda_batches"][bi]["complete"]=true;return cost_order(keys);
 };
 // Original native_check body remains unchanged; no LSS or shortlist calls.
 auto scores=[&](){std::map<Selection,double>p;for(const auto&q:archive)if(q.second.score>=0)p[q.first]=q.second.score;return p;};
 auto ordered_pool=[&](){Groups v;for(const auto&q:pool)v.push_back(q.first);return b1_final_order(instance,v,scores());};
 auto cutoff=[&](){B1StageCut cut;auto v=ordered_pool();if(!v.empty()){cut.bounded=true;cut.reference=v.front();cut.exact=b1_exact_cost(instance,v.front());cut.value=instance.cost_of(v.front());}return cut;};
 auto has_safe=[&](){for(const auto&q:pool)if(archive.at(q.first).score>=B1_SAFE)return true;return false;};
 auto certify=[&](const Selection&s,const std::string&tier,int frame){
  check_budget();const double begin=now(),cap=B1FinalBudget::cdf_cap(options.seconds,begin-started);
  if(cap<=0)throw BudgetExpired();const auto&a=archive.at(s);const auto cut=cutoff();
  if(tried.count(s)||pool.count(s)||(tier!="anchor"&&!cut.permits(b1_exact_cost(instance,s))))throw std::logic_error("Unscheduled B1 certification");
  if(!a.proof["robust_feasible"].get<bool>())throw std::logic_error("Missing RO witness");
  tried.insert(s);const auto end=begin+cap;const int oldcalls=oracle.calls;const double oldseconds=oracle.seconds;
  const double before_eps=epsilon;
  const char*counter=tier=="anchor"?"stage1_anchor_calls":tier=="tier1_ge_099"?"stage1_tier1_calls":"stage1_tier2_calls";
  be_ro_log[counter]=be_ro_log[counter].get<int>()+1;
  auto child=isolated_native(end,[&](){
   // Refinement uses remaining GLOBAL budget. The unchanged native body is
   // independently interrupted at phase_deadline<=search_end (598s at total600).
   deadline=started+options.seconds;phase_deadline=end;last_save=now()+1e9;
   bool expired=false;try{native_check(s,"BE_RO_Pure");}catch(const BudgetExpired&){expired=true;}
   Json z={{"expired",expired},{"calls_delta",oracle.calls-oldcalls},{"seconds_delta",oracle.seconds-oldseconds},
    {"state",pool.count(s)?"accepted":infeasible_proofs.count(s)?"infeasible":"unknown"}};
   if(pool.count(s))z["certificate"]=pool.at(s).certificate.json(s);else if(infeasible_proofs.count(s))z["certificate"]=infeasible_proofs.at(s).json(s);return z;
  });
  Json c={{"selection",s},{"cost",instance.cost_of(s)},{"cost_exact",b1_exact_cost(instance,s).get_str()},
   {"cand_cost",instance.cost_of(s)},{"private_probability",a.score},{"cand_p_fft",a.score},
   {"omega",a.omega.get_str()},{"lambda",a.lambda.get_str()},{"witness",a.proof},{"witness_metric",a.metric},
   {"tier",tier},{"mode",tier},{"frame",frame},{"epsilon_before",before_eps},{"stage1_cutoff",cut.json()},
   {"start",begin-started},{"launch_t_sec",begin-started},{"cdf_cap_sec",cap},
   {"slice_deadline",end-started},{"finish",now()-started},{"finish_t_sec",now()-started},
   {"remaining_search_at_launch",B1FinalBudget::remaining(options.seconds,begin-started)},
   {"hard_timeout",child.timeout},{"elapsed",child.elapsed},{"state","unknown"}};
  if(!child.timeout){auto&z=child.payload;c["state"]=z["state"];c["expired"]=z["expired"];
   oracle.calls+=z["calls_delta"].get<int>();oracle.seconds+=z["seconds_delta"].get<double>();
   if(z.contains("certificate")){auto q=z["certificate"];c["certificate"]=q;
    Certificate proof{mpz_class(q["lower_numerator"].get<std::string>()),mpz_class(q["upper_numerator"].get<std::string>()),mpz_class(q["denominator"].get<std::string>()),q["bins"].get<int>(),q["certificate_seconds"].get<double>()};
    if(z["state"]=="accepted"){accept(s,"BE_RO_Pure",proof);epsilon=std::max({epsilon,B1_MIN_EPS,target_probability-a.score});}
    else if(z["state"]=="infeasible"){infeasible_proofs.insert_or_assign(s,proof);decisions[s]=proof.probability();}
   }
  }
  c["epsilon_after"]=epsilon;c["passed_099"]=c["state"]=="accepted";nativeseconds+=now()-begin;
  be_ro_log["native_calls"].push_back(c);be_ro_log["candidates"].push_back(c);
 };
 auto certify_archive=[&](int round){
  auto p=scores();Groups all;for(const auto&q:p)all.push_back(q.first);all=b1_final_order(instance,all,p);
  const auto fi=be_ro_log["certification_frames"].size();
  be_ro_log["certification_frames"].push_back({{"round",round},{"query_count",be_ro_log["queries"].size()},
   {"archive",all},{"anchor_trials",Json::array()},{"native_begin",be_ro_log["native_calls"].size()},{"complete",false}});
  for(const auto&tier:{std::string("tier1_ge_099"),std::string("tier2_band")}){
   for(const auto&s:all){check_budget();if(tried.count(s)||pool.count(s))continue;const auto&a=archive.at(s);
    if(tier=="tier1_ge_099"?a.score<target_probability:!(a.score<target_probability&&a.score>=target_probability-epsilon))continue;
    if(!cutoff().permits(b1_exact_cost(instance,s)))break;
    certify(s,tier,fi);if(pool.count(s))break;
   }
  }
  be_ro_log["certification_frames"][fi]["native_end"]=be_ro_log["native_calls"].size();be_ro_log["certification_frames"][fi]["complete"]=true;
 };
 try{
  auto run_ro_sweep_for_dispersion=[&](const std::string&metric,const BEROWitness&sweep_w,const BELinearMath&sweep_math,const AdaptiveLambdaConfig&sweep_cfg,bool include_box_corner){
   check_budget();active_metric=metric;active_w=&sweep_w;active_math=&sweep_math;active_cfg=&sweep_cfg;
   const auto qi=be_ro_log["queries"].size(),bi=be_ro_log["lambda_batches"].size(),as=archive.size();const double sweep_begin=now();
   const auto si=be_ro_log["ro_sweeps"].size();be_ro_log["ro_sweeps"].push_back(Json::object());auto&state=be_ro_log["ro_sweeps"][si];
   state={{"metric_tag",metric},{"include_box_corner",include_box_corner},{"n_lambda",sweep_cfg.n_lambda},
    {"adaptive_lambda_config",sweep_cfg.json()},{"sigma_min",sweep_math.sigma_min.get_str()},{"sigma_max",sweep_math.sigma_max.get_str()},
    {"resource_probes",Json::array()},{"calibration",Json::array()},{"critical_points",Json::array()},
    {"query_begin",qi},{"batch_begin",bi},{"start_sec",sweep_begin-started},{"complete",false}};
   auto finish_sweep=[&](){
    state["query_end"]=be_ro_log["queries"].size();state["batch_end"]=be_ro_log["lambda_batches"].size();
    std::size_t calls=0;for(std::size_t k=qi;k<be_ro_log["queries"].size();++k)if(be_ro_log["queries"][k].at("array_feasible").get<bool>())++calls;
    state["mip_calls"]=calls;state["new_cands_added"]=archive.size()-as;state["elapsed_sec"]=now()-sweep_begin;state["finish_sec"]=now()-started;
    double mc=INFINITY;for(const auto&q:archive)mc=std::min(mc,instance.cost_of(q.first));state["archive_min_cost"]=std::isfinite(mc)?Json(mc):Json(nullptr);
   };
   try{
  const double rbegin=now();const mpq_class cap=sweep_w.cap(instance.groups);mpq_class lo=0,hi=cap;
  state["omega_cap"]=cap.get_str();state["resource_grid_count"]=sweep_cfg.n_lambda;
  for(int k=0;k<12&&hi>lo;++k){
   check_budget();mpq_class mid=(lo+hi)/2;mid.canonicalize();Json probe;bool yes=adaptive_feasible_at(sweep_math,mid,sweep_cfg,probe);
   probe["grid_feasible"]=yes;probe["full_model_infeasibility_claim"]=false;state["resource_probes"].push_back(probe);
   if(yes)lo=mid;else hi=mid;
  }
  const mpq_class maximum=lo;resource_seconds+=now()-rbegin;
  state["omega_resource_lower"]=lo.get_str();state["omega_resource_upper"]=hi.get_str();
  state["resource_search_unknown"]=true;state["resource_positive_feasible_found"]=maximum>0;
  state["resource_note"]="Feasible grid radius only; failed probes do not prove BE infeasibility or exact maximum";
  BERadiusGrid grid(maximum);int rstar=8;double coarse_cost=INFINITY,grid_cost=INFINITY;
  auto scan=[&](const mpq_class&omega,const std::string&pass,int index){
   const auto qbegin=be_ro_log["queries"].size();auto found=radius_query(omega,1,pass,false,.5);
   Json log={{"pass",pass},{"point",index},{"omega",omega.get_str()},{"query_begin",qbegin},
    {"query_end",be_ro_log["queries"].size()},{"original_CDF_calls",0},{"top1_cost",nullptr},
    {"top1_private_feasible",false},{"no_returned_candidate",found.empty()}};
   if(!found.empty()){
    const auto&s=found.front();log["selection"]=s;log["private_probability"]=archive.at(s).score;
    log["top1_cost"]=instance.cost_of(s);log["top1_private_feasible"]=archive.at(s).score>=target_probability;
    if(archive.at(s).score>=target_probability)grid_cost=std::min(grid_cost,instance.cost_of(s));
   }
   state["calibration"].push_back(log);return log;
  };
  for(int r=1;r<=8;++r){auto log=scan(grid.coarse(r),"private_coarse",r);
   if(log["top1_private_feasible"].get<bool>()){double c=log["top1_cost"].get<double>();if(c<coarse_cost){coarse_cost=c;rstar=r;}}}
  auto interval=grid.interval(rstar);state["coarse_r_star"]=rstar;
  mpq_class blo=interval.first,bhi=interval.second;
  state["tight_bracket_initial"]={blo.get_str(),bhi.get_str()};
  for(int q=1;q<=6;++q){
   auto before=Json::array({blo.get_str(),bhi.get_str()});auto mid=BERadiusGrid::midpoint(blo,bhi);
   auto log=scan(mid,"private_bisection",q);
   bool move_hi=log["no_returned_candidate"].get<bool>()||log["top1_private_feasible"].get<bool>();
   if(move_hi)bhi=mid;else blo=mid;
   auto&rec=state["calibration"].back();rec["bracket_before"]=before;rec["update"]=move_hi?"hi":"lo";
   rec["bracket_after"]={blo.get_str(),bhi.get_str()};
  }
  const mpq_class star=bhi;
  state["tight_bracket_final"]={blo.get_str(),bhi.get_str()};
  state["omega_resource_used"]=maximum.get_str();state["omega_star"]=star.get_str();state["omega_best"]=star.get_str();
  state["scan_top1_min_private_feasible_cost"]=std::isfinite(grid_cost)?Json(grid_cost):Json(nullptr);
  auto points=grid.pool(star);
  state["critical_points"]=Json::array();
  for(const auto&omega:points){state["critical_points"].push_back(omega.get_str());radius_query(omega,10,"critical_pool",false);}
  auto box=sweep_math.row(maximum,0,true);state["box_array_feasible"]=box.feasible;
  if(include_box_corner&&box.feasible)query(box,10,"box_corner_pool",false);

    state["omega_max"]=maximum.get_d();state["omega_star_value"]=star.get_d();state["complete"]=true;
   }catch(const BudgetExpired&){state["partial"]="global_new_call_deadline";finish_sweep();throw;}
   finish_sweep();return std::make_pair(mpq_class(state["omega_resource_used"].get<std::string>()),mpq_class(state["omega_star"].get<std::string>()));
  };
  const auto sym=run_ro_sweep_for_dispersion("sym",w,math,lam_cfg,true);
  // Preserve primary symmetric radius metadata for the unchanged Step5 escape.
  const Json sym_metadata=be_ro_log["ro_sweeps"][0]; // Snapshot: ordered_json root insertions can relocate nested objects.
  for(auto it=sym_metadata.begin();it!=sym_metadata.end();++it){
   const auto&key=it.key();if(key=="resource_probes"||key=="calibration"||key=="critical_points"||key=="omega_cap"||key=="resource_grid_count"||key=="omega_resource_lower"||key=="omega_resource_upper"||key=="resource_search_unknown"||key=="resource_positive_feasible_found"||key=="resource_note"||key=="coarse_r_star"||key=="tight_bracket_initial"||key=="tight_bracket_final"||key=="omega_resource_used"||key=="omega_star"||key=="omega_best"||key=="scan_top1_min_private_feasible_cost"||key=="box_array_feasible")be_ro_log[key]=it.value();
  }
  const double fwd_decision_time=now()-started;
  be_ro_log["fwd_sweep_schedule"]={{"decision_sec",fwd_decision_time},{"remaining_search_sec",B1FinalBudget::remaining(options.seconds,fwd_decision_time)},
   {"scheduled",B1FinalBudget::remaining(options.seconds,fwd_decision_time)>.05}};
  if(B1FinalBudget::remaining(options.seconds,fwd_decision_time)>.05)run_ro_sweep_for_dispersion("fwd_sum",w_fwd,math_fwd,lam_fwd,false);
  active_metric="sym";active_w=&w;active_math=&math;active_cfg=&lam_cfg;
  const mpq_class maximum=sym.first,star=sym.second;
  certify_archive(0);
  mpq_class esc=star;
  for(int k=0;k<3&&pool.empty()&&B1FinalBudget::remaining(options.seconds,now()-started)>.5;++k){
   check_budget();esc=k==2?maximum:mpq_class(esc+(maximum-esc)/4);esc.canonicalize();
   auto before=pool.size();radius_query(esc,10,"escape_pool",true);certify_archive(k+1);
   be_ro_log["escape"].push_back({{"round",k+1},{"omega",esc.get_str()},{"certified_before",before},{"certified_after",pool.size()}});
   if(esc==maximum)break;
  }
 }catch(const BudgetExpired&){be_ro_log["partial"]="global_new_call_deadline";}

 if(sfe_archive_enabled){
  const double begin=now();std::size_t evaluated=0;bool complete=true;
  // Native-generated candidates only. Full-minute lattice makes both bounds exact.
  const auto exact_capacity=rational_decimal(options.capacity_text);
  if(exact_capacity.get_den()!=1||exact_capacity<=0||exact_capacity>1048576)throw std::logic_error("SFE BTS lattice requires integer capacity");
  for(const auto&row:instance.samples)for(double v:row)if(v<0||v!=std::floor(v))throw std::logic_error("SFE BTS lattice requires integer observations");
  try{for(const auto&q:archive){
   check_budget();if(remaining()<5){complete=false;break;}
   auto cert=oracle.certify(q.first,static_cast<int>(exact_capacity.get_num().get_si()));++evaluated;
   if(cert.lower!=cert.upper)throw std::logic_error("Integer-minute certificate must be exact");
   if(!cert.accepted())continue;
   sfe_pool.insert_or_assign(q.first,Candidate{q.first,instance.cost_of(q.first),cert,"SFE_native_archive",now()-started});
   Groups cost,prob;for(const auto&x:sfe_pool)cost.push_back(x.first);prob=cost;
   std::sort(cost.begin(),cost.end(),[&](const Selection&a,const Selection&b){const auto&x=sfe_pool.at(a);const auto&y=sfe_pool.at(b);return x.cost!=y.cost?x.cost<y.cost:a<b;});
   std::sort(prob.begin(),prob.end(),[&](const Selection&a,const Selection&b){const auto&x=sfe_pool.at(a).certificate;const auto&y=sfe_pool.at(b).certificate;mpz_class left=x.lower*y.denominator,right=y.lower*x.denominator;return left!=right?left>right:(instance.cost_of(a)!=instance.cost_of(b)?instance.cost_of(a)<instance.cost_of(b):a<b);});
   std::set<Selection>keep;for(std::size_t i=0;i<std::min<std::size_t>(30,cost.size());++i)keep.insert(cost[i]);for(std::size_t i=0;i<std::min<std::size_t>(30,prob.size());++i)keep.insert(prob[i]);
   for(auto it=sfe_pool.begin();it!=sfe_pool.end();)if(!keep.count(it->first))it=sfe_pool.erase(it);else ++it;
  }}catch(const BudgetExpired&){complete=false;}
  be_ro_log["sfe"]={{"enabled",true},{"cost_list_limit",30},{"probability_list_limit",30},{"candidate_scope","native search archive only; SFE exact evaluation after search within global budget"},
   {"evaluated",evaluated},{"archive_size",archive.size()},{"complete",complete},{"retained_union",sfe_pool.size()},{"seconds",now()-begin},{"output_threshold",output_probability_target.get_str()}};
 }
 be_ro_log["archive"]=Json::array();
 for(const auto&q:archive){const auto&a=q.second;be_ro_log["archive"].push_back({{"selection",a.s},
  {"cost",instance.cost_of(a.s)},{"omega",a.omega.get_str()},{"lambda",a.lambda.get_str()},
  {"kind",a.kind},{"witness",a.proof},{"witness_metric",a.metric},{"private_probability",a.score>=0?Json(a.score):Json(nullptr)},
  {"private_probability_complete",a.score>=0},{"origins",a.origins}});}
 double archive_min=INFINITY;for(const auto&q:archive)archive_min=std::min(archive_min,instance.cost_of(q.first));
 be_ro_log["archive_min_cost"]=std::isfinite(archive_min)?Json(archive_min):Json(nullptr);
 phase_records.push_back({{"phase","initialization"},{"own_raw_sample_initialization",true},{"best_before",nullptr},
  {"best_after",best?Json(best->cost):Json(nullptr)},{"elapsed",now()-started},{"candidates_added",pool.size()}});
 be_ro_log["epsilon_fft_final"]=epsilon;be_ro_log["timing"]["bero_resource_arrays"]=resource_seconds;
 be_ro_log["timing"]["bero_linear_mckp"]=mipseconds;be_ro_log["timing"]["bero_native_cdf"]=nativeseconds;
 // FFT setup was already included in load_and_model; count scoring only here.
 be_ro_log["timing"]["bero_private_fft"]=fft.seconds-fft_setup_seconds;
 be_ro_log["private_fft_seconds"]=fft.seconds;be_ro_log["stop_seconds"]=now()-started;model_seconds=mipseconds;
 return save("completed");
}
Json Search::be_ro_final_shortlist(){
 // No Search::shortlist(), LSS sampling, protected anchor, or backup pool.
 Json view=Json::array();Groups keys;std::map<Selection,double>p;
 if(sfe_archive_enabled){
  for(const auto&q:sfe_pool){const auto&c=q.second.certificate;if(c.lower*output_probability_target.get_den()>=c.denominator*output_probability_target.get_num())keys.push_back(q.first);}
  std::sort(keys.begin(),keys.end(),[&](const Selection&a,const Selection&b){const auto&x=sfe_pool.at(a);const auto&y=sfe_pool.at(b);if(x.cost!=y.cost)return x.cost<y.cost;mpz_class l=x.certificate.lower*y.certificate.denominator,r=y.certificate.lower*x.certificate.denominator;return l!=r?l>r:a<b;});
  if(!keys.empty())view.push_back(sfe_pool.at(keys.front()).json());
  be_ro_log["sfe_retained_candidates"]=Json::array();for(const auto&q:sfe_pool)be_ro_log["sfe_retained_candidates"].push_back(q.second.json());
  return view;
 }
 for(const auto&q:pool)keys.push_back(q.first);
 for(const auto&a:be_ro_log.value("archive",Json::array()))if(!a["private_probability"].is_null())p[a["selection"].get<Selection>()]=a["private_probability"];
 keys=b1_final_order(instance,keys,p);
 if(!keys.empty())view.push_back(pool.at(keys.front()).json());
 be_ro_log["shortlist_safe_anchor_protected"]=false;
 be_ro_log["shortlist_input_selections"]=Json::array();
 if(!keys.empty())be_ro_log["shortlist_input_selections"].push_back(keys.front());
 return view;
}
void Search::be_ro_save_fields(Json&data){
 if(options.search_flow!="be_ro_pure")return;
 be_ro_log["certified_pool"]=Json::array();for(const auto&q:pool)be_ro_log["certified_pool"].push_back(q.second.json());
 data["BE_RO_model"]=be_ro_log;data["subproblem_wall_cap_policy"]="global_remaining_only";data["algorithm_version"]=probability_variant_name();data["search_probability_target"]=search_probability_target.get_str();data["output_probability_target"]=output_probability_target.get_str();
 for(const char*n:{"dispersion_mode","theta_sum","ro_sweeps","forward_dispersion"})data[n]=be_ro_log.at(n);
 const auto cfg=be_ro_log.at("adaptive_lambda_config");
 for(const char*n:{"lambda_rel_tol","sigma_min","sigma_max","adaptive_n_lambda_raw","adaptive_n_lambda"})data[n]=cfg.at(n);data["eval_mode"]="fft_plus_exact_cdf_only";data["lss_called"]=false;data["io_tail_reserve_sec"]=B1FinalBudget::tail(options.seconds);data["config"]["LSS_reserve_seconds"]=0.;data["config"]["search_launch_deadline_seconds"]=B1FinalBudget::search_end(options.seconds);
 data["config"]["maximum_started_native_finish_seconds"]=B1FinalBudget::search_end(options.seconds);data["config"]["native_single_call_seconds"]=90.;
 for(const char*n:{"stage2_enabled","global_time_limit_sec","lss_tail_reserve_sec","stage1_safe_anchor_certified","stage1_safe_anchor_cost","stage1_anchor_calls","stage1_tier1_calls","stage1_tier2_calls","shortlist_safe_anchor_protected"})data[n]=be_ro_log.at(n);
}
}
