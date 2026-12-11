#pragma once
#include "model.hpp"
#include "be_ro_time_budget.hpp"
#include <gmpxx.h>
#include <algorithm>
#include <map>
namespace s10 {
constexpr double B1_SAFE=.991,B1_INIT_EPS=.0003,B1_MIN_EPS=.0002;
inline mpq_class b1_exact_cost(const Instance&d,const Selection&s){mpq_class x=0;for(int j:s)x+=mpq_class(d.costs.at(j));x.canonicalize();return x;}
inline Groups b1_final_order(const Instance&d,Groups xs,const std::map<Selection,double>&p){
 std::sort(xs.begin(),xs.end(),[&](const Selection&a,const Selection&b){auto x=b1_exact_cost(d,a),y=b1_exact_cost(d,b);if(x!=y)return x<y;if(p.at(a)!=p.at(b))return p.at(a)>p.at(b);return a<b;});return xs;
}
struct B1StageCut {
 bool bounded=false;Selection reference;mpq_class exact=0;double value=0;
 bool permits(const mpq_class&c)const{return !bounded||c<=exact-mpq_class(1,1000000);}
 Json json()const{return {{"has_bound",bounded},{"reference_selection",reference},
  {"c_ref_exact",bounded?Json(exact.get_str()):Json(nullptr)},
  {"c_cut_exact",bounded?Json(mpq_class(exact-mpq_class(1,1000000)).get_str()):Json(nullptr)}};}
};
inline B1StageCut b1_stage_cut(const Instance&d,const Groups&ordered,const std::map<Selection,double>&p){
 B1StageCut c;if(ordered.size()<5)return c;c.bounded=true;
 bool any=false,front=false;for(std::size_t i=0;i<ordered.size();++i)if(p.at(ordered[i])>=B1_SAFE){any=true;if(i<4)front=true;}
 c.reference=ordered[any&&!front?3:4];c.exact=b1_exact_cost(d,c.reference);c.value=d.cost_of(c.reference);return c;
}
inline Groups b1_protected_view(const Groups&ordered,const std::map<Selection,double>&p,bool&protected_slot){
 Groups v(ordered.begin(),ordered.begin()+std::min<std::size_t>(5,ordered.size()));protected_slot=false;
 auto it=std::find_if(ordered.begin(),ordered.end(),[&](const Selection&s){return p.at(s)>=B1_SAFE;});
 if(it!=ordered.end()&&std::distance(ordered.begin(),it)>=5){v.back()=*it;protected_slot=true;}return v;
}
}
