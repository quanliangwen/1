"""Independent exhaustive reference for carry-free multiplication and strict CDF."""
from itertools import product
from collections import Counter
import random
from product_common import ROOT,write_json
from exact_integer import convolve,cdf,threshold,numerator

def main():
    tests=0
    rng=random.Random(20261210)
    for m in [1,2,3,5]:
        for repeat in range(8):
            arrays=[[rng.randrange(0,12) for _ in range(4)] for i in range(m)]
            reference=Counter(map(sum,product(*arrays)))
            for k in [0,5,sum(map(max,arrays))]:
                coeff,den=convolve(arrays,k)
                assert den==4**m
                assert coeff==[reference[i] for i in range(k+1)]
                tests+=1
            cumulative,den,k=cdf(arrays)
            for t in range(1,k+2):
                assert numerator(cumulative,t)==sum(n for s,n in reference.items() if s<t)
            q=threshold(cumulative,den,199,200)
            assert sum(n for s,n in reference.items() if s<q)*200>=den*199
            assert sum(n for s,n in reference.items() if s<q-1)*200<den*199
    write_json(ROOT/'metadata/EXACT_INTEGER_UNIT_TEST.json',dict(status='PASS',truncated_convolution_checks=tests,
               reference='Exhaustive Cartesian-product enumeration; strict sum < T',synthetic_test_only=True))
    print('PASS',tests,'exhaustive convolution comparisons')

if __name__=='__main__':main()
