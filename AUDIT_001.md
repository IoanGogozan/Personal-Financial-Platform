# AUDIT_001 — QuantLab Personal v0.1

**27 decembrie 2026 · Verdict PASS pentru motorul de backtesting pe snapshotul fix, după corecții.** Cele 42 de simulări inițiale se reproduc, iar cele 42 de recalculări trec verificările de contabilitate și de cronologie. Proveniența datelor este coroborată prin eșantionare. Autenticitatea fiecărei cotații și fiabilitatea prospectivă a strategiilor rămân nevalidate.

## Arhitectură și domeniu

- `market_data.py` descarcă sau importă răspunsurile furnizorului, normalizează sesiunile, ajustează prețurile și încarcă snapshotul local. `strategies.py` produce ponderi după închidere folosind contractul FinRL-X din `vendor/finrl_x/`. Modelul ML folosește scikit-learn.
- `engine.py` gestionează numerarul, pozițiile și costurile, apoi calculează indicatorii și aplică protocolul fix de selecție. `app.py` prezintă experimentul în Streamlit. `generate_report.py` exportă același experiment în CSV și HTML.
- Reproducere pe Windows cu Python 3.12.10, pandas 2.2.3, NumPy 2.3.5, scikit-learn 1.8.0 și Streamlit 1.69.0. Capital inițial de 10.000 USD, cost per sens de 15 bps pentru ETF și 30 bps pentru Crypto. Stres la 30/60 bps.

## Constatări și modificări

| ID | Gravitate | Dovadă și efect | Modificare |
|---|---|---|---|
| A01 | Ridicată | La începutul fiecărei perioade, simulatorul putea executa la primul open ultimul semnal disponibil, chiar dacă open-ul imediat următor semnalului trecuse. Într-un caz sintetic a investit aproape tot capitalul pe baza unui semnal vechi. Rularea codului inițial a generat 33 de ordine individuale cu acest decalaj (ETF 21, Crypto 12). | `engine.py` cere semnal pe sesiunea imediat precedentă inclusiv la începutul perioadei. Portofoliul pornește în numerar și așteaptă un semnal eligibil. După corecție, 0 ordine decalate în cele 42 de simulări. |
| A02 | Medie | Benchmarkul rămânea integral în numerar dacă simularea începea pe prima bară disponibilă. Defectul este reproductibil pe date sintetice. Snapshotul arhivat are istoric anterior fiecărei perioade, deci rezultatele benchmarkului rămân identice. | `engine.py` execută achiziția predefinită la primul open al perioadei. Câmpul datei semnalului este gol dacă lipsește sesiunea anterioară. |
| A03 | Medie | O serie trunchiată la capăt putea trece verificarea dacă hashul corespundea CSV-ului, dar manifestul declara încă vechiul interval. Loaderul returna un interval comun mai scurt fără eroare. | `market_data.py` verifică pentru fiecare simbol cerut unicitatea intrării din manifest, validitatea datelor calendaristice, numărul de rânduri, capetele seriei și limita `cutoff`. |
| A04 | Ridicată pentru generalizare | Cele șapte instrumente au fost alese retrospectiv și sunt disponibile la finalul snapshotului. Lipsesc universurile istorice și candidații ieșiți din piață. | Limitare a experimentului. Universul și obiectivele au fost păstrate. |
| A05 | Medie | Răspunsurile JSON originale lipsesc. Hashurile lor și ajustările exacte din momentul capturii nu pot fi verificate independent. | Limitare de proveniență consemnată. Snapshotul a fost păstrat. |

`tests/test_audit_regressions.py` conține câte un test pentru A01–A03. Datele originale, strategiile, interfața și exporturile istorice au fost păstrate. `results/` și `PRIMUL_TEST.html` rămân referința inițială. Tabelul din acest raport conține rezultatele corectate.

## Integritatea și proveniența datelor

