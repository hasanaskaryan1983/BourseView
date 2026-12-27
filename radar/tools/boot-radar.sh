#!/data/data/com.termux/files/usr/bin/sh
# رادار بازار — اجرای خودکار سرور هنگام روشن شدن گوشی با Termux:Boot
# نصب: این فایل را در ~/.termux/boot/ کپی کن و قابل اجرا کن:
#   mkdir -p ~/.termux/boot
#   cp ~/BourseView/radar/tools/boot-radar.sh ~/.termux/boot/radar.sh
#   chmod +x ~/.termux/boot/radar.sh

# گوشی اجازه ندهد اندروید ترموکس را بخواباند
termux-wake-lock

cd "$HOME/BourseView/radar" || exit 1
exec python3 server.py >> "$HOME/bourseview-radar.log" 2>&1
