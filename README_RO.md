# QuantLab Personal v0.1

**Laborator personal de cercetare financiară, doar simulare.** Nu are acces la conturi de broker, nu poate trimite ordine reale și nu cere chei API. Cod editabil.

## Pornire pe Windows (16 GB RAM)

1. Extrage complet ZIP-ul într-un folder normal (nu rula fișierele direct din arhivă).
2. Dacă nu ai Python 3.11–3.13 x64, instalează Python 3.12 x64 de la https://www.python.org/downloads/windows/ și activează opțiunea de adăugare în PATH. 
3. Dublu clic pe START_WINDOWS.bat. Prima pornire creează un mediu virtual .venv și instalează bibliotecile gratuite; necesită conexiune la internet.
4. Se deschide o pagină în browser la http://127.0.0.1:8501. Dacă nu, deschide adresa manual. Aplicația ascultă numai pe calculatorul local.
5. Selectează ETF-uri sau Crypto. Poți schimba capitalul și costul per ordin, vedea performanța, jurnalul și exporta CSV. Pentru oprire: Ctrl+C în fereastra de comandă.

Dacă Windows afișează un avertisment, verifică sursa și inspectează fișierul .bat înainte să rulezi; nu dezactiva protecția sistemului. Scriptul este text editabil. Pentru probleme, copiază mesajul exact de eroare.
Nu este necesar un GPU, cont de broker sau abonament AI pentru v0.1.

Poți deschide PRIMUL_TEST.html direct din folder chiar înainte de instalare: raport local, fără dependențe.

## Ce conține
- Date istorice zilnice reale Yahoo Finance: SPY, QQQ, IWM, TLT, GLD, BTC-USD, ETH-USD; ultimul snapshot la 27 decembrie 2026. Manifestul în data/manifest.json include URL-urile, intervalele și hash-ul CSV.
- Două piețe testate separat, deoarece calendarele și costurile diferă.
- 5 strategii: ponderi egale, trend SMA100, momentum 63, momentum 126 + trend, machine learning Ridge; comparate cu buy & hold SPY/BTC și numerar.
- Capital virtual standard 10.000 USD și cost total ipotetic 15 bps ETF / 30 bps crypto per sens (1 bp = 0,01%).
- Semnal la închidere -> ordin la următoarea deschidere. Costuri aplicate înainte de calculul ponderilor, fără short/leverage, numerarul nealocat este păstrat.
- Perioade cronologice: dezvoltare 2018–2022, selecție pe validare 2023–2024, test retrospectiv 2025–2026.
- Candidatul este ales doar după Sharpe pe validare; criteriile din test includ randament, Sharpe, drawdown și cost dublu. Nu se înlocuiește candidatul după consultarea testului.
- Fișiere CSV cu valori, tranzacții și indicatori; raportul conține rezultatele complete.

## Fișiere editabile
- market_data.py: import, verificare și manifest.
- strategies.py: implementări pe interfața FinRL-X BaseStrategy/StrategyResult; generate_weights primește un dicționar cu Open/Close (ajustate), returnează ponderi pentru decizie la închidere.
- engine.py: simulator și protocol de evaluare. Semnalele sunt transformate în poziții la următorul open.
- app.py: interfața locală Streamlit.
- generate_report.py: reconstruiește raportul și exporturile. Rulează după instalare cu .venv\Scripts\python.exe generate_report.py.
- vendor/finrl_x: interfața originală FinRL-X (Apache 2.0, licență și commit incluse). Nu este întregul FinRL-X; implementarea de execuție este proprie pentru audit și păstrarea ponderii cash.
- tests/: teste unitare. Rulează TEST_WINDOWS.bat după instalare.
- results/: rezultatele baseline, inclusiv rapoarte de testare.

Datele inițiale sunt păstrate neschimbate. Pentru o descărcare nouă, după instalare poți rula:
```bat
.venv\Scripts\python.exe market_data.py --output data\updated
```
Aceasta descarcă un snapshot separat, dar UI v0.1 continuă să folosească snapshotul de referință din data/. A nu suprascrie istoricul inițial. Un test prospectiv va folosi append-only și versiunea înghețată a strategiilor.

## Ce am verificat
- 9 teste automate ale motorului: numerar, costuri, limite, moment de execuție, invarianta la trunchierea viitorului, selecția independentă de intervalul de test, integritatea datelor.
- Test al UI: pornire, schimbare ETF/Crypto, schimbare cost, fără excepții.
- Executarea s-a făcut într-un mediu Linux cu Python 3.12 și nu direct pe Windows. Scripturile Windows sunt pregătite, nu validate pe mașina ta.
- Niciun agent LLM nu este integrat în această versiune. ML Ridge este un model statistic. Nu există încă paper trading prospectiv sau monitorizare 24/7.

## Interpretare și limitări
Date zilnice ajustate USD, nu cotații efectiv executabile. Simularea presupune fracțiuni, lichiditate disponibilă și cost fix; nu include taxe, impact de piață dependent de volum, dobândă cash, conversie în NOK, reguli specifice brokerului. Univers ales retrospectiv; datele pot avea erori/revizuiri și nu sunt o bază point-in-time. Testul final este retrospectiv, nu un experiment live independent. Antrenarea folosește doar etichete al căror interval s-a încheiat înainte de decizie. Testul de trunchiere detectează anumite tipuri de leakage, nu toate. Nu folosi cotațiile pentru tranzacționare reală; verifică termenii furnizorului înainte de a redistribui datele.

## Următoarea etapă
Înregistrăm strategii ipotetice (de exemplu cele de momentum observate în raport), cu parametrii fixați și timestamp. Construim un jurnal prospectiv append-only, simulare pe date noi (fără broker), comparație cu benchmark și cost/drawdown, apoi abia după aceea studiem o buclă RD-Agent/LLM care propune strategii în sandbox. Orice nouă strategie trebuie validată pe date viitoare nefolosite; performanța nu este garantată.
