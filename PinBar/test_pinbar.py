from pathlib import Path
import unittest
import numpy as np
import pandas as pd
from pinbar import classify, forward

class TestPinBar(unittest.TestCase):
    def test_shapes(self):
        # inclusive body/wick boundaries, mirror, doji, flat and excessive opposite wick
        data=np.array([[180,220,100,210],[140,220,100,110],[190,200,100,190],
                       [100,100,100,100],[170,200,100,188],[170,200,100,200],
                       [168,200,100,190]])
        self.assertEqual(classify(*data.T)[0].tolist(),[1,-1,1,0,0,0,1])

    def test_windows(self):
        day=np.array([0,1,2,3,4,5,7,8,9,10,11,12,13])
        stock=np.array([0]*11+[1]*2)
        factor=np.ones(13)
        factor[0]=2
        factor[5]=1.01
        r=forward(day,stock,factor)
        self.assertEqual(r[0],1.0)
        self.assertTrue(np.isnan(r[1:]).all())
        factor[2]=np.nan
        self.assertTrue(np.isnan(forward(day,stock,factor)).all())

    def test_reports(self):
        root=Path('results')
        if not (root/'signals.csv').exists():self.skipTest('Run the analysis first')
        s=pd.read_csv(root/'signals.csv')
        d=pd.read_csv(root/'daily.csv').set_index('交易日')
        a=pd.read_csv(root/'stocks.csv')
        self.assertFalse(s.duplicated(['代码','信号日期']).any())
        self.assertTrue(d.index.is_unique)
        for kind in ['长上影','长下影']:
            g=s[s.形态==kind].groupby('信号日期').size().reindex(d.index,fill_value=0)
            np.testing.assert_array_equal(g,d[kind])
        self.assertTrue((d.长上影+d.长下影==d.总计).all())
        self.assertEqual(d.有效日线.sum(),a[a.分组.isin(['非信号','全部信号'])].总数.sum())
        self.assertTrue(s['五日收益(%)'].isna().eq(s.状态.ne('完整')).all())
        g=a[a.分组=='全部信号'].set_index('代码').sort_index()
        rates=s.groupby('代码')['五日收益(%)']
        np.testing.assert_array_equal(g.完整样本,rates.count())
        np.testing.assert_array_equal(g.上涨次数,s['五日收益(%)'].gt(0).groupby(s.代码).sum())
        np.testing.assert_allclose(g['平均收益(%)'],rates.mean(),atol=1.1e-6,equal_nan=True)
        if not (root/'focus_check.csv').exists(): self.skipTest('No focus data')
        f=pd.read_csv(root/'focus_check.csv').set_index('trade_date').reindex(d.index)
        # Independent calculation with an adjusted return index.
        level=(f.close/f.pre_close).cumprod()
        r=(level.shift(-5)/level-1)*100
        r=r.where(f.close.notna().rolling(6).sum().shift(-5)==6)
        np.testing.assert_allclose(f.r5,r,atol=1e-8,equal_nan=True)
        t=s[s.代码=='300750.SZ'].set_index('信号日期')
        np.testing.assert_array_equal(f.index[f.signal.fillna(0)!=0],t.index)
        np.testing.assert_allclose(t['五日收益(%)'],r.loc[t.index],atol=1e-6,equal_nan=True)

if __name__=='__main__':unittest.main()
