from pathlib import Path
import difflib,json,hashlib
W=Path(__file__).resolve().parents[1];S=W/'solver_source'
def edit(name,fn):
 p=S/name;old=p.read_text();new=fn(old);assert new!=old,name
 p.write_text(new,encoding='utf-8',newline='\n')
 (W/'metadata'/(name+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='baseline/'+name,tofile='modified/'+name)),encoding='utf-8',newline='\n')
def header(s):
 s=s.replace('namespace s10 {','''namespace s10 {
// Process-wide immutable configuration after CLI parsing; inherited by native fork.
inline mpq_class search_probability_target(99,100), output_probability_target(99,100);
inline bool sfe_archive_enabled=false;
inline std::string probability_variant_name(){
 if(sfe_archive_enabled)return "B1_v2_4_Eval_FFT_CDF_NoSubCap+SFE";
 if(search_probability_target!=mpq_class(99,100))return "B1_v2_4_Eval_FFT_CDF_NoSubCap+Tightened";
 return "B1_v2_4_Eval_FFT_CDF_NoSubCap";
}
''',1)
 s=s.replace('lower * 100 >= denominator * 99','lower * search_probability_target.get_den() >= denominator * search_probability_target.get_num()')
 s=s.replace('upper * 100 < denominator * 99','upper * search_probability_target.get_den() < denominator * search_probability_target.get_num()')
 return s
edit('evaluation.hpp',header)
edit('evaluation.cpp',lambda s:s.replace('{"search_threshold", "99/100"}','{"search_threshold", search_probability_target.get_str()}'))
edit('search.hpp',lambda s:s.replace('std::map<Selection, Candidate> pool;','std::map<Selection, Candidate> pool;\n    std::map<Selection, Candidate> sfe_pool;'))
def search(s):
 s=s.replace('"Raw .99 certificate required"','"Configured rational certificate required"')
 start=s.index('double Search::native_check(');end=s.index('\nvoid Search::init_frontier',start)
 body=s[start:end].replace('    instance.validate(s);','    const double target_probability=search_probability_target.get_d();\n    instance.validate(s);',1).replace('.99 - 1e-7','target_probability - 1e-7').replace('.99 + 1e-8','target_probability + 1e-8')
 return s[:start]+body+s[end:]
edit('search.cpp',search)
def bero(s):
 s=s.replace(' BEROWitness w(instance,options.capacity_text);',' const double target_probability=search_probability_target.get_d();\n BEROWitness w(instance,options.capacity_text);',1)
 s=s.replace('.99-a.score','target_probability-a.score').replace('a.score<.99','a.score<target_probability').replace('a.score>=.99','a.score>=target_probability')
 s=s.replace('archive.at(s).score>=.99','archive.at(s).score>=target_probability')
 # SFE executes after the unchanged nominal search, inside the original budget.
 marker=' be_ro_log["archive"]=Json::array();'
 addition='''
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
'''
 assert s.count(marker)==1;s=s.replace(marker,addition+marker)
 marker=' Json view=Json::array();Groups keys;std::map<Selection,double>p;'
 replacement=''' Json view=Json::array();Groups keys;std::map<Selection,double>p;
 if(sfe_archive_enabled){
  for(const auto&q:sfe_pool){const auto&c=q.second.certificate;if(c.lower*output_probability_target.get_den()>=c.denominator*output_probability_target.get_num())keys.push_back(q.first);}
  std::sort(keys.begin(),keys.end(),[&](const Selection&a,const Selection&b){const auto&x=sfe_pool.at(a);const auto&y=sfe_pool.at(b);if(x.cost!=y.cost)return x.cost<y.cost;mpz_class l=x.certificate.lower*y.certificate.denominator,r=y.certificate.lower*x.certificate.denominator;return l!=r?l>r:a<b;});
  if(!keys.empty())view.push_back(sfe_pool.at(keys.front()).json());
  be_ro_log["sfe_retained_candidates"]=Json::array();for(const auto&q:sfe_pool)be_ro_log["sfe_retained_candidates"].push_back(q.second.json());
  return view;
 }'''
 assert s.count(marker)==1;s=s.replace(marker,replacement)
 s=s.replace('data["algorithm_version"]="B1_v2_4_Eval_FFT_CDF_NoSubCap";','data["algorithm_version"]=probability_variant_name();data["search_probability_target"]=search_probability_target.get_str();data["output_probability_target"]=output_probability_target.get_str();')
 return s
