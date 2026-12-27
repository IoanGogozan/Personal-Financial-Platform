from pathlib import Path
import json
import pandas as pd
import streamlit as st
from market_data import ROOT, load_market, MARKETS
from engine import experiment
from strategies import BENCHMARK,CASH,CANDIDATES,DESCRIPTIONS

st.set_page_config(page_title="QuantLab Personal", page_icon="📈", layout="wide")
st.markdown("""
<style>
.block-container {max-width: 1420px;padding-top:2.1rem}
[data-testid="stMetric"] {background: #111e30;border:1px solid #26364a;border-radius:12px;padding:14px}
[data-testid="stMetricLabel"] {color:#b5c4d7}
[data-testid="stMetricValue"] {color:#f0f5fa}
[data-testid="stSidebar"] {border-right:1px solid #26364a}
</style>
""",unsafe_allow_html=True)
st.sidebar.header("Configurare")
market=st.sidebar.selectbox("Piață",["ETF","Crypto"],format_func=lambda s:"ETF-uri (SUA)" if s=="ETF" else "Crypto (BTC/ETH)")
capital=st.sidebar.number_input("Capital virtual (USD)",min_value=1000,max_value=1000000,value=10000,step=1000)
default_cost=15.0 if market=="ETF" else 30.0
bps=st.sidebar.number_input("Cost total / sens (bps)",min_value=0.0,max_value=250.0,value=default_cost,step=5.0,key=f"cost_{market}",
                             help="15 bps = 0,15% aplicat fiecărei cumpărări/vânzări; include aproximativ comision, spread și slippage.")
st.sidebar.caption("Perioade fixe: dezvoltare 2018–22, validare 2023–24, test retrospectiv 2025–26. Schimbarea costurilor este analiză de sensibilitate, nu un nou test independent.")
st.sidebar.divider()
st.sidebar.info("Doar simulare. Fără broker, chei API sau bani reali.")
st.title("QuantLab Personal")
st.caption("Laborator privat de cercetare cantitativă · v0.1 · backtesting istoric")
@st.cache_data(show_spinner=False)
def compute(market,capital,bps,data_hash):
    data,manifest=load_market(market)
    return experiment(data,market,capital,bps),manifest

manifest=json.loads((ROOT/"data/manifest.json").read_text(encoding="utf-8"))
with st.spinner("Rulez strategiile și verific costurile..."):
    ex,manifest=compute(market,float(capital),float(bps),manifest["csv_sha256"])
n=ex["champion"]; test=ex["results"]["Test"]; candidate=test[n]; base=test[BENCHMARK]
m=candidate.metrics; b=base.metrics; passed=sum(ex["criteria"].values())
st.markdown(f"**Candidat selectat pe validare: {n}**  ·  Benchmark: {MARKETS[market][0]}  ·  {m['from']} → {m['through']}")
cols=st.columns(4)
cols[0].metric("Randament net",f"{m['total_return']:+.2%}",f"{(m['total_return']-b['total_return'])*100:+.2f} pp vs benchmark")
cols[1].metric("Capital final",f"${m['end_value']:,.2f}")
cols[2].metric("Drawdown maxim",f"{m['max_dd']:.2%}")
cols[3].metric("Criterii îndeplinite",f"{passed}/{len(ex['criteria'])}")
if passed==len(ex["criteria"]):
    st.success("Toate criteriile retrospective sunt îndeplinite. Următorul pas este un test prospectiv; nu autorizează tranzacții reale.")
else:
    st.warning("Candidatul nu trece toate criteriile retrospective. Nu îl promovăm la bani reali.")
