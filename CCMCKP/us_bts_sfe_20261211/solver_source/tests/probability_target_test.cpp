#include "evaluation.hpp"
#include <cassert>
#include <iostream>
int main(){using namespace s10;for(int p:{990,993,995,997,998}){search_probability_target=mpq_class(p,1000);search_probability_target.canonicalize();for(int n=0;n<=1000;++n){Certificate c{mpz_class(n),mpz_class(n),mpz_class(1000),1024,0};assert(c.accepted()==(n>=p));assert(c.infeasible()==(n<p));}Certificate unresolved{mpz_class(p-1),mpz_class(p+1),mpz_class(1000),1024,0};assert(!unresolved.accepted()&&!unresolved.infeasible());}std::cout<<"PASS 5010 rational-boundary decisions and 5 unresolved intervals\n";}
