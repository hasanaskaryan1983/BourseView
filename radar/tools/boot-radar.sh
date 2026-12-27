#!/data/data/com.termux/files/usr/bin/sh
# رادار بازار — اجرای خودکار سرور هنگام روشن شدن گوشی با Termux:Boot
# نصب: این فایل را در ~/.termux/boot/ کپی کن و قابل اجرا کن:
#   mkdir -p ~/.termux/boot
#   cp ~/BourseView/radar/tools/boot-radar.sh ~/.termux/boot/radar.sh
#   chmod +x ~/.termux/boot/radar.sh

# مسیرها را صریح بگذار تا سرویس بوت Termux:Boot به PATH و HOME وابسته نباشد
PREFIX=/data/data/com.termux/files/usr
HOME=/data/data/com.termux/files/home
export PREFIX HOME
export PATH="$PREFIX/bin:$PATH"

LOG="$HOME/bourseview-radar.log"
exec >> "$LOG" 2>&1
echo "=== boot $(date '+%Y-%m-%d %H:%M:%S') ==="

# گوشی اجازه ندهد اندروید ترموکس را بخواباند
termux-wake-lock

cd "$HOME/BourseView/radar" || { echo "radar dir not found"; exit 1; }
python3 server.py
echo "=== server stopped (exit $?) ==="
