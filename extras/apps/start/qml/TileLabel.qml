// A tile's name, bottom left (TileTemplateContentMarginLeftTopBottom: 23 px at 1080x1920s20, 8 here).
import QtQuick 2.15

Text {
    anchors.left: parent.left
    anchors.bottom: parent.bottom
    anchors.leftMargin: 8
    anchors.bottomMargin: 5
    width: parent.width - 16
    elide: Text.ElideRight
    color: "#ffffff"
    font.pixelSize: 11
}
