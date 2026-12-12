#include "evaluation.hpp"
#include <iostream>
using namespace s10;
int main(int argc,char**argv){try{
 if(argc!=3)throw std::runtime_error("instance + diagnostic candidate JSON required");
 Instance d(argv[1]);const auto rows=read_json(argv[2]).at("candidates");Json receipt=Json::array();
 for(const auto&q:rows){
  const int T=q.at("case_index").get<int>()==5?355:479;ExactOracle o(d,std::to_string(T));const auto s=q.at("selection").get<Selection>();
  d.validate(s);const auto c=o.certify_integer_lattice(s);if(!c)throw std::runtime_error("Real integer sample not recognized");
  if(c->lower!=mpz_class(q.at("strict_numerator").get<std::string>())||c->lower!=c->upper||c->denominator!=mpz_class(q.at("denominator").get<std::string>()))throw std::runtime_error("Real count mismatch");
  receipt.push_back({{"candidate_id",q.at("candidate_id")},{"T",T},{"exact_count_match",true},{"seconds",c->seconds},{"accepted",c->accepted()}});
 }
 std::cout<<Json({{"status","PASS_REAL_FROZEN_CANDIDATE_COUNTS"},{"cases",receipt.size()},{"details",receipt}}).dump()<<'\n';return 0;
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
