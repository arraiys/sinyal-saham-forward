# Protokol Forward Paper-Trading — DIBEKUKAN 25 Desember 2026

Dokumen ini adalah **kontrak evaluasi**. Kriteria di bawah ditulis sebelum trade forward
pertama dinilai dan tidak boleh diubah di tengah jalan. Perubahan apa pun = protokol baru
dengan jam evaluasi yang diulang dari nol.

## 1. Kandidat yang dibekukan (dari v2, tanpa tuning)

**FWD_MOM_LIQUID** = aturan `V2_MOM_LIQUID` dari `sinyal_engine_v2.py`, persis:

- Sinyal di close hari t, entry di **Open t+1** (tanpa modal nyata — paper saja):
  Close > EMA20 > EMA50; RSI14 55–70; MACD > Signal dan Histogram > 0 dan naik;
  ATR% (ATR14/Close) ≤ 6%; likuid: ValueSMA20 ≥ median lintas-saham hari itu.
- **TP = Entry + 2,5×ATR14; SL = Entry − 1,5×ATR14.** Jika TP & SL kena di hari yang
  sama, SL yang dihitung. Maksimum tahan 10 hari perdagangan (keluar di close hari ke-10).
- **Trend exit:** bila Close < EMA20, keluar di Open berikutnya.
- Satu posisi terbuka per saham. Biaya paper: beli 0,15%, jual 0,25%.
- Sizing paper: **modal virtual Rp100.000.000, risiko 1% per trade**
  (jumlah saham = 1% ekuitas ÷ jarak Entry−SL, dibulatkan turun ke lot 100 lembar;
  bila < 1 lot, trade dilewati dan dicatat). Ekuitas acuan = ekuitas terealisasi saat entry.

Pemilihan kandidat ini adalah keputusan penelitian dari laporan v2 (paling tidak buruk:
−1,13%/trade, PF 0,63 in-sample) — **bukan** bukti edge. Justru paper-trading inilah uji
pertama yang sebenarnya di luar sampel tuning.

## 2. Amendemen rezim pasar (dinyatakan sebelum trade pertama)

Aturan v2 memakai rezim JII (JII > EMA50 dan EMA50-JII naik 5 hari). Pada 25 Des 2026 feed
JII di Yahoo Finance terkonfirmasi mati (halaman riwayat kosong, API tanpa deret waktu),
sementara ^JKSE/IHSG hidup normal. Hierarki rezim forward yang dibekukan sekarang:

1. **JII resmi**, apabila pengguna memasok update `MARKET_INDEX.csv` dari downloader-nya
   ke folder `inbox/` — aturan persis seperti v2.
2. Bila tidak tersedia: **Amendemen IHSG** — rezim = IHSG > EMA50(IHSG) dan EMA50 naik
   5 hari. Setiap trade dicatat berlabel `RegimeSource=IHSG_AMENDED`, dan hasil forward
   **tidak** diklaim sebagai replikasi persis v2.
3. ISSI_PROXY (sintetik, dari 30 saham) selalu dicatat sebagai pembanding, tidak dipakai
   sebagai pemicu.

## 3. Kriteria evaluasi (dibekukan)

- **Metrik utama: AvgR** forward (return bersih ÷ jarak SL awal per trade), plus PF dan
  kurva ekuitas virtual.
- **Titik evaluasi formal:** saat trade tertutup ke-30 tercapai, atau **18 Jun 2027**
  (6 bulan), mana yang lebih dulu.
  - Bila 30 trade belum tercapai pada 18 Jun 2027: bukti **tidak cukup** — tidak ada
    klaim sukses; pilihan hanya memperpanjang paper-trading dengan protokol sama
    atau menghentikan riset.
  - Klaim "lolos ke tahap diskusi live" hanya bila **sekaligus**: n ≥ 30, AvgR > 0,
    PF > 1, dan ekuitas virtual > Rp100 juta. Nilai-p AvgR dilaporkan apa adanya.
- **Futility stop (berhenti lebih awal, tanpa menunggu 30):** bila n ≥ 15 trade tertutup
  dan AvgR ≤ −0,30 → kandidat **ditolak**, riset forward dihentikan.
- **Dilarang:** mengubah parameter/kandidat di tengah jalan, menambah kandidat baru ke
  log yang sama, atau menghentikan pengumpulan hanya karena hasil sementara terlihat
  bagus sebelum n ≥ 30 (tidak ada *peeking* untuk klaim sukses).

## 4. Cara menjalankan & memperbarui

- Mesin: `forward_paper.py` — menarik data Yahoo terbaru, menggabungkannya ke riwayat
  bersih (bar non-integer otomatis dikarantina seperti kasus ENRG), menghitung ulang
  indikator secara kausal, mengevaluasi sinyal forward, dan memperbarui log paper.
- Jalankan ulang setiap ada data baru (idealnya mingguan setelah close bursa):
  `python3 forward_paper.py`
- Output: `paper/SIGNAL_LOG.csv`, `paper/TRADE_LOG_FORWARD.csv`,
  `paper/EQUITY_CURVE.csv`, `paper/REGIME_LOG.csv`, `paper/STATUS.md`.
- Periode benih (seed) 21–23 Des 2026 yang ditarik pada 25 Des 2026 dihitung sebagai
  hari forward biasa (kriteria butir 3 sudah dinyatakan di laporan v2 sebelum data ini
  ditarik). Tanggal sampel historis terakhir tetap 18 Des 2026; tidak ada sinyal yang
  dievaluasi mundur ke periode tuning.

## Adendum penjadwalan (25 Des 2026, tidak mengubah aturan evaluasi)

Pengingat update dipasang tiga lapis, semuanya hanya memicu penarikan data — tidak ada
yang mengubah sinyal, TP/SL, sizing, atau kriteria butir 3:

1. **Dalam aplikasi** `forward_app.py`: banner muncul bila data ≥ 5 hari bursa / ≥ 7 hari
   kalender basi, dilengkapi tombol "Update data sekarang".
2. **Kalender pengguna**: `Pengingat_Update_Forward.ics` (Senin 16.45 WIB berulang s.d.
   18 Jun 2027) untuk diimpor ke Google/Apple Calendar.
3. **Perangkat pengguna**: `jadwal_update.py` (loop harian 16.45 WIB atau mode
   `--daily-check` untuk cron/Task Scheduler).

## 5. Kejujuran batas

Paper-trading tidak membuktikan keterlaksanaan (spread, antrian lot, limit ARA-ARB,
dan fee broker nyata tidak dimodelkan selain asumsi 0,15%/0,25%). Hasil forward yang
"lolos" pun hanya membuka diskusi tahap berikutnya, bukan izin trading uang nyata.
Dokumen ini bukan rekomendasi investasi.
