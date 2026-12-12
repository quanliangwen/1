"""Exact positive-integer empirical product CDF using carry-free polynomial packing.

No grid or random approximation. Original work/dataset pools are read by caller.
"""
from collections import Counter
from math import prod

def probability(arrays,capacity):
    histograms=[];denominator=1;offset=0;maximum=0
    for values in arrays:
        histogram=Counter(map(int,values))
        assert histogram and min(histogram)>0
        histograms.append(histogram);denominator*=sum(histogram.values())
        offset+=min(histogram);maximum+=max(histogram)
    limit=int(capacity)-offset
    if limit<=0:return 0,denominator
    if maximum<int(capacity):return denominator,denominator
    # Every intermediate coefficient and the final coefficient sum are <= denominator.
    # A whole-byte radix >2*denominator prevents coefficient carries and mod wrap.
    stride=(denominator.bit_length()+1+7)//8
    bits=8*stride;radix=(1<<bits);mask=(1<<(limit*bits))-1;polynomials=[]
    for histogram in histograms:
        low=min(histogram);terms={weight-low:n for weight,n in histogram.items() if weight-low<limit}
        if not terms:return 0,denominator
        packed=bytearray((max(terms)+1)*stride)
        for weight,n in terms.items():packed[weight*stride:(weight+1)*stride]=n.to_bytes(stride,'little')
        polynomials.append(int.from_bytes(packed,'little'))
    while len(polynomials)>1:
        polynomials=[(polynomials[i]*polynomials[i+1])&mask if i+1<len(polynomials) else polynomials[i]
                     for i in range(0,len(polynomials),2)]
    numerator=polynomials[0]%(radix-1)
    assert 0<=numerator<=denominator
    return numerator,denominator

def record(arrays,capacity):
    numerator,denominator=probability(arrays,capacity)
    return dict(numerator=str(numerator),denominator=str(denominator),probability=numerator/denominator,
                passes_099=numerator*100>=denominator*99,passes_0985_reference=numerator*200>=denominator*197,
                strict_event='sum<T',method='Exact integer polynomial counts; independent empirical marginal product')
