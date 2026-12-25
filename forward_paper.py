"""
Forward Paper-Trading — pelaksanaan PROTOKOL_FORWARD.md (dibekukan 2026-12-25).

Kandidat: FWD_MOM_LIQUID (= V2_MOM_LIQUID v2). Paper saja, modal virtual Rp100 jt,
risiko 1% per trade (lot 100 lembar), TP 2,5xATR / SL 1,5xATR, maks 10 hari,
trend-exit Close<EMA20 -> exit next open, biaya 0,15%/0,25%.

Rezim (Amendemen 1 di protokol): JII resmi bila pengguna memasok update MARKET_INDEX.csv
ke folder forward_paper/inbox/, selain itu IHSG (^JKSE) dengan label IHSG_AMENDED.

Jalankan ulang setiap ada data baru:  python3 forward_paper.py
Sinyal hanya dievaluasi untuk tanggal > 2026-12-18 (di luar periode tuning v1/v2).
"""
import os, json, time, urllib.request
os.environ.setdefault("MPLCONFIGDIR", "/tmp/mplconfig")
import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))  # portabel: ikut lokasi folder aplikasi
FWD = os.path.join(BASE, "forward_paper")
HISTORY_END = pd.Timestamp("2026-12-18")
START_CAPITAL = 100_000_000
RISK_PER_TRADE = 0.01
BUY_FEE, SELL_FEE = 0.0015, 0.0025
TP_MULT, SL_MULT, MAX_HOLD = 2.5, 1.5, 10
TARGET_TRADES = 30
REVIEW_DATE = pd.Timestamp("2027-06-18")
FUTILITY_N, FUTILITY_AVGR = 15, -0.30
NOTE = "Estimasi Close x Volume, bukan nilai transaksi resmi BEI"

# ------------------------------------------------------------------ ambil data
def yahoo_chart(symbol, rng="1mo"):
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range={rng}&interval=1d"
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read())
    res = (data.get("chart") or {}).get("result") or []
    if not res or not res[0].get("timestamp"):
        return pd.DataFrame()
    q = res[0]["indicators"]["quote"][0]
    dates = pd.to_datetime(res[0]["timestamp"], unit="s", utc=True).tz_convert("Asia/Jakarta").normalize().tz_localize(None)
    df = pd.DataFrame({"Date": dates, "Open": q["open"], "High": q["high"], "Low": q["low"],
                       "Close": q["close"], "Volume": q["volume"]})
    return df.dropna(subset=["Close"])

clean_hist = pd.read_csv(f"{BASE}/data_clean/PRICE_HISTORY_CLEAN.csv", parse_dates=["Date"])
symbols = sorted(clean_hist.Symbol.unique())
rep_hist = pd.read_csv(f"{BASE}/data_clean/MARKET_INDEX_REPAIRED.csv", parse_dates=["Date"])

fetched, fetch_errors = [], {}
for sym in symbols:
    try:
        d = yahoo_chart(f"{sym}.JK")
        if len(d):
            d = d.assign(Symbol=sym); fetched.append(d)
        else:
            fetch_errors[sym] = "kosong"
    except Exception as e:
        fetch_errors[sym] = str(e)
    time.sleep(0.05)
raw_fetch = pd.concat(fetched, ignore_index=True) if fetched else pd.DataFrame()
# validasi overlap dengan riwayat bersih (deteksi revisi sumber)
overlap_mismatch = 0
if len(raw_fetch):
    m = raw_fetch.merge(clean_hist, on=["Date", "Symbol"], suffixes=("_new", "_old"))
    overlap_mismatch = int(((m.Close_new - m.Close_old).abs() > 0.01).sum())

# indeks dari Yahoo: IHSG hidup; JII biasanya kosong -> dicatat apa adanya
idx_fetch = {}
for label, ticker in [("IHSG", "%5EJKSE"), ("JII", "JII.JK")]:
    try:
        d = yahoo_chart(ticker)
        idx_fetch[label] = d if len(d) else pd.DataFrame()
    except Exception:
        idx_fetch[label] = pd.DataFrame()

# update manual dari pengguna di inbox/ (prioritas untuk JII & harga)
def read_inbox(name):
    p = os.path.join(FWD, "inbox", name)
    return pd.read_csv(p, parse_dates=["Date"]) if os.path.exists(p) else None

