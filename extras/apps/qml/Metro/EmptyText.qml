// The grey hint of an empty list ("Calls you make and receive will appear here.").
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15

Text {
    x: 12
    width: parent ? parent.width - 24 : 300
    wrapMode: Text.Wrap
    color: Universal.baseMediumColor
    font.pixelSize: 15
}
