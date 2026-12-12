#pragma once
#include "be_ro_linear.hpp"
#include <limits>
namespace s10 {
constexpr double LAMBDA_REL_TOL=.15;
constexpr int LAMBDA_MIN_PTS=6,LAMBDA_MAX_PTS=32;
// Keep the parent's exact 208-bit outward scale interval. The double scalars
// below determine a candidate count only; they do not weaken any robust row.
struct AdaptiveLambdaConfig {
 mpq_class sigma_min,sigma_max;double r_sigma;int raw_n_lambda,n_lambda;
 explicit AdaptiveLambdaConfig(mpq_class low,mpq_class high){
  if(low<0||high<0)throw std::logic_error("Negative lambda scale");
  sigma_min=std::max(mpq_class(1,10000),low);
  sigma_max=std::max(mpq_class(sigma_min*6/5),high);
  r_sigma=8.*(sigma_max.get_d()/sigma_min.get_d());
  if(!std::isfinite(r_sigma)||r_sigma<=1)throw std::logic_error("Nonfinite lambda span");
  const double raw=1.+std::ceil(std::log(r_sigma)/(2.*std::log(1.+LAMBDA_REL_TOL)));
  if(raw>std::numeric_limits<int>::max())throw std::logic_error("Lambda count overflow");
  raw_n_lambda=static_cast<int>(raw);n_lambda=std::max(LAMBDA_MIN_PTS,std::min(LAMBDA_MAX_PTS,raw_n_lambda));
 }
 Json json()const{return {{"lambda_rel_tol",LAMBDA_REL_TOL},{"sigma_min",sigma_min.get_d()},
  {"sigma_max",sigma_max.get_d()},{"sigma_min_exact",sigma_min.get_str()},{"sigma_max_exact",sigma_max.get_str()},
  {"r_sigma",r_sigma},{"adaptive_n_lambda_raw",raw_n_lambda},{"adaptive_n_lambda",n_lambda},
  {"upper_guard_clipped",raw_n_lambda>LAMBDA_MAX_PTS},{"error_bound_requires_optimizer_in_interval",true},
  {"global_optimizer_interval_coverage_claim",false}};}
};
inline std::vector<mpq_class> build_adaptive_lambda_grid(const BELinearMath&math,const mpq_class&omega,const AdaptiveLambdaConfig&cfg){
 if(math.sigma_min!=cfg.sigma_min||math.sigma_max!=cfg.sigma_max)throw std::logic_error("Lambda scale mismatch");
 return math.grid(omega,cfg.n_lambda); // identical parent geometry and binary64 conversion
}
inline Json lambda_values(const std::vector<mpq_class>&grid){Json a=Json::array();for(const auto&q:grid)a.push_back(q.get_str());return a;}
inline bool lambda_spacing_bound(const std::vector<mpq_class>&grid){
 if(grid.size()<2)return true;
 for(std::size_t i=1;i<grid.size();++i)if(grid[i]<=grid[i-1]||grid[i]>grid[i-1]*mpq_class(529,400))return false;
 return true;
}
inline bool adaptive_feasible_at(const BELinearMath&math,const mpq_class&omega,const AdaptiveLambdaConfig&cfg,Json&log){
 const auto grid=build_adaptive_lambda_grid(math,omega,cfg);
 log={{"omega",omega.get_str()},{"lambda_grid",lambda_values(grid)},
  {"grid_length",grid.size()},{"grid_rows_examined",0},{"spacing_bound_satisfied",lambda_spacing_bound(grid)},
  {"zero_radius_singleton",omega<=0},{"box_corner_first",true}};
 auto box=math.row(omega,0,true);
 if(box.feasible&&math.w.evaluate(box.minimum_selection,omega)["robust_feasible"].get<bool>()){log["feasible_source"]="box_corner";return true;}
 for(std::size_t i=0;i<grid.size();++i){auto r=math.row(omega,grid[i]);log["grid_rows_examined"]=i+1;
  if(r.feasible&&math.w.evaluate(r.minimum_selection,omega)["robust_feasible"].get<bool>()){log["feasible_source"]="lambda_grid";return true;}}
 log["feasible_source"]="none";return false;
}
}