price_inbox = read_inbox("PRICE_HISTORY.csv")
index_inbox = read_inbox("MARKET_INDEX.csv")

new_frames = []
if len(raw_fetch):
    new_frames.append(raw_fetch.assign(Symbol=raw_fetch.Symbol, ValueEstimate=lambda d: d.Close * d.Volume, DataNote=NOTE))
if price_inbox is not None and len(price_inbox):
    pi = price_inbox.copy()
    pi["ValueEstimate"] = pi["Close"] * pi["Volume"]; pi["DataNote"] = NOTE
    new_frames.append(pi[["Date", "Symbol", "Open", "High", "Low", "Close", "Volume", "ValueEstimate", "DataNote"]])
new_bars = pd.concat(new_frames, ignore_index=True) if new_frames else pd.DataFrame(columns=clean_hist.columns)
new_bars = new_bars[new_bars.Date > HISTORY_END].drop_duplicates(subset=["Date", "Symbol"], keep="last")

# karantina anomali non-integer (aturan yang sama dengan kasus ENRG v1)
frac = ((new_bars[["Open", "High", "Low", "Close"]] % 1) != 0).any(axis=1) if len(new_bars) else pd.Series(dtype=bool)
anomaly = new_bars[frac].copy() if len(new_bars) else new_bars.copy()
clean_new = new_bars[~frac].copy() if len(new_bars) else new_bars.copy()
combined = pd.concat([clean_hist, clean_new], ignore_index=True).drop_duplicates(subset=["Date", "Symbol"], keep="last").sort_values(["Symbol", "Date"])
combined.to_csv(f"{FWD}/data/PRICE_HISTORY_FORWARD_CLEAN.csv", index=False)
anomaly.to_csv(f"{FWD}/data/FORWARD_ANOMALY.csv", index=False)
if len(raw_fetch):
    raw_fetch[raw_fetch.Date > HISTORY_END].sort_values(["Symbol", "Date"]).to_csv(
        f"{FWD}/data/FORWARD_RAW_HINGGA_{raw_fetch.Date.max().date()}.csv", index=False)

# ------------------------------------------------------------------ indikator
def add_indicators(g):
    g = g.copy(); c = g["Close"]
    g["EMA9"] = c.ewm(span=9, adjust=False).mean()
    g["EMA20"] = c.ewm(span=20, adjust=False).mean()
    g["EMA50"] = c.ewm(span=50, adjust=False).mean()
    d = c.diff()
    gain = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    g["RSI14"] = 100 - 100 / (1 + gain / loss.replace(0, np.nan))
    g["MACD"] = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    g["MACD_Signal"] = g["MACD"].ewm(span=9, adjust=False).mean()
    g["MACD_Hist"] = g["MACD"] - g["MACD_Signal"]
    pc = c.shift(1)
    tr = pd.concat([g["High"] - g["Low"], (g["High"] - pc).abs(), (g["Low"] - pc).abs()], axis=1).max(axis=1)
    g["ATR14"] = tr.ewm(alpha=1/14, adjust=False).mean()
    g["VolRatio"] = g["Volume"] / g["Volume"].rolling(20).mean()
    g["ValueSMA20"] = g["ValueEstimate"].rolling(20).mean()
    g["ATRpct"] = g["ATR14"] / c * 100
    g["MACD_Hist_Rising"] = g["MACD_Hist"].diff() > 0
    return g

ind = combined.groupby("Symbol", group_keys=False).apply(add_indicators).sort_values(["Symbol", "Date"]).reset_index(drop=True)
ind["ValueMed20_XS"] = ind.groupby("Date")["ValueSMA20"].transform("median")

# seri indeks gabungan
def build_series(hist_col, fetch_label, inbox_symbol=None):
    s = rep_hist.set_index("Date")[hist_col].rename("Close").to_frame()
    extra = []
    d = idx_fetch.get(fetch_label, pd.DataFrame())
    if len(d): extra.append(d.set_index("Date")["Close"].rename("Close"))
    if inbox_symbol and index_inbox is not None and len(index_inbox):
        sel = index_inbox[index_inbox.Symbol == inbox_symbol]
        if len(sel): extra.append(sel.set_index("Date")["Close"].rename("Close"))
    for e in extra:
        s = pd.concat([s, e[e.index > HISTORY_END]]).sort_index()
    return s[~s.index.duplicated(keep="last")].sort_index()["Close"]

