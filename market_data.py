"""Download/validate daily OHLC adjusted for splits/dividends. No broker API."""
from pathlib import Path
from datetime import datetime, timezone
import json, urllib.request, hashlib, argparse, time
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
MARKETS = {"ETF": ("SPY", "QQQ", "IWM", "TLT", "GLD"), "Crypto": ("BTC-USD", "ETH-USD")}
ASSETS = tuple(s for symbols in MARKETS.values() for s in symbols)

def convert(payload, symbol, cutoff):
    timestamps = payload["timestamp"]
    # Yahoo daily ETF session timestamps map to the exchange's local date.
    tz = payload["meta"].get("exchangeTimezoneName", "UTC")
    dates = pd.to_datetime(timestamps, unit="s", utc=True).tz_convert(tz).tz_localize(None).normalize()
    quote = payload["indicators"]["quote"][0]
    adjusted = np.asarray(payload["indicators"]["adjclose"][0]["adjclose"], dtype=float)
    close = np.asarray(quote["close"], dtype=float)
    factor = np.divide(adjusted, close, out=np.full_like(adjusted, np.nan), where=close>0)
    df = pd.DataFrame({"date": dates, "symbol": symbol, "open": np.asarray(quote["open"], dtype=float)*factor,
                       "close": adjusted, "volume": quote["volume"]})
    # Exclude current/incomplete UTC day, and explicitly bound snapshot cutoff.
    df = df[df.date <= pd.Timestamp(cutoff)].dropna(subset=["open", "close"])
    if df.empty or (df[["open","close"]] <= 0).any().any() or not np.isfinite(df[["open","close"]]).all().all():
        raise ValueError(f"{symbol}: date invalide")
    if df.date.duplicated().any():
        raise ValueError(f"{symbol}: zile duplicate")
    if payload["meta"].get("currency") != "USD":
        raise ValueError(f"{symbol}: moneda nu este USD")
    return df.sort_values("date")

def download_snapshot(outdir, raw_dir=None, cutoff=None):
    outdir = Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    yesterday = (pd.Timestamp.now(tz="UTC").normalize() - pd.Timedelta(days=1)).date()
    cutoff = min(pd.Timestamp(cutoff).date(), yesterday) if cutoff else yesterday
    frames = []; entries = []
    for symbol in ASSETS:
        url = f"https://query2.finance.yahoo.com/v8/finance/chart/{symbol}?range=10y&interval=1d&events=history"
        if raw_dir:
            raw = Path(raw_dir, symbol+".json").read_bytes()
            result = json.loads(raw)
        else:
            req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as response:
                raw = response.read()
            result = json.loads(raw)["chart"]["result"][0]
            time.sleep(0.5)
        frame = convert(result, symbol, cutoff); frames.append(frame)
        entries.append({"symbol":symbol,"source_url":url,"rows":len(frame),
                        "from":str(frame.date.iloc[0].date()),"through":str(frame.date.iloc[-1].date()),
                        "raw_sha256":hashlib.sha256(raw).hexdigest(),"currency":"USD"})
    data = pd.concat(frames,ignore_index=True).sort_values(["date","symbol"])
    path = outdir/"prices.csv"
    data.to_csv(path,index=False,date_format="%Y-%m-%d",float_format="%.10g")
    manifest = {"provider":"Yahoo Finance chart data (public endpoint; availability not guaranteed)",
                "retrieved_utc":datetime.now(timezone.utc).isoformat(),
                "cutoff":str(cutoff),"price_convention":"adjusted close; adjusted open = raw open * adjusted close/raw close",
                "csv_sha256":hashlib.sha256(path.read_bytes()).hexdigest(), "assets":entries}
    (outdir/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    return manifest

def load_market(market, directory=ROOT/"data"):
    directory = Path(directory)
    manifest = json.loads((directory/"manifest.json").read_text(encoding="utf-8"))
    path = directory/"prices.csv"
    if hashlib.sha256(path.read_bytes()).hexdigest()!=manifest["csv_sha256"]:
        raise ValueError("Fișierul cu date nu corespunde manifestului.")
    data = pd.read_csv(path,parse_dates=["date"])
    data = data[data.symbol.isin(MARKETS[market])]
    if data.duplicated(["date","symbol"]).any(): raise ValueError("Date duplicate.")
    cutoff = pd.Timestamp(manifest["cutoff"])
    for symbol in MARKETS[market]:
        entries = [entry for entry in manifest["assets"] if entry["symbol"] == symbol]
        dates = data.loc[data.symbol == symbol, "date"]
        if (len(entries) != 1 or dates.empty or dates.isna().any()
                or not pd.api.types.is_datetime64_any_dtype(dates)):
            raise ValueError(f"{symbol}: date sau metadate incomplete.")
        entry = entries[0]
        first = dates.min()
        last = dates.max()
        if (len(dates) != entry["rows"] or first != pd.Timestamp(entry["from"])
                or last != pd.Timestamp(entry["through"]) or last > cutoff):
            raise ValueError(f"{symbol}: acoperirea din CSV nu corespunde manifestului.")
    close = data.pivot(index="date",columns="symbol",values="close").reindex(columns=MARKETS[market])
    op = data.pivot(index="date",columns="symbol",values="open").reindex(columns=MARKETS[market])
    valid=close.notna().all(axis=1)&op.notna().all(axis=1)
    # No forward fills: start when all assets exist; reject interior gaps.
    if not valid.any(): raise ValueError("Nu există zile comune.")
    first=valid[valid].index[0]; last=valid[valid].index[-1]
    if not valid.loc[first:last].all(): raise ValueError("Zile lipsă în intervalul comun.")
    close=close.loc[first:last]; op=op.loc[first:last]
    for x in (close,op):
        if (x<=0).any().any() or not np.isfinite(x).all().all(): raise ValueError("Prețuri invalide.")
    return {"open":op,"close":close},manifest

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output",default=str(ROOT/"data"/"updated"))
    p.add_argument("--raw-dir")
    p.add_argument("--cutoff")
    args=p.parse_args()
    print(json.dumps(download_snapshot(args.output,args.raw_dir,args.cutoff),indent=2))