tab1,tab2,tab3,tab4=st.tabs(["Performanță","Validare & robustețe","Tranzacții simulate","Metodologie & surse"])
with tab1:
    period=st.radio("Perioadă",list(ex["results"]),index=2,horizontal=True)
    simulations=ex["results"][period]
    chosen=st.multiselect("Curbe afișate",list(simulations),default=list(dict.fromkeys([BENCHMARK,n,"Momentum 126 + trend","ML Ridge"])))
    if chosen:
        frame=pd.concat({k:simulations[k].curve.equity for k in chosen},axis=1)
        st.subheader("Evoluția capitalului virtual (USD)")
        st.line_chart(frame,height=350)
        st.subheader("Scădere față de maxim (%)")
        dd=pd.concat({k:simulations[k].curve.drawdown*100 for k in chosen},axis=1)
        st.line_chart(dd,height=200)
    rows=[]
    for k,sim in simulations.items():
        a=sim.metrics
        rows.append({"Strategie":k,"Randament %":round(a["total_return"]*100,2),"CAGR %":round(a["cagr"]*100,2),
                     "Drawdown %":round(a["max_dd"]*100,2),"Sharpe":round(a["sharpe"],2),
                     "Capital USD":round(a["end_value"],2),"Costuri USD":round(a["costs"],2),"Ordine":a["trades"]})
    df=pd.DataFrame(rows)
    st.dataframe(df,hide_index=True,width="stretch")
    st.download_button("Descarcă tabelul CSV",df.to_csv(index=False).encode("utf-8-sig"),f"rezultate_{market}_{period}.csv","text/csv")
with tab2:
    st.subheader("Selecție fără folosirea perioadei de test")
    st.caption("Sharpe anualizat (rata fără risc 0%) pe 2023–2024. Doar aceste valori decid candidatul. Benchmarkul și numerarul nu sunt candidați.")
    val=pd.DataFrame([{"Strategie":k,"Sharpe validare":round(ex["results"]["Validare"][k].metrics["sharpe"],3)}
                      for k in CANDIDATES]).sort_values("Sharpe validare",ascending=False)
    st.dataframe(val,hide_index=True,width="stretch")
    st.subheader("Verificarea criteriilor pe 2025–2026")
    for criterion,ok in ex["criteria"].items():
        st.write(("✅" if ok else "❌")+" "+criterion)
    stress=ex["stress"].metrics
    stress_base=ex["stress_bench"].metrics
    st.subheader(f"Stres: cost dublu ({2*bps:.0f} bps / sens)")
    a,c,d=st.columns(3)
    a.metric("Candidat",f"{stress['total_return']:+.2%}")
    c.metric("Benchmark",f"{stress_base['total_return']:+.2%}")
    d.metric("Cost candidat",f"${stress['costs']:,.2f}")
    st.caption("Acest stres folosește aceeași strategie, fără să o reoptimizeze.")
with tab3:
    selected=st.selectbox("Strategie pentru jurnal",list(test),index=list(test).index(n))
    journal=test[selected].trades
    st.write(f"{len(journal)} ordine simulate; date semnal la închidere, execuție la deschiderea următoare.")
    st.dataframe(journal,hide_index=True,width="stretch")
    st.download_button("Descarcă jurnal CSV",journal.to_csv(index=False).encode("utf-8-sig"),f"jurnal_{market}.csv","text/csv")
    st.caption("Prețurile sunt ajustate pentru evaluare istorică, nu sunt cotații executabile.")
with tab4:
    st.subheader("Strategii")
    for k,v in DESCRIPTIONS.items():
        st.markdown(f"**{k}** — {v}")
    st.subheader("Date și limitări")
    st.write("Yahoo Finance, cotații zilnice ajustate; USD. Fără completarea zilelor lipsă. Universul restrâns ales retrospectiv are risc de selecție și nu este reprezentativ pentru toate piețele.")
    source=pd.DataFrame(manifest["assets"])
    st.dataframe(source[["symbol","rows","from","through","currency"]],hide_index=True,width="stretch")
    st.caption(f"SHA-256 date: {manifest['csv_sha256']}")
    st.write("Testul 2025–2026 este retrospectiv; nu este un test orb prospectiv. Execuție idealizată la open ajustat, acțiuni fracționare, cost fix, lichiditate nelimitată; fără taxe, dobândă, impact dependent de volum sau conversie NOK/USD. Rezultatele nu sunt profit realizat.")
    st.write("FinRL-X: interfața publică BaseStrategy/StrategyResult, commit 4409abe. Simulator propriu pentru păstrarea explicită a numerarului; nu folosește motorul de tranzacționare FinRL-X și nu are agenți LLM integrați încă.")
    st.download_button("Manifestul sursei",json.dumps(manifest,indent=2),"manifest.json","application/json")
