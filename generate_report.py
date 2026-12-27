"""Reproduce the bundled baseline results and HTML report."""
from pathlib import Path
from io import BytesIO
import base64, html, json
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from market_data import ROOT,load_market
from engine import experiment
from strategies import BENCHMARK,CASH,CANDIDATES

OUT=ROOT/"results"
OUT.mkdir(exist_ok=True)
def plot(e):
    simul=e["results"]["Test"]; champ=e["champion"]
    fig,ax=plt.subplots(figsize=(9.2,3.35),layout="constrained")
    colors=["#90a5bb","#17a88e","#d39136","#9168d5"]
    names=list(dict.fromkeys([BENCHMARK,champ,"Momentum 126 + trend","ML Ridge"]))
    fig.patch.set_facecolor("#0c1928"); ax.set_facecolor("#0c1928")
    for name,color in zip(names,colors):
        x=simul[name].curve.equity
        ax.plot(x.index,x.values,label=name,color=color,linewidth=2 if name==champ else 1.4)
    ax.set_ylabel("Capital virtual (USD)",color="#a6b9cd")
    ax.grid(axis="y",alpha=.16,color="#b1c1d3")
    ax.tick_params(colors="#b7c8d9",labelsize=9)
    for spine in ax.spines.values(): spine.set_color("#273b51")
    legend=ax.legend(loc="upper left",facecolor="#112235",edgecolor="#2c4057",labelcolor="#d8e4f0",fontsize=8,ncol=2)
    f=BytesIO(); fig.savefig(f,format="png",dpi=150); plt.close(fig)
    return base64.b64encode(f.getvalue()).decode()
