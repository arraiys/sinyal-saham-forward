"""
Dashboard Forward Paper-Trading Sinyal Saham Syariah — dengan pengingat dalam aplikasi.

Jalankan:  streamlit run forward_app.py
Pengingat: banner otomatis muncul bila data forward sudah >= 5 hari bursa / >= 7 hari
kalender tidak diperbarui, plus tombol "Update data sekarang" yang menjalankan
forward_paper.py. Pengingat terjadwal di perangkat Anda: lihat jadwal_update.py
dan file Pengingat_Update_Forward.ics (impor ke Google Calendar/Apple Calendar).
"""
import io, json, subprocess, sys, zipfile
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

BASE = Path(__file__).resolve().parent
FWD = BASE / "forward_paper"
PAPER = FWD / "paper"
REVIEW_DATE = date(2027, 6, 18)
TARGET_TRADES = 30
STALE_TRADING_DAYS = 5
STALE_CALENDAR_DAYS = 7

st.set_page_config(page_title="Forward Paper-Trading — Sinyal Saham Syariah", layout="wide")
st.title("📈 Forward Paper-Trading — Sinyal Saham Syariah")
st.caption("Kandidat dibekukan: FWD_MOM_LIQUID (paper saja, modal virtual Rp100 jt, risiko 1%/trade). "
           "Protokol: `forward_paper/PROTOKOL_FORWARD.md`. Bukan rekomendasi investasi.")


def trading_days_between(a: date, b: date) -> int:
    """Hari Senin–Jumat di antara dua tanggal (pendekatan hari bursa, libur diabaikan)."""
    if b <= a:
        return 0
    n, d = 0, a + timedelta(days=1)
    while d <= b:
        if d.weekday() < 5:
            n += 1
        d += timedelta(days=1)
    return n


def load_status():
    p = PAPER / "STATUS.json"
    return json.loads(p.read_text()) if p.exists() else None


def load_csv(name):
    p = PAPER / name
    return pd.read_csv(p) if p.exists() and p.stat().st_size > 3 else pd.DataFrame()


status = load_status()
today = date.today()

# ---------------------------------------------------------------- pengingat
def run_forward_update(label_btn):
    """Tombol update selalu tersedia — juga saat STATUS.json belum ada (inisialisasi pertama)."""
    if st.button(label_btn, type="primary"):
        with st.spinner("Menarik data Yahoo & memperbarui paper-trading..."):
            r = subprocess.run([sys.executable, str(BASE / "forward_paper.py")],
                               capture_output=True, text=True, timeout=600, cwd=str(BASE))
        if r.returncode == 0:
            st.success("Update selesai.")
            st.code("\n".join(r.stdout.strip().splitlines()[-14:]))
        else:
            st.error("Update gagal — pesan errornya di bawah. Umumnya sebabnya file "
                     "`forward_paper.py` atau folder `data_clean/` belum terunggah di repo.")
            st.code(r.stderr[-3000:])
        st.rerun()


st.header("⏰ Pengingat update")
if status is None:
    st.error("**Status forward belum ditemukan di deployment ini** — file "
             "`forward_paper/paper/STATUS.json` tidak ada di repo. Periksa di GitHub bahwa "
             "struktur berikut terunggah utuh: `forward_app.py` dan `forward_paper.py` di root repo, "
             "folder `data_clean/` (2 CSV) dan `forward_paper/paper/` + `forward_paper/data/`.")
    st.write("**Diagnosis cepat — keberadaan file wajib di deployment ini:**")
    required = [
        ("`forward_paper.py` (di samping `forward_app.py`)", BASE / "forward_paper.py"),
        ("`data_clean/PRICE_HISTORY_CLEAN.csv`", BASE / "data_clean" / "PRICE_HISTORY_CLEAN.csv"),
        ("`data_clean/MARKET_INDEX_REPAIRED.csv`", BASE / "data_clean" / "MARKET_INDEX_REPAIRED.csv"),
        ("folder `forward_paper/paper/`", FWD / "paper"),
        ("folder `forward_paper/data/`", FWD / "data"),
    ]
    for label, path in required:
        st.write(f"{'✅' if path.exists() else '❌'} {label}")
    st.caption(f"Lokasi aplikasi terdeteksi: `{BASE}` — semua path di atas relatif terhadap lokasi ini. "
               "Bila main file path di Streamlit adalah `streamlit_deploy/forward_app.py`, "
               "maka seluruh folder harus berada di dalam `streamlit_deploy/`.")
    st.write("Bila semua file itu sudah ada di repo, klik tombol ini untuk membuat status "
             "pertama dari data awal dan langsung menarik data terbaru:")
    run_forward_update("🚀 Inisialisasi & update sekarang")
