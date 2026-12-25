# Deploy Permanen — Forward Paper-Trading di Streamlit Community Cloud

Paket di folder ini siap diunggah ke GitHub lalu di-deploy. Hasilnya berupa URL
permanen `https://<username>-<repo>-<app>-<hash>.streamlit.app` yang bisa dibuka
dari HP kapan saja dan ditambahkan ke home screen.

## Langkah 1 — Buat repository GitHub
1. Masuk/daftar di github.com.
2. **New repository**, nama misalnya `sinyal-saham-forward`, pilih **Public**
   (Community Cloud gratis hanya menerima repo publik), centang tidak perlu README.
3. Di halaman repo: **Add file → Upload files**, lalu seret **seluruh isi folder ini**
   (pertahankan struktur folder: `forward_app.py` di root, folder `data_clean/` dan
   `forward_paper/`, file `requirements.txt`).
4. Commit dengan pesan `Deploy forward paper-trading v1`.

> Ukuran paket hanya ±1,9 MB (di bawah batas unggah web GitHub 25 MB/file).

## Langkah 2 — Deploy di Streamlit Community Cloud
1. Buka **share.streamlit.io** dan masuk dengan akun GitHub yang sama.
2. **New app** → pilih repo `sinyal-saham-forward`, branch `main`,
   main file path: `forward_app.py`.
3. **Advanced settings** (opsional): Python 3.11 atau 3.12.
4. **Deploy!** Tunggu build selesai (±1–2 menit). URL permanen muncul di halaman app.
5. Di HP: buka URL itu sekali, lalu **Add to Home Screen** dari menu browser.

Tidak perlu secrets apa pun (data Yahoo publik, tanpa API key).

## Langkah 3 — Pemakaian harian/mingguan
- Buka URL aplikasi → banner pengingat memberi tahu bila data basi (≥5 hari bursa).
- Tap **🔄 Update data sekarang**: aplikasi menarik data Yahoo terbaru, menghitung
  sinyal FWD_MOM_LIQUID, dan memperbarui log paper.
- Status (trade tertutup x/30, AvgR, ekuitas virtual) terlihat di dashboard.

## ⚠️ Penting — soal persistensi data (wajib dibaca)
Streamlit Community Cloud **tidur setelah tidak dibuka beberapa waktu dan filesystem-nya
direset saat reboot/redeploy**. Artinya: log forward yang tercipta *setelah* deploy bisa
hilang bila app reboot sebelum sempat disimpan. Dua cara menutupnya:

1. **Cara sederhana (disarankan untuk mulai):** sebulan sekali (atau setiap selesai
   update penting), tap **⬇️ Unduh cadangan state (ZIP)** di aplikasi → ekstrak ZIP →
   unggah file-file di dalamnya ke repo GitHub yang sama (Replace file) → commit.
   Deploy berikutnya memakai state terakhir yang ter-commit. Isi ZIP sudah berstruktur
   folder yang benar (`forward_paper/...`), jadi tinggal replace.
2. **Cara lanjutan (opsional):** buat token GitHub *fine-grained* (hak Contents: Read and
   write, hanya untuk repo ini), simpan di **Streamlit Secrets** sebagai
   `GITHUB_TOKEN`, lalu minta perubahan kode agar tombol Update otomatis me-commit
   file state kembali ke repo. Minta ke asisten bila ingin versi ini.

Tanpa salah satu cara di atas, anggap data di Community Cloud bersifat sementara —
jangan jadikan satu-satunya salinan bukti forward Anda.

## Hal lain yang perlu tahu
- `jadwal_update.py` **tidak** berjalan di Community Cloud (tidak ada cron). Otomasi
  terjadwal hanya berjalan bila script itu dijalankan di PC/VPS Anda sendiri.
  Pengingat mingguan ke HP tetap berfungsi lewat
  `forward_paper/Pengingat_Update_Forward.ics` di kalender Anda.
- App yang tidur akan "bangun" saat pertama dibuka (±30 detik) — bukan error.
- Repo publik berarti kode dan data paper Anda terlihat publik. Jangan pernah
  menaruh API key/token sungguhan di repo publik; pakai Secrets bila perlu token.
- Protokol evaluasi yang dibekukan ada di `forward_paper/PROTOKOL_FORWARD.md`;
  memindahkan aplikasi ke Streamlit Cloud tidak mengubah protokol apa pun.
