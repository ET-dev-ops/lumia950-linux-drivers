// An icon from the desktop's icon theme (Breeze), drawn in one colour: image://icon (lumia_apps.IconProvider).
// NAME may list fallbacks: "clock,view-history" (breeze-dark links view-history to a magnifier, so clock comes first).
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls.Universal 2.15

Image {
    property string name
    property color color: Universal.foreground
    property real size: 20
    width: size
    height: size
    sourceSize.width: Math.ceil(size * Screen.devicePixelRatio)
    sourceSize.height: Math.ceil(size * Screen.devicePixelRatio)
    source: name ? "image://icon/" + name + "/" + color : ""
    fillMode: Image.PreserveAspectFit
    smooth: true
    mipmap: true
}