else:
    last_data = date.fromisoformat(status["last_data_date"])
    stale_cal = (today - last_data).days
    stale_td = trading_days_between(last_data, today)
    due = stale_td >= STALE_TRADING_DAYS or stale_cal >= STALE_CALENDAR_DAYS
    nxt = last_data + timedelta(days=STALE_CALENDAR_DAYS)
    if due:
        st.error(f"**Waktunya update data forward!** Data terakhir {last_data} "
                 f"({stale_td} hari bursa / {stale_cal} hari kalender lalu, batas {STALE_TRADING_DAYS} hari bursa). "
                 "Klik tombol di bawah untuk menarik data terbaru.")
    else:
        st.success(f"Data masih segar: terakhir {last_data} ({stale_td} hari bursa lalu). "
                   f"Pengingat berikutnya sekitar {nxt} bila belum diperbarui.")
    col1, col2, col3 = st.columns(3)
    col1.metric("Data terakhir", str(last_data))
    col2.metric("Hari bursa sejak update", stale_td)
    col3.metric("Menuju evaluasi formal", f"{(REVIEW_DATE - today).days} hari lagi ({REVIEW_DATE})")

    run_forward_update("🔄 Update data sekarang")

    # Cadangan state: Streamlit Community Cloud me-reboot filesystem, jadi log forward
    # pasca-deploy harus diunduh berkala dan di-commit balik ke GitHub (lihat README_DEPLOY.md).
    state_files = [PAPER / n for n in ["STATUS.json", "STATUS.md", "TRADE_LOG_FORWARD.csv",
                                       "SIGNAL_LOG.csv", "REGIME_LOG.csv", "EQUITY_CURVE.csv"]]
    state_files += [FWD / "data" / "PRICE_HISTORY_FORWARD_CLEAN.csv"]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in state_files:
            if p.exists():
                z.write(p, arcname=str(p.relative_to(BASE)))
    st.download_button("⬇️ Unduh cadangan state (ZIP) — commit ke GitHub tiap bulan",
                       data=buf.getvalue(), file_name=f"forward_state_{today.isoformat()}.zip",
                       mime="application/zip")

# ---------------------------------------------------------------- status
st.header("📊 Status vs protokol")
if status:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Trade tertutup", f"{status['n_closed']} / {TARGET_TRADES}")
    c2.metric("Trade terbuka", status["n_open"])
    c3.metric("AvgR", status["avg_R"] if status["avg_R"] is not None else "—")
    c4.metric("Profit Factor", status["profit_factor"] if status["profit_factor"] is not None else "—")
    st.progress(min(status["n_closed"] / TARGET_TRADES, 1.0),
                text=f"Progres pengumpulan bukti: {status['n_closed']}/{TARGET_TRADES} trade tertutup")
    c5, c6, c7, c8 = st.columns(4)
    c5.metric("Ekuitas virtual", f"Rp{status['realized_equity_IDR']:,.0f}")
    c6.metric("PnL terealisasi", f"Rp{status['realized_pnl_IDR']:,.0f}")
    c7.metric("Rezim", status["regime_source"])
    c8.metric("RegimeOK terakhir", "✅" if status["regime_ok_last"] else "❌")
    if status["futility_stop_triggered"]:
        st.error("🛑 Futility stop terpicu (n≥15 dan AvgR≤−0,30) — kandidat ditolak sesuai protokol.")
    elif status["passed_all_criteria"]:
        st.success("✅ Lolos semua kriteria protokol — layak didiskusikan ke tahap berikutnya (bukan otomatis live).")
    elif status["formal_evaluation_reached"]:
        st.warning("Titik evaluasi formal tercapai — lihat kriteria di protokol untuk keputusan.")
    else:
        st.info("Status: **mengumpulkan bukti** — belum ada klaim sukses sebelum 30 trade tertutup.")

# ---------------------------------------------------------------- tabel & kurva
st.header("📋 Log paper-trading")
trades = load_csv("TRADE_LOG_FORWARD.csv")
signals = load_csv("SIGNAL_LOG.csv")
regime = load_csv("REGIME_LOG.csv")
equity = load_csv("EQUITY_CURVE.csv")
if len(trades):
    st.dataframe(trades, use_container_width=True)
else:
    st.write("Belum ada trade forward. Sinyal pertama muncul otomatis di log bila kondisi kandidat terpenuhi (termasuk rezim aktif).")
if len(signals):
    st.subheader("Log sinyal")
    st.dataframe(signals, use_container_width=True)
if len(regime):
    st.subheader("Log rezim pasar (forward)")
    st.dataframe(regime.tail(15), use_container_width=True)
if len(equity) > 1:
    st.subheader("Kurva ekuitas virtual (terealisasi)")
    st.line_chart(equity.set_index("Date")["Equity_IDR"])

# ---------------------------------------------------------------- sinyal kandidat paper
st.header("🎯 Sinyal kandidat paper hari ini")
st.caption("Berdasarkan aturan beku FWD_MOM_LIQUID dari protokol — **bukan rekomendasi beli**. "
           "Baris berlabel SINYAL PAPER hanya dicatat ke log paper-trading; strategi ini belum terbukti profit "
           "(v1/v2 rugi di backtest) dan tidak boleh dipakai untuk transaksi uang nyata.")

