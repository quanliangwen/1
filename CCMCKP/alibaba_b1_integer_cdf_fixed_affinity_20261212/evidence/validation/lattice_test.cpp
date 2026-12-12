#include "evaluation.hpp"
#include <iostream>
#include <functional>
using namespace s10;
int main(int argc,char**argv){
 try{
  if(argc!=2)throw std::runtime_error("fixture required");
  Instance d(argv[1]); int cases=0;
  auto run=[&](const std::vector<std::vector<std::string>>&rows,const std::string&T,bool eligible){
   d.decimals=rows;d.groups.clear();Selection s;
   for(std::size_t j=0;j<rows.size();++j){d.groups.push_back({static_cast<int>(j)});s.push_back(static_cast<int>(j));}
   ExactOracle o(d,T);const auto got=o.certify_integer_lattice(s);
   if(bool(got)!=eligible)throw std::runtime_error("Eligibility mismatch");
   if(!eligible){++cases;return;}
   mpz_class n=0,den=1;for(const auto&r:rows)den*=r.size();
   const mpq_class cap=rational_decimal(T);
   std::function<void(std::size_t,mpq_class)> enumerate=[&](std::size_t i,mpq_class sum){
    if(i==rows.size()){if(sum<cap)++n;return;}
    for(const auto&v:rows[i])enumerate(i+1,sum+rational_decimal(v));
   };enumerate(0,0);
   if(got->lower!=n||got->upper!=n||got->denominator!=den||got->method!="exact_integer_lattice_dp")throw std::runtime_error("Exact count mismatch");
   if(got->accepted()!=(n*100>=den*99)||got->infeasible()!=(n*100<den*99))throw std::runtime_error("Threshold mismatch");
   const auto j=got->json(s);if(!j.at("point_certificate").get<bool>())throw std::runtime_error("Point metadata absent");++cases;
  };
  run({{"1","2"},{"1","2"}},"3",true); // sum==3 excluded
  run({{"1","2"},{"1","2"}},"3.5",true);
  run({{"1.000e+00","60000"},{"2","3","4"}},"7",true);
  run({{"0","1","2"},{"0","2"}},"2",true);
  std::vector<std::string> equality(100,"1");equality.back()="2";run({equality},"2",true); // exactly .99
  run({{"1","1.5"}},"2",false);
  run({{"-1","1"}},"2",false);
  run({{"1","2"}},"1048577",false);
  d.decimals={{"1","2"}};ExactOracle o(d,"2");phase_deadline=now()-1;bool expired=false;
  try{o.certify_integer_lattice({0});}catch(const BudgetExpired&){expired=true;}
  if(!expired)throw std::runtime_error("Global budget check absent");
  phase_deadline=std::numeric_limits<double>::infinity();
  std::cout<<Json({{"status","PASS"},{"cases",cases},{"strict_endpoint",true},{"fractional_capacity",true},{"exact_099_equality",true},{"unsupported_fallback",true},{"budget_interrupt",true}}).dump()<<'\n';
  return 0;
 }catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}
}