ihsg_s = build_series("IHSG", "IHSG", "IHSG")
jii_s = build_series("JII", "JII", "JII")
pivot = combined.pivot(index="Date", columns="Symbol", values="Close").sort_index()
issi_proxy = (1 + pivot.pct_change().mean(axis=1).fillna(0)).cumprod() * 100

def regime_frame(s):
    ema50 = s.ewm(span=50, adjust=False).mean()
    return pd.DataFrame({"Close": s, "EMA50": ema50, "Above": s > ema50, "Rising5": ema50 > ema50.shift(5)})
reg_ihsg, reg_jii, reg_issi = regime_frame(ihsg_s), regime_frame(jii_s), regime_frame(issi_proxy)

fwd_dates = sorted([d for d in ind.Date.unique() if pd.Timestamp(d) > HISTORY_END])
regime_rows = []
for d in fwd_dates:
    d = pd.Timestamp(d)
    jii_ok = d in reg_jii.index and pd.Timestamp(d) in reg_jii.index
    src = "JII_OFFICIAL" if jii_ok else "IHSG_AMENDED"
    r = reg_jii if jii_ok else reg_ihsg
    regime_rows.append(dict(Date=str(d.date()), RegimeSource=src,
        RegimeOK=bool(r.loc[d, "Above"]) and bool(r.loc[d, "Rising5"]) if d in r.index else False,
        IHSG_Close=round(float(reg_ihsg.loc[d, "Close"]), 2) if d in reg_ihsg.index else np.nan,
        IHSG_AboveEMA50=bool(reg_ihsg.loc[d, "Above"]) if d in reg_ihsg.index else False,
        IHSG_EMA50Rising5=bool(reg_ihsg.loc[d, "Rising5"]) if d in reg_ihsg.index else False,
        ISSI_PROXY=round(float(reg_issi.loc[d, "Close"]), 2) if d in reg_issi.index else np.nan,
        ISSI_PROXY_AboveEMA50=bool(reg_issi.loc[d, "Above"]) if d in reg_issi.index else False,
        JII_Close=round(float(reg_jii.loc[d, "Close"]), 2) if d in reg_jii.index else np.nan,
        JII_AboveEMA50=bool(reg_jii.loc[d, "Above"]) if d in reg_jii.index else False))
regime_log = pd.DataFrame(regime_rows)
regime_log.to_csv(f"{FWD}/paper/REGIME_LOG.csv", index=False)
regime_ok_map = {pd.Timestamp(r.Date): bool(r.RegimeOK) for r in regime_log.itertuples()}
regime_src_map = {pd.Timestamp(r.Date): r.RegimeSource for r in regime_log.itertuples()}

# ------------------------------------------------------------------ sinyal & paper trade
def is_signal(g, i):
    r = g.loc[i]
    return bool(r.Close > r.EMA20 > r.EMA50 and 55 <= r.RSI14 <= 70
                and r.MACD > r.MACD_Signal and r.MACD_Hist > 0 and bool(r.MACD_Hist_Rising)
                and r.ATRpct <= 6 and pd.notna(r.ValueSMA20) and r.ValueSMA20 >= r.ValueMed20_XS
                and regime_ok_map.get(pd.Timestamp(r.Date), False))

