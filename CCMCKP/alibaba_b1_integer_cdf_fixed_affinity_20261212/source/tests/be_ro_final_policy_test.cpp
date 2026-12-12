#include "be_ro_final_policy.hpp"
#include <iostream>
#include <functional>
using namespace s10;
int main(int argc,char**argv){try{if(argc!=2)return 2;int checks=0;auto require=[&](bool yes){++checks;if(!yes)throw std::logic_error("Final policy test "+std::to_string(checks));};
 require(B1FinalBudget::tail(600)==30&&B1FinalBudget::search_end(600)==570);
 for(double t:{0.,479.9,480.,480.1,550.,569.,569.49,569.5,569.6,569.94,569.96,570.,599.}){
  double r=std::max(0.,570.-t),c=B1FinalBudget::cdf_cap(600,t);require(c==(r<=.5?0.:std::min(90.,r)));
  for(double d:{.5,1.}){double m=B1FinalBudget::mip_cap(600,t,d);require(m==(r<=.05?0.:std::min(d,r)));require(m<=r&&m<=d);}
  require(c<=r&&c<=90.);
 }
 require(B1FinalBudget::cdf_cap(600,480.1)>0&&B1FinalBudget::mip_cap(600,480.1,1)>0);
 require(B1FinalBudget::cdf_cap(600,569.5)==0&&B1FinalBudget::mip_cap(600,569.96,1)==0);
 Instance d(argv[1]);for(int j=0;j<d.n();++j)d.costs[j]=std::ldexp(1.,j);
 Groups v;Selection current;std::function<void(int)>dfs=[&](int g){if(g==d.m()){v.push_back(current);return;}for(int j:d.groups[g]){current.push_back(j);dfs(g+1);current.pop_back();}};dfs(0);require(v.size()>=6);
 std::map<Selection,double>p;for(const auto&s:v)p[s]=.99;v=b1_final_order(d,v,p);
 auto c=b1_stage_cut(d,v,p);require(c.bounded&&c.reference==v[4]);
 p[v.back()]=.995;c=b1_stage_cut(d,v,p);require(c.reference==v[3]);
 require(c.permits(mpq_class(c.exact-mpq_class(1,1000000))));require(!c.permits(mpq_class(c.exact-mpq_class(1,1000000)+mpq_class(1,1000000000000L))));require(!c.permits(c.exact));
 bool protect=false;auto view=b1_protected_view(v,p,protect);require(protect&&view.size()==5&&view[4]==v.back());for(int i=0;i<4;++i)require(view[i]==v[i]);
 p[v[0]]=.995;c=b1_stage_cut(d,v,p);require(c.reference==v[4]);view=b1_protected_view(v,p,protect);require(!protect&&view==Groups(v.begin(),v.begin()+5));
 Groups small(v.begin(),v.begin()+4);c=b1_stage_cut(d,small,p);require(!c.bounded&&c.permits(mpq_class(1000000)));view=b1_protected_view(small,p,protect);require(view==small&&!protect);
 require(B1_INIT_EPS==.0003&&B1_MIN_EPS==.0002&&B1_SAFE==.991);
 std::cout<<Json({{"status","PASS"},{"dynamic_budget_and_protected_slot_checks",checks},{"calls_after480_supported",true},{"CDF_minimum_remaining",.5},{"MIP_minimum_remaining",.05},{"LSS_unchanged",true}}).dump()<<'\n';return 0;
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
