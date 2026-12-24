// A Windows 10 Mobile pivot: headers in a row, swipe or tap to change. With glyphs, the tab style (an icon over
// each label, the chosen one in the accent colour, as the Phone app's History and Speed dial).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15

Item {
    id: pivot
    property var titles: []
    property var glyphs: []
    property alias currentIndex: view.currentIndex
    property alias interactive: view.interactive
    default property alias content: view.contentData
    readonly property bool tabs: glyphs.length > 0

    Item {
        id: head
        width: parent.width
        height: pivot.tabs ? 58 : 48
        Row {
            id: textRow
            visible: !pivot.tabs
            x: 12
            spacing: 18
            Repeater {
                model: pivot.titles
                delegate: Text {
                    text: modelData
                    height: head.height
                    verticalAlignment: Text.AlignVCenter
                    color: index === view.currentIndex ? Universal.foreground : Universal.baseMediumLowColor
                    font.pixelSize: 24
                    font.weight: Font.Light
                    TapArea { anchors.fill: parent; wash: false; onTapped: view.currentIndex = index }
                }
            }
        }
        Row {
            visible: pivot.tabs
            width: parent.width
            Repeater {
                model: pivot.tabs ? pivot.titles : []
                delegate: Item {
                    width: head.width / Math.max(1, pivot.titles.length)
                    height: head.height
                    readonly property color tint: index === view.currentIndex ? Universal.accent
                                                                               : Universal.baseMediumColor
                    Glyph {
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: 8
                        size: 20
                        name: pivot.glyphs[index] || ""
                        color: parent.tint
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: 33
                        text: modelData
                        color: parent.tint
                        font.pixelSize: 12
                    }
                    TapArea { anchors.fill: parent; onTapped: view.currentIndex = index }
                }
            }
        }
    }
    SwipeView {
        id: view
        anchors.top: head.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        clip: true
    }
}
