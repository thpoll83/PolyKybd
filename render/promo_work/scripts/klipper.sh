#!/bin/bash
# KDE's clipboard manager (Klipper, from plasma-workspace) on the recording desktop, with
# a short clipboard history; super_v.mp4 shows its popup via D-Bus at 0.27 s
export DISPLAY=:5
dbus-launch --sh-syntax > /tmp/dbus.env; . /tmp/dbus.env; echo $DBUS_SESSION_BUS_ADDRESS > /tmp/dbus.addr
setsid nohup env QT_QPA_PLATFORMTHEME=kde klipper > /tmp/klipper.log 2>&1 < /dev/null &
sleep 6
for t in "Lunch on Thursday, 12:30 at the station" "https://edu.kde.org/kstars/" "Train tickets: Friday, 7:00, platform 4" \
         "galaxy-ngc4302.xcf" "#3daee9" "Pack the bag, Saturday hike"; do
    printf "%s" "$t" | xclip -selection clipboard; sleep 0.8
done
# record: rec super_v 2.6; sleep 0.4; qdbus org.kde.klipper /klipper org.kde.klipper.klipper.showKlipperPopupMenu;
#         then Down three times, 0.35 s apart
