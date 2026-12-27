"""FinRL-X StrategyResult interface; explicit causal target weights set after close."""
from dataclasses import dataclass
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from vendor.finrl_x.base_strategy import BaseStrategy, StrategyConfig, StrategyResult

BENCHMARK="Buy & hold"
CASH="Numerar"
CANDIDATES=("Ponderi egale", "Trend SMA 100", "Momentum 63", "Momentum 126 + trend", "ML Ridge")
DESCRIPTIONS={
 BENCHMARK:"Cumpără o singură dată SPY (ETF) sau BTC-USD (Crypto), apoi păstrează.",
 CASH:"Numerar USD, dobândă presupusă zero.",
 "Ponderi egale":"Reechilibrare periodică la ponderi egale.",
 "Trend SMA 100":"Alocă 1/N fiecărui activ peste media mobilă de 100 zile; restul în numerar.",
 "Momentum 63":"Primele 2 active ETF sau primul Crypto cu randament pozitiv în 63 sesiuni; alocare egală fixă pe sloturi.",
 "Momentum 126 + trend":"Momentum 126 sesiuni, cu filtru preț > SMA100, maxim 2 ETF sau 1 Crypto.",
 "ML Ridge":"Regresie Ridge pe caracteristici cauzale, recalibrare periodică; predicții pozitive, maxim 2 ETF sau 1 Crypto. Nu este LLM."
}
@dataclass
class LabConfig(StrategyConfig):
    step: int = 5
    slots: int = 2

def select(score, slots, eligible=None):
    score=score.dropna()
    score=score[score>0]
    if eligible is not None: score=score[eligible.reindex(score.index).fillna(False)]
    chosen=score.sort_values(ascending=False,kind="stable").head(slots).index
    return {c:1/slots for c in chosen}

def features(close):
    returns=close.pct_change()
    return {
      "r5":close.pct_change(5), "r21":close.pct_change(21), "r63":close.pct_change(63),
      "r126":close.pct_change(126), "vol21":returns.rolling(21).std(),
      "trend":close/close.rolling(100).mean()-1,
      "dd":close/close.rolling(126).max()-1,
    }

class LabStrategy(BaseStrategy):
    def generate_weights(self,data,target_date=None):
        close=data["close"]; op=data["open"]
        if target_date is not None:
            close=close.loc[:target_date]; op=op.loc[:target_date]
        name=self.config.name; step=self.config.step; slots=self.config.slots
        # Fixed decision cadence from first observed common session; never depends on future dates.
        dates=close.index[::step]
        w=pd.DataFrame(0.,index=dates,columns=close.columns)
        sma=close.rolling(100).mean()
        mom63=close.pct_change(63); mom126=close.pct_change(126)
        if name=="Ponderi egale": w.loc[:,:]=1/len(close.columns)
        elif name=="Trend SMA 100":
            w=(close.loc[dates]>sma.loc[dates]).astype(float)/len(close.columns)
        elif name in ("Momentum 63","Momentum 126 + trend"):
            for date in dates:
                if name=="Momentum 63": allocation=select(mom63.loc[date],slots)
                else: allocation=select(mom126.loc[date],slots,close.loc[date]>sma.loc[date])
                for symbol,a in allocation.items(): w.loc[date,symbol]=a
        elif name=="ML Ridge":
            fs=features(close)
            # Time x asset x feature; each target is next open -> open after step sessions.
            X=np.stack([f.to_numpy() for f in fs.values()],axis=2)
            y=(op.shift(-(step+1))/op.shift(-1)-1).to_numpy()
            model=None
            for k,i in enumerate(range(0,len(close),step)):
                # A target at j is known only at open j+step+1 <= current close i.
                mature=i-step
                if mature>=252 and (model is None or k%4==0):
                    lo=max(0,mature-750)
                    a=X[lo:mature].reshape(-1,X.shape[-1]); b=y[lo:mature].reshape(-1)
                    ok=np.isfinite(a).all(axis=1)&np.isfinite(b)
                    if ok.sum()>=200:
                        model=make_pipeline(StandardScaler(),Ridge(alpha=10.0))
                        model.fit(a[ok],b[ok])
                if model is not None:
                    a=X[i]; ok=np.isfinite(a).all(axis=1)
                    score=pd.Series(np.nan,index=close.columns)
                    if ok.any(): score.iloc[np.flatnonzero(ok)]=model.predict(a[ok])
                    for symbol,v in select(score,slots).items(): w.loc[close.index[i],symbol]=v
        else: raise ValueError(f"Strategie necunoscută: {name}")
        return StrategyResult(name,w,{"decision":"close","execution":"next open"})

def build_signals(data,market):
    step=5 if market=="ETF" else 7
    slots=2 if market=="ETF" else 1
    return {n:LabStrategy(LabConfig(name=n,step=step,slots=slots)).generate_weights(data).weights for n in CANDIDATES}
