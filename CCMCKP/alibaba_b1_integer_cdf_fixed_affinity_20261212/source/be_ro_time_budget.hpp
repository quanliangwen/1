#pragma once
#include <algorithm>
namespace s10 {
struct B1FinalBudget {
 static double tail(double total){return std::min(2.,total*.3);}
 static double search_end(double total){return total-tail(total);}
 static double remaining(double total,double elapsed){return std::max(0.,search_end(total)-elapsed);}
 static double mip_cap(double total,double elapsed,double /*nominal*/){double r=remaining(total,elapsed);return r<=.05?0.:r;}
 static double cdf_cap(double total,double elapsed){double r=remaining(total,elapsed);return r<=.5?0.:std::min(90.,r);}
};
}