def pct(n): return f"{n*100:+.2f}%"
def esc(s): return html.escape(str(s))
sections=[]; rows=[]
for market,bps in (("ETF",15),("Crypto",30)):
    data,manifest=load_market(market)
    e=experiment(data,market,10000,bps); results=e["results"]; champ=e["champion"]
    t=results["Test"]; c=t[champ].metrics; bench=t[BENCHMARK].metrics
    for period,strategies in results.items():
        for n,sim in strategies.items():
            rows.append({"market":market,"period":period,"strategy":n,"selected_validation":n==champ,"cost_bps":bps,**sim.metrics})
            sim.curve.to_csv(OUT/f"{market}_{period}_{n.replace(' ','_').replace('&','and')}_equity.csv")
    t[champ].trades.to_csv(OUT/f"{market}_selected_test_trades.csv",index=False)
    e["stress"].curve.to_csv(OUT/f"{market}_selected_test_stress.csv")
    table=""
    for n in (BENCHMARK,CASH,*CANDIDATES):
        v=results["Validare"][n].metrics; m=t[n].metrics
        table+=f"<tr class='{'selected' if n==champ else ''}'><td>{esc(n)}{' · selectat' if n==champ else ''}</td><td>{v['sharpe']:.2f}</td><td class='{'positive' if m['total_return']>0 else 'negative'}'>{pct(m['total_return'])}</td><td>{m['max_dd']:.2%}</td><td>{m['sharpe']:.2f}</td><td>${m['costs']:,.2f}</td></tr>"
    criteria="".join(f"<li><span class='{'positive' if ok else 'negative'}'>{'✓' if ok else '✗'}</span> {esc(x)}</li>" for x,ok in e["criteria"].items())
    passed=sum(e["criteria"].values())
    sections.append(f"""
<section>
<div class="section-head"><div><span class="eyebrow">{'ETF-URI SUA' if market=='ETF' else 'CRIPTOMONEDE'}</span><h2>{'SPY · QQQ · IWM · TLT · GLD' if market=='ETF' else 'BTC · ETH'}</h2><p>{c['from']} – {c['through']} · Cost {bps/100:.2f}% pe fiecare sens</p></div><span class="badge">{'NEPROMOVAT' if passed<5 else 'DE VERIFICAT PROSPECTIV'} · {passed}/5 criterii</span></div>
<div class="metrics"><div><small>Candidat selectat pe validare</small><b>{esc(champ)}</b></div><div><small>Randament candidat (net)</small><b class="{'positive' if c['total_return']>0 else 'negative'}">{pct(c['total_return'])}</b></div><div><small>Benchmark buy &amp; hold</small><b>{pct(bench['total_return'])}</b></div><div><small>Drawdown candidat</small><b>{c['max_dd']:.2%}</b></div></div>
<img class="chart" src="data:image/png;base64,{plot(e)}" alt="Evoluția capitalului în perioada de test">
<div class="scroll"><table><thead><tr><th>Strategie</th><th>Sharpe validare</th><th>Randament test</th><th>Drawdown test</th><th>Sharpe test</th><th>Costuri test</th></tr></thead><tbody>{table}</tbody></table></div>
<div class="two"><div><h3>Verificări ale candidatului</h3><ul>{criteria}</ul></div><div><h3>Cost dublu, fără reoptimizare</h3><p>Candidat: <strong>{pct(e['stress'].metrics['total_return'])}</strong><br>Benchmark: {pct(e['stress_bench'].metrics['total_return'])}<br>Cost total candidat: ${e['stress'].metrics['costs']:.2f}</p></div></div>
</section>""")
pd.DataFrame(rows).to_csv(OUT/"baseline_metrics.csv",index=False,encoding="utf-8-sig")
assets=manifest["assets"]
source_rows="".join(f"<tr><td>{esc(a['symbol'])}</td><td>{a['rows']}</td><td>{esc(a['from'])}</td><td>{esc(a['through'])}</td></tr>" for a in assets)
doc=f"""<!doctype html><html lang="ro"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>QuantLab Personal — Primul test</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#091320;color:#e8eff7;font:15px/1.55 system-ui,sans-serif}}main{{max-width:1080px;margin:auto;padding:36px 24px}}header{{border-bottom:1px solid #293d53;padding:0 0 28px}}h1{{font-size:clamp(34px,5vw,52px);letter-spacing:-2px;line-height:1.05;margin:10px 0 14px}}h2{{font-size:23px;margin:6px 0;letter-spacing:-.6px}}h3{{font-size:16px;margin:0 0 8px}}p{{margin:5px 0;color:#acbed2}}.eyebrow{{font-size:12px;letter-spacing:1.9px;color:#4cd3be;font-weight:700}}.banner{{border-left:3px solid #e8ae57;padding:12px 16px;background:#1e2430;margin-top:22px}}.banner strong{{color:#f8ca83}}section{{margin:24px 0;background:#0f1f30;border:1px solid #263c52;border-radius:16px;padding:22px}}.section-head{{display:flex;justify-content:space-between;gap:16px;align-items:center;flex-wrap:wrap}}.badge{{border:1px solid #7c6542;color:#f4c783;background:#30291f;padding:6px 10px;border-radius:8px;font-size:12px;font-weight:700}}.metrics{{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:18px 0}}.metrics div{{border:1px solid #294159;border-radius:10px;padding:14px;background:#12263a}}small{{display:block;color:#a6b9cd;font-size:11px}}b{{display:block;font-size:22px;letter-spacing:-.5px}}.positive{{color:#4cd3be}}.negative{{color:#ff8e8e}}.chart{{display:block;width:100%;border-radius:10px;margin:14px 0}}.scroll{{overflow-x:auto}}table{{width:100%;border-collapse:collapse;font-size:13px;white-space:nowrap}}td,th{{border-bottom:1px solid #283b50;padding:10px;text-align:right}}td:first-child,th:first-child{{text-align:left}}th{{color:#b0c3d7;font-weight:600;background:#11263b}}.selected{{background:#17374a}}.two{{display:grid;grid-template-columns:1.5fr 1fr;gap:18px;padding:20px 2px 0}}ul{{list-style:none;padding:0;margin:6px 0}}li{{padding:3px 0;color:#c9d7e4}}li span{{font-weight:bold;padding-right:7px}}a{{color:#62d9c8}}footer{{color:#9fb1c4;font-size:12px}}@media(max-width:700px){{main{{padding:24px 12px}}section{{padding:15px}}.metrics{{grid-template-columns:repeat(2,1fr)}}.two{{grid-template-columns:1fr}}b{{font-size:18px}}}}
</style></head><body><main><header><div class="eyebrow">QUANTLAB PERSONAL / V0.1</div><h1>Primul test<br>pe date reale.</h1><p>27 decembrie 2026 · Capital virtual 10.000 USD / strategie · 7 instrumente</p><div class="banner"><strong>Concluzie:</strong> niciunul dintre cei doi candidați aleși exclusiv pe validare nu trece toate criteriile din perioada de test. Strategiile promițătoare observate ulterior sunt ipoteze pentru un test prospectiv, nu dovezi validate.</div></header>
<section><h2>Protocolul experimentului</h2><p>Dezvoltare 2018–2022 · Validare 2023–2024 · Test retrospectiv 2025–2026.
Semnal după închiderea sesiunii, execuție la deschiderea următoare; poziții long-only și numerar; alocare fracționară; cost aproximativ fix per sens. Selectăm candidatul cu Sharpe maxim pe validare între cinci strategii, fără benchmark și numerar. Nu îl înlocuim după ce vedem testul.</p></section>
{''.join(sections)}
<section><h2>Surse și limitări</h2><p>Date zilnice Yahoo Finance; ajustare pentru dividende/splituri. Data curentă incompletă exclusă. Manifestul SHA-256 este în arhivă.</p><div class="scroll"><table><thead><tr><th>Instrument</th><th>Observații</th><th>Prima dată</th><th>Ultima dată</th></tr></thead><tbody>{source_rows}</tbody></table></div><p style="margin-top:14px">Interval retrospectiv, nu validare prospectivă. Univers mic ales retrospectiv; risc de selecție, distribuții diferite în viitor, date nepunctuale; execuție idealizată pe open ajustat, costuri constante, fără taxe, impact de piață, dobândă sau curs NOK/USD. Datele inițiale pot avea erori. ML Ridge este un model statistic, nu un LLM. Nu există ordine reale.</p><p>Surse: <a href="https://finance.yahoo.com/">Yahoo Finance</a> · <a href="https://github.com/AI4Finance-Foundation/FinRL-Trading/tree/4409abe925c904e570be78ebfb5e77ac3491dff8">FinRL-X (interfața strategiilor)</a>. Motor propriu auditat cu teste automate.</p></section>
<footer>QuantLab Personal · Cercetare experimentală privată. Rezultatele istorice nu garantează rezultate viitoare.</footer></main></body></html>"""
(ROOT/"PRIMUL_TEST.html").write_text(doc,encoding="utf-8")
print("Raport generat:",ROOT/"PRIMUL_TEST.html")
