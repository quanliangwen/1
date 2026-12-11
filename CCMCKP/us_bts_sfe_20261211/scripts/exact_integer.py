"""Exact truncated integer polynomial convolution via carry-free Kronecker encoding.

Each coefficient has a byte slot larger than the FINAL product denominator.
Thus integer multiplication cannot carry from one coefficient to the next.
Masking discards only sums above K. No FFT or float probability is used.
"""
from collections import Counter
import gmpy2

def convolve(samples, k):
    denominator=1
    for a in samples:denominator*=len(a)
    width=(denominator.bit_length()+7)//8
    bits=width*8
    mask=(gmpy2.mpz(1)<<((k+1)*bits))-1
    result=gmpy2.mpz(1)
    for a in samples:
        counts=Counter(map(int,a));maximum=min(max(counts),k)
        buf=bytearray((maximum+1)*width)
        for value,n in counts.items():
            assert value>=0
            if value<=k:buf[value*width:(value+1)*width]=n.to_bytes(width,'little')
        factor=gmpy2.mpz(int.from_bytes(buf,'little'))
        result=(result*factor)&mask
    raw=int(result).to_bytes((k+1)*width,'little')
    coefficients=[int.from_bytes(raw[i*width:(i+1)*width],'little') for i in range(k+1)]
    assert sum(coefficients)<=denominator
    return coefficients,denominator

def cdf(samples, target_num=199,target_den=200):
    maximum=sum(int(max(a)) for a in samples)
    k=min(maximum,max(4096,300*len(samples)))
    while True:
        coefficients,denominator=convolve(samples,k)
        if sum(coefficients)*target_den>=denominator*target_num:break
        assert k<maximum
        k=min(maximum,max(1,2*k))
    cumulative=[];total=0
    for a in coefficients:total+=a;cumulative.append(total)
    return cumulative,denominator,k

def threshold(cumulative,denominator,num,den):
    return next(i+1 for i,n in enumerate(cumulative) if n*den>=denominator*num)

def numerator(cumulative,t):
    if t<=0:return 0
    assert t-1<len(cumulative),'CDF truncation does not cover strict-event threshold'
    return cumulative[t-1]

def proof(cumulative,denominator,t,num,den):
    n=numerator(cumulative,t)
    return dict(event='sum < T',T=int(t),numerator=str(n),denominator=str(denominator),
                probability=n/denominator,at_least_target=n*den>=denominator*num,
                target_numerator=num,target_denominator=den)