- `data/prices.csv` are SHA-256 `e1ece472228fa96f71d7b0001392b3372f88ae693807fc8370c0c56b095106fa`, identic cu manifestul și înainte/după audit. Manifestul are SHA-256 `61437e636b99f0e472c727f285fd3a0249c18987c59978c1f4f2a7a1066f6f59`, identic înainte/după. Manifestul declară capturarea la 14:10:51 UTC pe 27 decembrie 2026 și cutoff 26 decembrie.
- 19.552 rânduri, fără duplicate dată–simbol, valori lipsă, prețuri nefinite sau nepozitive în seriile comune și volume negative. Toate cele șapte numere de rânduri și capete de serie concordă cu manifestul. Cele cinci ETF-uri au câte 2.513 sesiuni identice între 27 decembrie 2016 și 24 decembrie 2026, fără weekenduri. BTC are 3.652 rânduri. ETH are 3.335. Intervalul comun Crypto are 3.335 zile UTC consecutive de la 9 noiembrie 2017 până la cutoff.
- Data finală ETF și absența sesiunilor din 25 decembrie 2026 și 9 ianuarie 2025 concordă cu calendarul și anunțul NYSE. Verificarea calendarului ETF a fost punctuală. O sesiune lipsă simultan pentru toate activele nu poate fi detectată din pivotul intern singur. [Calendar NYSE](https://www.nyse.com/trade/hours-calendars), [Anunț NYSE pentru 9 ianuarie 2025](https://ir.theice.com/press/news-details/2024/The-New-York-Stock-Exchange-Will-Close-Markets-on-January-9-to-Honor-the-Passing-of-Former-President-Jimmy-Carter-on-National-Day-of-Mourning/default.aspx)
- Eșantionul din 24 decembrie 2026 pentru SPY, BTC-USD și ETH-USD concordă cu Yahoo Finance la precizia paginilor publice pentru open, close ajustat și volum. O pagină Yahoo capturată pentru ETH pe 26 decembrie afișa un close de 1.574,97 USD, față de 1.578,08 USD în fișier. Starea sesiunii la capturarea paginii și cauza diferenței nu pot fi stabilite din arhiva locală. Eșantionarea coroborează furnizorul. Nu certifică toate cotațiile sau proveniența la nivel de răspuns original. [SPY](https://finance.yahoo.com/quote/SPY/history/), [BTC-USD](https://finance.yahoo.com/quote/BTC-USD/history/?filter=history), [ETH-USD](https://finance.yahoo.com/quote/ETH-USD/history/), [ETH-USD, pagina regională](https://es.finance.yahoo.com/quote/ETH-USD/history/)
- Convenția furnizorului este close ajustat pentru splituri și distribuții. Codul aplică raportul close ajustat/close brut și la open. Reconstituirea exactă a factorilor ar necesita răspunsurile originale. [Metodologia Yahoo](https://in.help.yahoo.com/kb/adjusted-close-sln28256.html)

## Verificarea motorului

- **Randament net** — capital final/capital inițial − 1. Capitalul zilnic este numerar plus poziții evaluate la close. Primul randament zilnic pornește de la capitalul inițial. Costurile sunt incluse în capital. Pozițiile finale rămân evaluate la close, fără lichidare și fără comision terminal. CAGR anualizează raportul capitalurilor folosind zile calendaristice inclusive împărțite la 365,25.
- **Sharpe** — media randamentelor zilnice nete împărțită la abaterea standard de eșantion, înmulțită cu √252 pentru ETF sau √365 pentru Crypto. Rata fără risc este zero. Codul returnează zero pentru deviație standard de cel mult 10⁻¹². Auto-corelația randamentelor poate afecta interpretarea anualizării.
- **Drawdown** — capital zilnic/maxim cumulativ − 1, cu capitalul inițial inclus în maxim. Drawdown maxim este minimul seriei. Frecvența zilnică nu surprinde pierderile intraday.
- **Costuri** — simulatorul rezolvă prin bisecție `E_net + r × Σ|wᵢ × E_net − Vᵢ| = E_brut`, unde `r = bps/10.000` și `Vᵢ` este valoarea poziției vechi la open. Diferența absolută de notional e taxată la cumpărare și vânzare, iar ponderea nealocată rămâne numerar. Randamentul, Sharpe, drawdown și costul total au fost recalculate separat din curbe și jurnal pentru toate cele 42 de simulări, înainte și după corecții.

## Cronologie, bias și supraînvățare

| Perioadă | ETF, sesiuni efective | Crypto, zile efective |
|---|---|---|
| Dezvoltare 2018–2022 | 2018-01-02–2022-12-30 · 1.259 | 2018-01-01–2022-12-31 · 1.826 |
| Validare 2023–2024 | 2023-01-03–2024-12-31 · 502 | 2023-01-01–2024-12-31 · 731 |
| Test retrospectiv 2025–2026 | 2025-01-02–2026-12-24 · 497 | 2025-01-01–2026-12-26 · 725 |

- Perioadele sunt disjuncte, cu reset la 10.000 USD în fiecare simulare. Semnalele folosesc istoricul anterior pentru ferestre și antrenare, în timp ce selecția citește exclusiv Sharpe din validare. Ordinea fixă a candidaților departajează egalitățile. Criteriile și stresul din test evaluează candidatul selectat.
- Momentum, SMA și caracteristicile Ridge folosesc date până la close-ul deciziei. Eticheta Ridge pentru sesiunea `j` folosește open-urile `j+1` și `j+step+1`. La decizia `i`, felia de antrenare se oprește exclusiv la `i-step`, deci ultima etichetă admisă se maturizează cel târziu la open-ul `i`. Standardizarea se ajustează pe același eșantion de antrenare. Reantrenarea pe informație deja observată în test face parte din regula walk-forward.
- Trunchierea seriilor la fiecare limită de dezvoltare și validare produce aceleași semnale ca seria completă pentru toate cele cinci strategii, pe ambele piețe. Testul automat care modifică SPY în perioada de test confirmă că selecția ETF rămâne aceeași. Verificările arată cauzalitatea pe snapshot, cu rezerva revizuirilor furnizorului și a granularității temporale. În Crypto, close-ul și open-ul următor sunt la aceeași graniță UTC la rezoluția barelor. Datele zilnice nu probează că semnalul poate fi calculat și executat la acel preț.
- Există risc de supraînvățare din selecția între cinci candidați, univers, parametri și perioade alese retrospectiv. Istoricul deciziilor de cercetare nu permite verificarea alegerilor ex ante. Perioada de test este deja cunoscută, iar rezultate mai bune ale altor strategii rămân exploratorii.

## Rezultate înainte și după

Cele 42 de rânduri din `results/baseline_metrics.csv`, cele 42 de curbe, cele două jurnale ale candidaților și cele două curbe de stres au fost reproduse cu toleranță numerică absolută de 10⁻⁸ și relativă de 10⁻⁹ pentru comparația cu arhiva. Tabelul folosește valorile rotunjite **inițial → corectat**. 16 simulări își schimbă randamentul net cu peste 10⁻¹⁰, toate prin A01.

| Piață | Perioadă | Strategie | Randament net | Sharpe | Drawdown maxim | Cost USD |
|---|---|---|---:|---:|---:|---:|
| ETF | Dezvoltare | Buy & hold | 55.28% → 55.28% | 0.517 → 0.517 | -33.72% → -33.72% | 14.98 → 14.98 |
| ETF | Dezvoltare | Numerar | 0.00% → 0.00% | 0.000 → 0.000 | 0.00% → 0.00% | 0.00 → 0.00 |
| ETF | Dezvoltare | Ponderi egale | 38.01% → 37.43% | 0.516 → 0.511 | -25.92% → -25.92% | 86.45 → 86.09 |
| ETF | Dezvoltare | Trend SMA 100 | 17.83% → 17.32% | 0.437 → 0.427 | -13.58% → -13.58% | 526.09 → 523.80 |
| ETF | Dezvoltare | Momentum 63 | 18.32% → 17.30% | 0.302 → 0.290 | -36.54% → -36.54% | 1528.76 → 1515.60 |
| ETF | Dezvoltare | Momentum 126 + trend | 0.68% → -0.19% | 0.080 → 0.068 | -29.87% → -29.87% | 880.57 → 873.02 |
| ETF | Dezvoltare | ML Ridge | -22.90% → -22.90% | -0.124 → -0.124 | -40.29% → -40.29% | 1696.09 → 1696.09 |
| ETF | Validare | Buy & hold | 56.55% → 56.55% | 1.818 → 1.818 | -9.97% → -9.97% | 14.98 → 14.98 |
| ETF | Validare | Numerar | 0.00% → 0.00% | 0.000 → 0.000 | 0.00% → 0.00% | 0.00 → 0.00 |
| ETF | Validare | Ponderi egale | 39.89% → 40.96% | 1.551 → 1.594 | -10.73% → -10.73% | 37.58 → 37.69 |
| ETF | Validare | Trend SMA 100 | 25.18% → 25.25% | 1.249 → 1.252 | -6.42% → -6.42% | 152.01 → 152.09 |
| ETF | Validare | Momentum 63 | 5.57% → 6.28% | 0.268 → 0.294 | -12.32% → -12.32% | 717.39 → 707.17 |
| ETF | Validare | Momentum 126 + trend | 19.56% → 19.56% | 0.802 → 0.802 | -9.96% → -9.96% | 675.87 → 675.87 |
| ETF | Validare | ML Ridge | 30.52% → 30.93% | 1.169 → 1.184 | -11.12% → -11.12% | 836.78 → 824.37 |
| ETF | Test | Buy & hold | 28.28% → 28.28% | 0.797 → 0.797 | -18.76% → -18.76% | 14.98 → 14.98 |
| ETF | Test | Numerar | 0.00% → 0.00% | 0.000 → 0.000 | 0.00% → 0.00% | 0.00 → 0.00 |
| ETF | Test | Ponderi egale | 25.15% → 25.15% | 0.852 → 0.852 | -13.03% → -13.03% | 40.04 → 40.04 |
| ETF | Test | Trend SMA 100 | 17.85% → 17.85% | 0.989 → 0.989 | -7.06% → -7.06% | 188.02 → 188.02 |
| ETF | Test | Momentum 63 | 12.44% → 12.44% | 0.452 → 0.452 | -14.35% → -14.35% | 569.76 → 569.76 |
| ETF | Test | Momentum 126 + trend | 41.79% → 41.79% | 1.255 → 1.255 | -12.91% → -12.91% | 247.31 → 247.31 |
| ETF | Test | ML Ridge | 9.66% → 9.66% | 0.323 → 0.323 | -24.33% → -24.33% | 867.60 → 867.60 |
| Crypto | Dezvoltare | Buy & hold | 16.91% → 16.91% | 0.416 → 0.416 | -81.53% → -81.53% | 29.91 → 29.91 |
| Crypto | Dezvoltare | Numerar | 0.00% → 0.00% | 0.000 → 0.000 | 0.00% → 0.00% | 0.00 → 0.00 |
| Crypto | Dezvoltare | Ponderi egale | 60.93% → 34.83% | 0.531 → 0.486 | -87.94% → -87.94% | 388.93 → 328.26 |
| Crypto | Dezvoltare | Trend SMA 100 | 565.45% → 565.45% | 0.992 → 0.992 | -59.08% → -59.08% | 2398.27 → 2398.27 |
| Crypto | Dezvoltare | Momentum 63 | 95.60% → 95.60% | 0.556 → 0.556 | -75.42% → -75.42% | 3591.32 → 3591.32 |
| Crypto | Dezvoltare | Momentum 126 + trend | 824.15% → 824.15% | 1.037 → 1.037 | -66.37% → -66.37% | 4883.48 → 4883.48 |
| Crypto | Dezvoltare | ML Ridge | 0.27% → 0.27% | 0.362 → 0.362 | -84.94% → -84.94% | 3994.07 → 3994.07 |
| Crypto | Validare | Buy & hold | 462.91% → 462.91% | 2.009 → 2.009 | -26.18% → -26.18% | 29.91 → 29.91 |
| Crypto | Validare | Numerar | 0.00% → 0.00% | 0.000 → 0.000 | 0.00% → 0.00% | 0.00 → 0.00 |
| Crypto | Validare | Ponderi egale | 304.88% → 292.66% | 1.642 → 1.612 | -35.38% → -35.38% | 177.69 → 172.83 |
| Crypto | Validare | Trend SMA 100 | 105.16% → 105.16% | 1.099 → 1.099 | -38.53% → -38.53% | 666.31 → 666.31 |
| Crypto | Validare | Momentum 63 | 104.12% → 104.12% | 1.040 → 1.040 | -40.50% → -40.50% | 1850.45 → 1850.45 |
| Crypto | Validare | Momentum 126 + trend | 120.47% → 120.47% | 1.143 → 1.143 | -35.88% → -35.88% | 1276.07 → 1276.07 |
| Crypto | Validare | ML Ridge | 66.93% → 59.76% | 0.820 → 0.768 | -33.05% → -33.05% | 1778.52 → 1703.36 |
| Crypto | Test | Buy & hold | -47.39% → -47.39% | -0.469 → -0.469 | -65.52% → -65.52% | 29.91 → 29.91 |
| Crypto | Test | Numerar | 0.00% → 0.00% | 0.000 → 0.000 | 0.00% → 0.00% | 0.00 → 0.00 |
| Crypto | Test | Ponderi egale | -48.86% → -50.66% | -0.333 → -0.366 | -68.52% → -68.52% | 79.21 → 77.46 |
| Crypto | Test | Trend SMA 100 | 7.66% → 3.88% | 0.273 → 0.211 | -31.49% → -31.49% | 404.72 → 391.54 |
| Crypto | Test | Momentum 63 | 23.33% → 18.93% | 0.458 → 0.414 | -43.32% → -43.32% | 610.45 → 589.74 |
| Crypto | Test | Momentum 126 + trend | 13.52% → 9.47% | 0.356 → 0.302 | -30.53% → -30.53% | 442.95 → 428.22 |
| Crypto | Test | ML Ridge | -52.92% → -54.27% | -0.500 → -0.530 | -69.66% → -69.66% | 1044.11 → 954.95 |

Candidatul selectat rămâne **Ponderi egale** pe ambele piețe. ETF îndeplinește **3/5** criterii, Crypto **1/5**, înainte și după audit. La cost dublu, ETF obține **24,70% → 24,70%** față de **28,09%** pentru benchmark. Crypto obține **−49,30% → −51,08%** față de **−47,55%** pentru benchmark.

## Teste și limite rămase

| Verificare | Rezultat |
|---|---|
| Testele originale înainte de modificări | 9 trecute, 0 eșuate |
| Cele trei regresii rulate pe codul inițial | 0 trecute, 3 eșuate conform defectelor A01–A03 |
| Suita completă după corecții | 12 trecute, 0 eșuate |
| Invarianța semnalelor la trunchiere | 20/20 comparații trecute |
| Reproducere și verificare numerică | 42/42 inițial și 42/42 recalculări corectate |
| Dependențe Python | `pip check` fără incompatibilități |
| Streamlit AppTest | ETF, Crypto și Crypto cu 35 bps rulate fără excepții |

Comanda suitei pe Windows este `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`. Pentru a reproduce rezultatele corectate fără a suprascrie arhiva, apelează `engine.experiment(load_market(piață)[0], piață, 10000, cost_bps)` pentru perechile ETF/15 și Crypto/30.

Execuția folosește open ajustat, poziții fracționare și cost fix. Lichiditatea, slippage-ul variabil, taxele, dobânda, conversia valutară și impactul de piață sunt în afara modelului. Confirmarea sursei brute, un calendar extern exhaustiv și o evaluare prospectivă rămân deschise. **PASS** se aplică fiabilității calculelor și cauzalității motorului retrospectiv în condițiile testate.
