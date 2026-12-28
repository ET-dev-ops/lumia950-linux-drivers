// A setting that is on or off, as Windows 10 Mobile draws a toggle switch: its name above, the switch with "On" or
// "Off" beside it, and an optional line under it (the same as Start's ToggleRow).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15

Column {
    id: row
    property string text
    property string caption: ""
    property bool checked
    signal toggled(bool on)
    width: parent ? parent.width : 300
    topPadding: 8

    Text {
        width: parent.width
        text: row.text
        color: win.pal.fg
        wrapMode: Text.Wrap
        font.pixelSize: 14
    }
    Switch {
        leftPadding: 0
        text: checked ? "On" : "Off"
        checked: row.checked
        onToggled: row.toggled(checked)
    }
    Text {
        width: parent.width
        visible: row.caption !== ""
        text: row.caption
        color: win.pal.subtle
        wrapMode: Text.Wrap
        font.pixelSize: 13
    }
}