trades, signals = [], []
for sym, g in ind.groupby("Symbol"):
    g = g.reset_index(drop=True)
    open_block_until = -1
    i = 0
    while i < len(g) - 1:
        if pd.Timestamp(g.loc[i, "Date"]) <= HISTORY_END or i < 50:
            i += 1; continue
        if not is_signal(g, i):
            i += 1; continue
        sig_date = str(g.loc[i, "Date"].date())
        base_sig = dict(Symbol=sym, SignalDate=sig_date, RegimeSource=regime_src_map.get(pd.Timestamp(g.loc[i, "Date"]), ""),
                        Close=round(float(g.loc[i, "Close"]), 2), RSI14=round(float(g.loc[i, "RSI14"]), 1),
                        ATR14=round(float(g.loc[i, "ATR14"]), 2), ATRpct=round(float(g.loc[i, "ATRpct"]), 2),
                        VolRatio=round(float(g.loc[i, "VolRatio"]), 2) if pd.notna(g.loc[i, "VolRatio"]) else np.nan)
        if i <= open_block_until:
            signals.append({**base_sig, "Action": "SKIPPED_POSITION_OPEN"}); i += 1; continue
        ei = i + 1
        entry = float(g.loc[ei, "Open"]); atr = float(g.loc[i, "ATR14"])
        tp = entry + TP_MULT * atr; sl = entry - SL_MULT * atr
        last_allowed = min(ei + MAX_HOLD - 1, len(g) - 1)
        ex = px = rs = None; pending = False
        for j in range(ei, last_allowed + 1):
            op, hi, lo, cl = (float(g.loc[j, k]) for k in ["Open", "High", "Low", "Close"])
            if pending:
                ex, px, rs = j, op, "TREND_EXIT (Close<EMA20)"; break
            if op <= sl:
                ex, px, rs = j, op, "SL (gap)"; break
            if lo <= sl:
                ex, px, rs = j, sl, "SL"; break
            if hi >= tp:
                ex, px, rs = j, tp, "TP"; break
            if j == ei + MAX_HOLD - 1:
                ex, px, rs = j, cl, "TIMEOUT"; break
            if cl < float(g.loc[j, "EMA20"]):
                pending = True
        signals.append({**base_sig, "Action": "ENTERED", "EntryDate": str(g.loc[ei, "Date"].date()),
                        "EntryPrice": round(entry, 2), "SL_Price": round(sl, 2), "TP_Price": round(tp, 2)})
        if ex is None:
            ex = len(g) - 1
            last_close = float(g.loc[ex, "Close"])
            trades.append(dict(Symbol=sym, SignalDate=sig_date, EntryDate=str(g.loc[ei, "Date"].date()),
                EntryPrice=round(entry, 2), ATR14=round(atr, 2), SL_Price=round(sl, 2), TP_Price=round(tp, 2),
                ExitDate="", ExitPrice="", ExitReason="OPEN" + (" (pending trend-exit)" if pending else ""),
                HoldDays=int(ex - ei + 1), GrossPct=np.nan, NetPct=np.nan,
                SLpct=round((entry - sl) / entry * 100, 2), R_Multiple=np.nan,
                MTM_Close=round(last_close, 2), RegimeSource=regime_src_map.get(pd.Timestamp(g.loc[i, "Date"]), "")))
            open_block_until = len(g)
            i += 1
        else:
            gross = px / entry - 1
            net = (px * (1 - SELL_FEE)) / (entry * (1 + BUY_FEE)) - 1
            sl_pct = (entry - sl) / entry * 100
            trades.append(dict(Symbol=sym, SignalDate=sig_date, EntryDate=str(g.loc[ei, "Date"].date()),
                EntryPrice=round(entry, 2), ATR14=round(atr, 2), SL_Price=round(sl, 2), TP_Price=round(tp, 2),
                ExitDate=str(g.loc[ex, "Date"].date()), ExitPrice=round(px, 2), ExitReason=rs,
                HoldDays=int(ex - ei + 1), GrossPct=round(gross * 100, 2), NetPct=round(net * 100, 2),
                SLpct=round(sl_pct, 2), R_Multiple=round(net * 100 / sl_pct, 3) if sl_pct > 0 else np.nan,
                MTM_Close=np.nan, RegimeSource=regime_src_map.get(pd.Timestamp(g.loc[i, "Date"]), "")))
            open_block_until = ex
            i = ex + 1
    # sinyal di bar terakhir: entry menunggu open berikutnya
    if len(g) and pd.Timestamp(g.loc[len(g) - 1, "Date"]) > HISTORY_END and len(g) - 1 > open_block_until and is_signal(g, len(g) - 1):
        signals.append(dict(Symbol=sym, SignalDate=str(g.loc[len(g) - 1, "Date"].date()),
            RegimeSource=regime_src_map.get(pd.Timestamp(g.loc[len(g) - 1, "Date"]), ""),
            Close=round(float(g.loc[len(g) - 1, "Close"]), 2), RSI14=round(float(g.loc[len(g) - 1, "RSI14"]), 1),
            ATR14=round(float(g.loc[len(g) - 1, "ATR14"]), 2), ATRpct=round(float(g.loc[len(g) - 1, "ATRpct"]), 2),
            VolRatio=np.nan, Action="PENDING_NEXT_OPEN", EntryDate="", EntryPrice=np.nan, SL_Price=np.nan, TP_Price=np.nan))

