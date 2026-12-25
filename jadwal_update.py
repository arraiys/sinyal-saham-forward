"""
Penjadwal update forward paper-trading (stdlib saja).

Mode:
  python3 jadwal_update.py              Loop: setiap Senin-Jumat 16.45 WIB menjalankan
                                         forward_paper.py sekali per hari. Biarkan menyala
                                         di komputer/VPS Anda.
  python3 jadwal_update.py --daily-check  Sekali jalan: bila hari ini hari bursa (Sen-Jum)
                                         dan belum update hari ini, jalankan lalu keluar.
                                         Cocok untuk cron / Task Scheduler / launchd.
  python3 jadwal_update.py --now        Jalankan sekarang sekali.

Contoh cron (Linux/macOS, tiap hari 16.50 waktu server — sesuaikan zona waktu server):
  50 16 * * 1-5  cd /path/Aplikasi_Sinyal_Saham_Syariah && /usr/bin/python3 jadwal_update.py --daily-check >> forward_paper/jadwal.log 2>&1

Contoh Windows Task Scheduler: buat task "ForwardPaperUpdate",
trigger harian Senin-Jumat 16.50, action: python.exe jadwal_update.py --daily-check
dengan "Start in" = folder Aplikasi_Sinyal_Saham_Syariah.

Catatan: pengingat di dalam aplikasi (forward_app.py) tetap bekerja tanpa file ini;
file ini hanya otomasi penarikan data di perangkat Anda sendiri.
"""
import subprocess, sys, time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent
MARK = BASE / "forward_paper" / ".jadwal_last_run.txt"
TZ = ZoneInfo("Asia/Jakarta")
RUN_AT = (16, 45)  # 16.45 WIB, setelah close bursa + buffer data Yahoo


def due_now(now: datetime) -> bool:
    if now.weekday() >= 5:
        return False
    if (now.hour, now.minute) < RUN_AT:
        return False
    today = now.date().isoformat()
    return not (MARK.exists() and MARK.read_text().strip() == today)


def run_update() -> bool:
    print(f"[{datetime.now(TZ):%F %T %Z}] menjalankan forward_paper.py ...", flush=True)
    r = subprocess.run([sys.executable, str(BASE / "forward_paper.py")], cwd=str(BASE))
    MARK.parent.mkdir(parents=True, exist_ok=True)
    MARK.write_text(datetime.now(TZ).date().isoformat())
    print(f"[{datetime.now(TZ):%F %T %Z}] selesai (exit {r.returncode})", flush=True)
    return r.returncode == 0


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "--now":
        run_update(); return
    if arg == "--daily-check":
        now = datetime.now(TZ)
        if due_now(now):
            run_update()
        else:
            print(f"[{now:%F %T %Z}] belum waktunya / sudah update hari ini — dilewati.")
        return
    print(f"Loop penjadwal aktif: Senin-Jumat {RUN_AT[0]:02d}:{RUN_AT[1]:02d} WIB. Ctrl+C berhenti.")
    while True:
        now = datetime.now(TZ)
        if due_now(now):
            run_update()
        time.sleep(30)


if __name__ == "__main__":
    main()
