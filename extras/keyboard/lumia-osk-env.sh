# lumia-osk (extras/keyboard), installed as /etc/xdg/plasma-workspace/env/lumia-osk.sh: startplasma sources it at
# login. Qt 5 apps tell the accessibility bus which widget has the focus only with this set (or with a screen reader
# running), and the on-screen keyboard needs that to show itself when a text field or terminal takes the focus.
# Left out when the keyboard is off for this boot (D:\linux\noosk.flag) or ~/.config/lumia-osk.conf has autoshow = no.
if [ "$(cat /run/lumia-osk/mode 2>/dev/null)" != off ] &&
   ! grep -qsiE '^[[:space:]]*autoshow[[:space:]]*=[[:space:]]*(no|false|off|0)[[:space:]]*$' \
       "${XDG_CONFIG_HOME:-$HOME/.config}/lumia-osk.conf"; then
    export QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1
fi