edit('be_ro_search.cpp',bero)
def main(s):
 s=s.replace('"search-flow", "ellipsoid-gamma", "ellipsoid-slice"','"search-flow", "ellipsoid-gamma", "ellipsoid-slice", "p-in", "p-out", "sfe-archive"')
 marker='        const double gamma = number(arg("ellipsoid-gamma", "2.4"));'
 addition='''        const auto probability_arg=[&](const std::string&text){mpq_class p=text.find('/')==std::string::npos?rational_decimal(text):mpq_class(text);p.canonicalize();if(p<=0||p>=1)throw std::runtime_error("Probability must be strictly between zero and one");return p;};
        search_probability_target=probability_arg(arg("p-in","99/100"));
        output_probability_target=probability_arg(arg("p-out",search_probability_target.get_str()));
        const auto sfe=arg("sfe-archive","0");if(sfe!="0"&&sfe!="1")throw std::runtime_error("sfe-archive must be 0 or 1");sfe_archive_enabled=sfe=="1";
        if((sfe_archive_enabled||search_probability_target!=mpq_class(99,100)||output_probability_target!=search_probability_target)&&search_flow!="be_ro_pure")throw std::runtime_error("Probability extension is scoped to B1 be_ro_pure");
        if(sfe_archive_enabled&&search_probability_target!=mpq_class(99,100))throw std::runtime_error("SFE preserves nominal .99 search");
        if(!sfe_archive_enabled&&output_probability_target!=search_probability_target)throw std::runtime_error("Tightened search and output targets must match");
'''
 assert s.count(marker)==1;s=s.replace(marker,addition+marker)
 s=s.replace('if(raw.at("selected").is_null())throw std::runtime_error("No exact CDF-accepted candidate before the wall deadline");','if(raw.at("candidate_shortlist").empty())throw std::runtime_error("No candidate certified at configured output threshold before wall deadline");')
 s=s.replace('mpz_class(cert.at("lower_numerator").get<std::string>())*100 < mpz_class(cert.at("denominator").get<std::string>())*99','mpz_class(cert.at("lower_numerator").get<std::string>())*output_probability_target.get_den() < mpz_class(cert.at("denominator").get<std::string>())*output_probability_target.get_num()')
 s=s.replace('{"algorithm_version","B1_v2_4_Eval_FFT_CDF_NoSubCap"}','{"algorithm_version",probability_variant_name()}')
 s=s.replace('{"acceptance_threshold",.99}','{"acceptance_threshold",output_probability_target.get_d()},{"search_probability_target",search_probability_target.get_str()},{"output_probability_target",output_probability_target.get_str()},{"sfe_archive_enabled",sfe_archive_enabled}')
 return s
edit('main.cpp',main)
test='''#include "evaluation.hpp"
#include <cassert>
#include <iostream>
int main(){using namespace s10;for(int p:{990,993,995,997,998}){search_probability_target=mpq_class(p,1000);search_probability_target.canonicalize();for(int n=0;n<=1000;++n){Certificate c{mpz_class(n),mpz_class(n),mpz_class(1000),1024,0};assert(c.accepted()==(n>=p));assert(c.infeasible()==(n<p));}Certificate unresolved{mpz_class(p-1),mpz_class(p+1),mpz_class(1000),1024,0};assert(!unresolved.accepted()&&!unresolved.infeasible());}std::cout<<"PASS 5010 rational-boundary decisions and 5 unresolved intervals\\n";}
'''
(S/'tests/probability_target_test.cpp').write_text(test,encoding='utf-8',newline='\n')
files={p.relative_to(S).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in S.rglob('*') if p.is_file()}
(W/'metadata/MODIFIED_SOURCE_SHA256.json').write_text(json.dumps(files,indent=2),encoding='utf-8',newline='\n')
print('PATCHED',len(files),'source files; baseline untouched')