trades_df = pd.DataFrame(trades)
signals_df = pd.DataFrame(signals)

# akuntansi virtual: sizing 1% risiko dari ekuitas terealisasi saat entry
if len(trades_df):
    closed = trades_df[trades_df.ExitReason != "OPEN"].copy()
    closed["ExitDate_dt"] = pd.to_datetime(closed.ExitDate)
    equity = START_CAPITAL; curve = []
    lots = {}
    ordered = trades_df.assign(Entry_dt=pd.to_datetime(trades_df.EntryDate)).sort_values("Entry_dt")
    exit_pnls = []  # (exit_date, pnl) untuk ekuitas terealisasi saat entry
    for row_idx, t in ordered.iterrows():
        eq_at_entry = START_CAPITAL + sum(p for d, p in exit_pnls if d < pd.Timestamp(t.EntryDate))
        risk_cash = RISK_PER_TRADE * eq_at_entry
        per_share_risk = float(t.EntryPrice) - float(t.SL_Price)
        shares = int((risk_cash / per_share_risk) // 100 * 100) if per_share_risk > 0 else 0
        lots[row_idx] = shares
        if t.ExitReason != "OPEN" and shares >= 100:
            pnl = shares * (float(t.ExitPrice) * (1 - SELL_FEE) - float(t.EntryPrice) * (1 + BUY_FEE))
            exit_pnls.append((pd.Timestamp(t.ExitDate), pnl))
    trades_df["Shares_Paper"] = trades_df.index.map(lambda k: lots.get(k, 0))
    def pnl_of(row):
        if row.ExitReason == "OPEN" or row.Shares_Paper < 100: return 0.0
        return round(row.Shares_Paper * (float(row.ExitPrice) * (1 - SELL_FEE) - float(row.EntryPrice) * (1 + BUY_FEE)), 2)
    trades_df["PnL_Paper_IDR"] = trades_df.apply(pnl_of, axis=1)
    def mtm_of(row):
        if row.ExitReason != "OPEN" or row.Shares_Paper < 100 or pd.isna(row.MTM_Close): return np.nan
        return round(row.Shares_Paper * (float(row.MTM_Close) * (1 - SELL_FEE) - float(row.EntryPrice) * (1 + BUY_FEE)), 2)
    trades_df["Unrealized_PnL_IDR"] = trades_df.apply(mtm_of, axis=1)
    cl = trades_df[trades_df.ExitReason != "OPEN"].sort_values("ExitDate")
    eq = START_CAPITAL
    for _, r in cl.iterrows():
        eq += float(r.PnL_Paper_IDR)
        curve.append(dict(Date=r.ExitDate, Equity_IDR=round(eq, 2), CumPnL_IDR=round(eq - START_CAPITAL, 2)))
    equity_realized = eq
else:
    trades_df = pd.DataFrame(columns=["Symbol", "SignalDate", "EntryDate", "EntryPrice", "ATR14", "SL_Price", "TP_Price",
                                      "ExitDate", "ExitPrice", "ExitReason", "HoldDays", "GrossPct", "NetPct", "SLpct",
                                      "R_Multiple", "MTM_Close", "RegimeSource", "Shares_Paper", "PnL_Paper_IDR", "Unrealized_PnL_IDR"])
    curve, equity_realized = [], START_CAPITAL
pd.DataFrame(curve).to_csv(f"{FWD}/paper/EQUITY_CURVE.csv", index=False)
trades_df.to_csv(f"{FWD}/paper/TRADE_LOG_FORWARD.csv", index=False)
signals_df.to_csv(f"{FWD}/paper/SIGNAL_LOG.csv", index=False)

# ------------------------------------------------------------------ status vs protokol
closed_df = trades_df[trades_df.ExitReason != "OPEN"] if len(trades_df) else trades_df
n_closed = int(len(closed_df))
avg_r = float(closed_df.R_Multiple.mean()) if n_closed else np.nan
wins = closed_df[closed_df.NetPct > 0] if n_closed else closed_df
losses = closed_df[closed_df.NetPct <= 0] if n_closed else closed_df
pf = (wins.NetPct.sum() / abs(losses.NetPct.sum())) if n_closed and len(losses) and losses.NetPct.sum() != 0 else np.nan
last_data = str(ind.Date.max().date()) if len(ind) else "-"
formal = (n_closed >= TARGET_TRADES) or (pd.Timestamp(last_data) >= REVIEW_DATE if last_data != "-" else False)
futility = (n_closed >= FUTILITY_N and pd.notna(avg_r) and avg_r <= FUTILITY_AVGR)
passed = bool(n_closed >= TARGET_TRADES and pd.notna(avg_r) and avg_r > 0 and pd.notna(pf) and pf > 1 and equity_realized > START_CAPITAL)
status = dict(protocol="PROTOKOL_FORWARD.md (dibekukan 2026-12-25)", candidate="FWD_MOM_LIQUID",
    history_end=str(HISTORY_END.date()), last_data_date=last_data, forward_trading_days=len(fwd_dates),
    n_signals=int(len(signals_df)), n_trades_entered=int(len(trades_df)), n_closed=n_closed,
    n_open=int((trades_df.ExitReason == "OPEN").sum()) if len(trades_df) else 0,
    regime_source=(regime_log.RegimeSource.iloc[-1] if len(regime_log) else "-"),
    regime_ok_last=(bool(regime_log.RegimeOK.iloc[-1]) if len(regime_log) else False),
    avg_R=(round(avg_r, 3) if pd.notna(avg_r) else None), profit_factor=(round(float(pf), 2) if pd.notna(pf) else None),
    virtual_capital_IDR=START_CAPITAL, realized_equity_IDR=round(float(equity_realized), 2),
    realized_pnl_IDR=round(float(equity_realized - START_CAPITAL), 2),
    target_trades=TARGET_TRADES, review_date=str(REVIEW_DATE.date()),
    formal_evaluation_reached=bool(formal), futility_stop_triggered=bool(futility), passed_all_criteria=passed,
    fetch_errors=fetch_errors, overlap_mismatches_vs_history=overlap_mismatch,
    new_bars_added=int(len(clean_new)), anomaly_bars=int(len(anomaly)))
with open(f"{FWD}/paper/STATUS.json", "w") as f: json.dump(status, f, indent=2)

md = f"""# Status Forward Paper-Trading — hingga {last_data}

- Kandidat: **FWD_MOM_LIQUID** (protokol dibekukan 25 Des 2026; paper saja, bukan uang nyata)
- Hari forward terdata: **{len(fwd_dates)}** (setelah 2026-12-18) | Sinyal tercatat: **{len(signals_df)}** | Trade masuk: **{len(trades_df)}** | **Tertutup: {n_closed}** | Terbuka: **{status['n_open']}**
- Rezim terakhir: `{status['regime_source']}` — RegimeOK = **{status['regime_ok_last']}**
- AvgR (trade tertutup): **{('%.3f' % avg_r) if pd.notna(avg_r) else 'belum ada trade tertutup'}** | Profit Factor: **{('%.2f' % pf) if pd.notna(pf) else '-'}**
- Ekuitas virtual terealisasi: **Rp{equity_realized:,.0f}** (PnL Rp{equity_realized - START_CAPITAL:,.0f})
- Target evaluasi formal: {TARGET_TRADES} trade tertutup atau {REVIEW_DATE.date()} | **Tercapai formal: {bool(formal)}** | **Futility stop: {bool(futility)}** | **Lolos semua kriteria: {passed}**
- Data baru ditambahkan pada run ini: {len(clean_new)} baris bersih, {len(anomaly)} baris anomali dikarantina; ketidakcocokan overlap vs riwayat: {overlap_mismatch}

_Kriteria dibekukan di PROTOKOL_FORWARD.md. Selama n < {TARGET_TRADES} dan futility belum kena, statusnya tetap "mengumpulkan bukti" — tidak ada klaim sukses lebih awal._
"""
with open(f"{FWD}/paper/STATUS.md", "w") as f: f.write(md)
print(md)
