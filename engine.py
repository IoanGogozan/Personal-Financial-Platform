"""Transparent long-only, cash-preserving next-open backtest engine."""
from dataclasses import dataclass
import math
import numpy as np
import pandas as pd
from strategies import BENCHMARK,CASH,CANDIDATES,build_signals

# Chronological, fixed research protocol. 2018–22 study; 2023–24 selection;
# 2025–26 retrospective not used for model selection. No horizon tuning on the test.
PERIODS={"Dezvoltare":("2018-01-01","2022-12-31"),
         "Validare":("2023-01-01","2024-12-31"),
         "Test":("2025-01-01","2026-12-26")}

@dataclass
class Simulation:
    curve: pd.DataFrame
    trades: pd.DataFrame
    metrics: dict

def execute(cash,units,prices,target,rate):
    current=units*prices
    value=float(cash+current.sum())
    if not np.isfinite(target).all() or (target<-1e-10).any() or target.sum()>1+1e-10:
        raise ValueError("Ponderi invalide; leverage/short interzis.")
    # Solve post-cost equity such that target values + fees + target cash = pre-cost equity.
    low=0.; high=value
    for _ in range(45):
        mid=(low+high)/2
        f=mid+rate*np.abs(target*mid-current).sum()-value
        if f>0: high=mid
        else: low=mid
    net=(low+high)/2
    delta=target*net-current
    costs=np.abs(delta)*rate
    new_cash=value-(target*net).sum()-costs.sum()
    if new_cash<-1e-6: raise ArithmeticError("Numerar negativ.")
    return max(0.,new_cash),target*net/prices,delta,costs

def simulate(data,weights,start,end,capital=10000.,bps=15.,market="ETF",benchmark=False,cash_only=False):
    if not (0<=bps<=500 and capital>0): raise ValueError("Capital/cost invalid.")
    op=data["open"]; cl=data["close"]; dates=cl.index
    if not op.index.equals(dates) or not op.columns.equals(cl.columns): raise ValueError("Calendare nealiniate.")
    days=dates[(dates>=pd.Timestamp(start))&(dates<=pd.Timestamp(end))]
    if len(days)<2: raise ValueError("Interval prea scurt.")
    cash=float(capital); units=np.zeros(len(cl.columns)); log=[]; trades=[]
    total_cost=0.; turnover=0.; rate=bps/10000
    for k,date in enumerate(days):
        i=dates.get_loc(date)
        target=None; signal_date=None
        if not cash_only:
            if benchmark:
                if k==0:
                    target=np.zeros(len(cl.columns)); target[0]=1.
                    signal_date=dates[i-1] if i>0 else pd.NaT
            elif i>0 and weights is not None:
                prev=dates[i-1]
                if prev in weights.index:
                    target=weights.loc[prev].reindex(cl.columns).to_numpy(); signal_date=prev
        prices=op.loc[date].to_numpy()
        if target is not None:
            cash,units,delta,costs=execute(cash,units,prices,target,rate)
            total_cost+=costs.sum(); turnover+=np.abs(delta).sum()
            for j,symbol in enumerate(cl.columns):
                if abs(delta[j])>0.00001:
                    trades.append({"signal_date":signal_date,"date":date,"symbol":symbol,"side":"BUY" if delta[j]>0 else "SELL",
                                   "notional_usd":abs(delta[j]),"cost_usd":costs[j],"adjusted_open":prices[j]})
        equity=cash+float(np.dot(units,cl.loc[date].to_numpy()))
        log.append((date,equity,cash,total_cost))
    curve=pd.DataFrame(log,columns=["date","equity","cash","costs"]).set_index("date")
    r=curve.equity.pct_change(); r.iloc[0]=curve.equity.iloc[0]/capital-1
    peak=np.maximum.accumulate(np.r_[capital,curve.equity.to_numpy()])[1:]
    curve["drawdown"]=curve.equity/peak-1
    curve["exposure"]=1-curve.cash/curve.equity
    curve["return"]=r
    annualizer=252 if market=="ETF" else 365
    years=max(1,(days[-1]-days[0]).days+1)/365.25
    sd=r.std(ddof=1)
    metrics={"total_return":float(curve.equity.iloc[-1]/capital-1),
             "cagr":float((curve.equity.iloc[-1]/capital)**(1/years)-1),
             "sharpe":float(r.mean()/sd*math.sqrt(annualizer)) if sd>1e-12 else 0.,
             "max_dd":float(curve.drawdown.min()),"volatility":float(sd*math.sqrt(annualizer)),
             "end_value":float(curve.equity.iloc[-1]),"costs":float(total_cost),
             "trades":len(trades),"turnover_initial":float(turnover/capital),
             "exposure":float(curve.exposure.mean()),"from":str(days[0].date()),"through":str(days[-1].date())}
    return Simulation(curve,pd.DataFrame(trades,columns=["signal_date","date","symbol","side","notional_usd","cost_usd","adjusted_open"]),metrics)

def experiment(data,market,capital=10000.,bps=15.):
    signals=build_signals(data,market); results={}
    for label,(s,e) in PERIODS.items():
        results[label]={}
        for n in (BENCHMARK,CASH,*CANDIDATES):
            results[label][n]=simulate(data,signals.get(n),s,e,capital,bps,market,n==BENCHMARK,n==CASH)
    # Selection only on validation metrics. Stable tie-break by fixed candidate order.
    champion=max(CANDIDATES,key=lambda n:results["Validare"][n].metrics["sharpe"])
    s,e=PERIODS["Test"]
    stress=simulate(data,signals[champion],s,e,capital,2*bps,market)
    stress_bench=simulate(data,None,s,e,capital,2*bps,market,benchmark=True)
    m=results["Test"][champion].metrics; b=results["Test"][BENCHMARK].metrics
    criteria={
      "Profit net pozitiv":m["total_return"]>0,
      "Randament peste benchmark":m["total_return"]>b["total_return"],
      "Sharpe peste benchmark":m["sharpe"]>b["sharpe"],
      "Drawdown nu mai mare decât benchmark":m["max_dd"]>=b["max_dd"],
      "Rezistă la cost dublu (profit și randament peste benchmark)":stress.metrics["total_return"]>0 and stress.metrics["total_return"]>stress_bench.metrics["total_return"],
    }
    return {"market":market,"capital":capital,"bps":bps,"champion":champion,"results":results,
            "stress":stress,"stress_bench":stress_bench,"criteria":criteria,"signals":signals}
