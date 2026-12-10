#include "be_ro_adaptive_lambda.hpp"
#include <iostream>
using namespace s10;
int main(){try{int checks=0;
 auto require=[&](bool b){++checks;if(!b)throw std::logic_error("adaptive lambda regression "+std::to_string(checks));};
 for(const auto&pair:std::vector<std::pair<mpq_class,mpq_class>>{{1,mpq_class(6,5)},{1,mpq_class(447,25)},{0,0},{mpq_class(1,10000),mpq_class(mpz_class(1)<<200)}}){
  AdaptiveLambdaConfig c(pair.first,pair.second);
  require(c.sigma_min>=mpq_class(1,10000)&&c.sigma_max>=c.sigma_min*mpq_class(6,5));
  const int expected=1+int(std::ceil(std::log(c.r_sigma)/(2*std::log(1.15))));
  require(c.raw_n_lambda==expected);require(c.n_lambda==std::max(6,std::min(32,expected)));
  if(pair.second==mpq_class(447,25))require(c.n_lambda==19);
  if(pair.first==0)require(c.n_lambda==10);
  if(pair.second>1000000)require(c.raw_n_lambda>32&&c.n_lambda==32);
 }
 bool threw=false;try{AdaptiveLambdaConfig c(-1,1);}catch(const std::logic_error&){threw=true;}require(threw);
 // Exact rational homogeneity inequality for both saturated and interior Huber branches.
 for(mpq_class omega:{mpq_class(1,20),mpq_class(1),mpq_class(4)})
 for(mpq_class var:{mpq_class(0),mpq_class(1,100),mpq_class(4)})
 for(mpq_class dev:{mpq_class(0),mpq_class(1,4),mpq_class(20)})
 for(mpq_class lam:{mpq_class(1,100),mpq_class(1),mpq_class(25)})
 for(mpq_class a:{mpq_class(1,5),mpq_class(20,23),mpq_class(1),mpq_class(23,20),mpq_class(5)}){
  auto f=[&](const mpq_class&l){mpq_class z=l*omega*omega+BELinearMath::huber(var,dev,l);z.canonicalize();return z;};
  require(f(mpq_class(a*lam))<=std::max(a,mpq_class(1/a))*f(lam));
 }
 mpq_class a(23,20),err=(a+1/a)/2-1;require(err<mpq_class(1,100));
 std::cout<<Json({{"status","PASS"},{"new_adaptive_config_and_error_bound_checks",checks},
  {"pure_ellipsoid_error_at_1_15",err.get_d()},{"bound_is_not_global_optimizer_claim",true}}).dump()<<'\n';return 0;
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
