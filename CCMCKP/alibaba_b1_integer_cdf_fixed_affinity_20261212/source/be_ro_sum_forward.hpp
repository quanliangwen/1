#pragma once
#include "be_ro_witness.hpp"
#include <limits>

namespace s10 {
// This binary64 empirical log-MGF parameterizes a second RO search. It is
// not a confidence bound. KKT arithmetic itself remains the exact parent code.
struct BESumForward {
 BEROWitness witness;
 double theta_sum=0;
 Json metadata;
 BESumForward(const Instance&d,const BEROWitness&sym):witness(sym){
  constexpr double z099=2.3263478740408408;
  std::vector<double>sigma;double sum_med_var=0;
  for(const auto&v:sym.var){double sd=std::sqrt(v.get_d());if(!std::isfinite(sd))throw std::logic_error("Nonfinite symmetric dispersion");sigma.push_back(sd);}
  for(const auto&g:d.groups){
   check_budget();if(g.empty())throw std::logic_error("Empty group for forward scale");std::vector<double>vs;
   for(int j:g)vs.push_back(sigma[j]*sigma[j]);std::sort(vs.begin(),vs.end());
   const auto n=vs.size();sum_med_var+=n%2?vs[n/2]:.5*(vs[n/2-1]+vs[n/2]);
  }
  const double s_typ=std::max(1e-9,std::sqrt(sum_med_var));theta_sum=z099/s_typ;
  if(!std::isfinite(sum_med_var)||!std::isfinite(theta_sum)||theta_sum<=0)throw std::logic_error("Nonfinite sum forward scale");
  metadata={{"method","empirical_centered_log_mean_exp"},{"z099",z099},{"sum_median_variance",sum_med_var},{"s_typ",s_typ},
   {"theta_sum",theta_sum},{"variance_floor","exact original population variance"},{"items",Json::array()},
   {"statistical_coverage_claim",false},{"binary64_mgf_is_directed_bound",false}};
  for(int j=0;j<d.n();++j){
   check_budget();double sd=sigma[j],lme=0;
   // Retain the exact symmetric variance even for tiny positive dispersions.
   if(sd>1e-12){
    std::vector<double>tz;double peak=-std::numeric_limits<double>::infinity();
    for(const auto&a:d.decimals[j]){check_budget();mpq_class centered=rational_decimal(a)-sym.mu[j];double v=theta_sum*centered.get_d();if(!std::isfinite(v))throw std::logic_error("Nonfinite forward exponent");tz.push_back(v);peak=std::max(peak,v);}
    double acc=0;for(double v:tz)acc+=std::exp(v-peak);
    lme=peak+std::log(acc/static_cast<double>(tz.size()));
    if(!std::isfinite(lme))throw std::logic_error("Nonfinite forward log MGF");
    if(lme>0)sd=std::max(sd,std::sqrt(2*lme)/theta_sum);
   }
   if(!std::isfinite(sd))throw std::logic_error("Nonfinite forward dispersion");
   mpq_class represented_sd(sd);mpq_class variance=represented_sd*represented_sd;
   variance=std::max(sym.var[j],variance);variance.canonicalize();witness.var[j]=variance;witness.items[j]["variance"]=variance.get_str();
   metadata["items"].push_back({{"item",j},{"sigma_sym",sigma[j]},{"sigma_fwd_sum",sd},{"log_mean_exp",lme},{"variance",variance.get_str()},{"tiny_positive_floor_only",sym.var[j]>0&&sigma[j]<=1e-12}});
  }
 }
};
}
