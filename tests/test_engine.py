import unittest
import numpy as np
import pandas as pd
from engine import execute,simulate,experiment
from market_data import load_market
from strategies import LabStrategy,LabConfig,CANDIDATES
class EngineTests(unittest.TestCase):
    def setUp(self):
        ix=pd.date_range("2020-01-01",periods=4)
        self.data={"open":pd.DataFrame({"A":[100,100,200,300]},index=ix),
                   "close":pd.DataFrame({"A":[100,200,300,400]},index=ix)}
    def test_cash_untouched(self):
        x=simulate(self.data,None,"2020-01-02","2020-01-04",cash_only=True)
        self.assertTrue((x.curve.equity==10000).all())
    def test_fractional_target_keeps_cash_and_cost(self):
        cash,units,delta,cost=execute(10000,np.array([0.]),np.array([100.]),np.array([.5]),.01)
        self.assertAlmostEqual(cash,units[0]*100,places=6)
        self.assertAlmostEqual(cash+units[0]*100+cost.sum(),10000,places=6)
    def test_no_leverage(self):
        with self.assertRaises(ValueError):
            execute(10000,np.array([0.]),np.array([100.]),np.array([1.01]),.01)
    def test_no_trade_until_next_open(self):
        idx=self.data["close"].index
        w=pd.DataFrame({"A":[1.]},index=[idx[1]])
        x=simulate(self.data,w,"2020-01-02","2020-01-04",bps=0)
        self.assertEqual(x.curve.equity.iloc[0],10000)
        self.assertAlmostEqual(x.curve.equity.iloc[1],15000,places=6)
        self.assertEqual(x.trades.iloc[0].date,idx[2])
        self.assertEqual(x.trades.iloc[0].signal_date,idx[1])
    def test_fee_reduces_value(self):
        zero=simulate(self.data,None,"2020-01-02","2020-01-04",bps=0,benchmark=True)
        fee=simulate(self.data,None,"2020-01-02","2020-01-04",bps=100,benchmark=True)
        self.assertLess(fee.metrics["end_value"],zero.metrics["end_value"])
        self.assertAlmostEqual(fee.metrics["costs"],10000/1.01*.01,places=5)
    def test_drawdown_includes_initial_cost(self):
        data={k:pd.DataFrame({"A":[100]*4},index=v.index) for k,v in self.data.items()}
        r=simulate(data,None,"2020-01-02","2020-01-04",bps=100,benchmark=True)
        self.assertAlmostEqual(r.metrics["max_dd"],1/1.01-1,places=6)
    def test_prefix_invariance_etf(self):
        data,_=load_market("ETF"); cutoff="2024-12-31"
        for name in CANDIDATES:
            s=LabStrategy(LabConfig(name=name,step=5,slots=2))
            full=s.generate_weights(data).weights.loc[:cutoff]
            prefix=s.generate_weights(data,target_date=cutoff).weights
            pd.testing.assert_frame_equal(full,prefix,check_exact=False,atol=1e-9)
    def test_selection_does_not_use_test_results(self):
        data,_=load_market("ETF")
        base=experiment(data,"ETF",10000,15)
        modified={k:v.copy() for k,v in data.items()}
        for v in modified.values():
            v.loc["2025-01-01":,"SPY"]*=2
        changed=experiment(modified,"ETF",10000,15)
        self.assertEqual(base["champion"],changed["champion"])
    def test_hist_data_integrity(self):
        for market in ("ETF","Crypto"):
            data,_=load_market(market)
            self.assertEqual(data["close"].index[-1].strftime("%Y-%m-%d"),"2026-12-24" if market=="ETF" else "2026-12-26")
            self.assertTrue((data["open"]>0).all().all())
if __name__=="__main__": unittest.main()
