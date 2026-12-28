// A Switch whose label wraps (a long one, e.g. "Open the next item after a delete or move", ran off the screen in
// test boot 5c9f8d25); it takes its column's width.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15

Switch {
    id: wrapSwitch
    width: parent ? parent.width : implicitWidth
    contentItem: Text {
        leftPadding: wrapSwitch.indicator && !wrapSwitch.mirrored ? wrapSwitch.indicator.width + wrapSwitch.spacing : 0
        rightPadding: wrapSwitch.indicator && wrapSwitch.mirrored ? wrapSwitch.indicator.width + wrapSwitch.spacing : 0
        text: wrapSwitch.text
        font: wrapSwitch.font
        color: wrapSwitch.enabled ? wrapSwitch.Universal.foreground : wrapSwitch.Universal.chromeDisabledLowColor
        wrapMode: Text.Wrap
        verticalAlignment: Text.AlignVCenter
    }
}