def signal_scoreboard():
    p = FWD / "data" / "PRICE_HISTORY_FORWARD_CLEAN.csv"
    if not p.exists():
        return pd.DataFrame()
    df = pd.read_csv(p, parse_dates=["Date"]).sort_values(["Symbol", "Date"])
    out = []
    for _, g in df.groupby("Symbol"):
        c = g["Close"]
        ema20 = c.ewm(span=20, adjust=False).mean()
        ema50 = c.ewm(span=50, adjust=False).mean()
        d = c.diff()
        gain = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
        loss = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
        rsi = 100 - 100 / (1 + gain / loss.replace(0, float("nan")))
        macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
        hist = macd - macd.ewm(span=9, adjust=False).mean()
        pc = c.shift(1)
        tr = pd.concat([g["High"] - g["Low"], (g["High"] - pc).abs(), (g["Low"] - pc).abs()], axis=1).max(axis=1)
        atr = tr.ewm(alpha=1/14, adjust=False).mean()
        vol_ratio = g["Volume"] / g["Volume"].rolling(20).mean()
        val_sma20 = (g["Close"] * g["Volume"]).rolling(20).mean()
        i = len(g) - 1
        out.append(dict(Symbol=g["Symbol"].iloc[i], Date=g["Date"].iloc[i], Close=float(c.iloc[i]),
                        RSI14=float(rsi.iloc[i]), ATRpct=float(atr.iloc[i] / c.iloc[i] * 100),
                        VolRatio=float(vol_ratio.iloc[i]) if pd.notna(vol_ratio.iloc[i]) else float("nan"),
                        ValueSMA20=float(val_sma20.iloc[i]) if pd.notna(val_sma20.iloc[i]) else float("nan"),
                        TrendOK=bool(c.iloc[i] > ema20.iloc[i] > ema50.iloc[i]),
                        RSI_OK=bool(55 <= rsi.iloc[i] <= 70),
                        MACD_OK=bool(macd.iloc[i] > (macd.ewm(span=9, adjust=False).mean().iloc[i])
                                     and hist.iloc[i] > 0 and hist.iloc[i] > hist.iloc[i - 1]),
                        ATR_OK=bool(atr.iloc[i] / c.iloc[i] * 100 <= 6)))
    board = pd.DataFrame(out)
    if len(board):
        board["LiquidOK"] = board.ValueSMA20 >= board.ValueSMA20.median()
        regime_ok = bool(status["regime_ok_last"]) if status else False
        board["RegimeOK"] = regime_ok
        board["Skor"] = (board.TrendOK.astype(int) + board.RSI_OK.astype(int) + board.MACD_OK.astype(int)
                         + board.ATR_OK.astype(int) + board.LiquidOK.astype(int) + board.RegimeOK.astype(int))
        board["Status"] = board.Skor.apply(lambda s: "SINYAL PAPER" if s == 6 else "—")
    return board

board = signal_scoreboard()
if len(board):
    n_sig = int((board.Status == "SINYAL PAPER").sum())
    st.metric("Sinyal paper pada data terakhir", n_sig,
              help=f"Data terakhir: {board.Date.max().date() if 'Date' in board else '-'}")
    show = board.sort_values(["Skor", "ATRpct"], ascending=[False, True])[
        ["Symbol", "Close", "Skor", "RSI14", "ATRpct", "VolRatio", "Status"]]
    show = show.assign(**{"Close": show.Close.round(2), "RSI14": show.RSI14.round(1),
                         "ATRpct": show.ATRpct.round(2), "VolRatio": show.VolRatio.round(2)})
    st.dataframe(show, use_container_width=True)
    st.caption("Skor 6 = keenam kondisi protokol terpenuhi (tren kuat, RSI 55–70, MACD bullish & naik, "
               "ATR% ≤ 6%, likuid di atas median, rezim pasar aktif). Skor < 6 berarti belum ada sinyal — "
               "saham di urutan atas hanyalah yang paling dekat memenuhi syarat, bukan rekomendasi.")
else:
    st.info("Scoreboard sinyal belum bisa dihitung — file `forward_paper/data/PRICE_HISTORY_FORWARD_CLEAN.csv` "
            "tidak ditemukan. Lakukan inisialisasi/update terlebih dahulu.")

with st.expander("ℹ️ Cara pengingat terjadwal di luar aplikasi ini"):
    st.markdown(
        "- **Di dalam aplikasi (halaman ini):** banner pengingat muncul setiap dibuka bila data ≥5 hari bursa basi.\n"
        "- **Di HP/kalender Anda:** impor `forward_paper/Pengingat_Update_Forward.ics` "
        "(Senin 16.45 WIB, berulang sampai 18 Jun 2027) ke Google/Apple Calendar.\n"
        "- **Di komputer/VPS Anda:** jalankan `python3 jadwal_update.py` (loop harian 16.45 WIB) "
        "atau jadwalkan mode `python3 jadwal_update.py --daily-check` lewat cron/Task Scheduler.\n"
        "- Arena tidak dapat mengirim push notification terjadwal ke HP; tiga lapis di atas yang menutupinya."
    )
