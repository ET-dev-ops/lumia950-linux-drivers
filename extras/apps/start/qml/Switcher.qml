// The task switcher (Back held; TASKSWITCHER.UIX in ShellChrome.dll): a card for each open app, newest first, with
// its icon and name above it and a close button (SWITCHER.CLOSE). A tap on a card brings that app up; a tap beside
// the cards closes the switcher. The cards show the app's icon, not a picture of its window.
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0
import "icons.js" as Icons

Rectangle {
    id: sw
    color: "#000000"
    readonly property var wins: shell.windows
    readonly property real cardW: Math.min(width * 0.58, height * 0.42)

    MouseArea {
        anchors.fill: parent
        onClicked: shell.hideSwitcher()
    }
    Text {
        visible: sw.wins.length === 0
        anchors.centerIn: parent
        text: "No apps are open"
        color: "#ffffff"
        opacity: 0.7
        font.pixelSize: 17
    }
    ListView {
        id: cards
        anchors.verticalCenter: parent.verticalCenter
        width: parent.width
        height: sw.cardW * 1.6 + 40
        orientation: ListView.Horizontal
        spacing: 18
        model: sw.wins
        snapMode: ListView.SnapToItem
        highlightRangeMode: ListView.StrictlyEnforceRange
        preferredHighlightBegin: (width - sw.cardW) / 2
        preferredHighlightEnd: (width + sw.cardW) / 2
        delegate: Item {
            width: sw.cardW
            height: cards.height
            Item {
                id: head
                width: parent.width
                height: 32
                Image {
                    id: small
                    anchors.verticalCenter: parent.verticalCenter
                    width: 18
                    height: 18
                    sourceSize.width: Math.ceil(18 * Screen.devicePixelRatio)
                    sourceSize.height: Math.ceil(18 * Screen.devicePixelRatio)
                    source: Icons.url(modelData.icon || "", "", "")
                }
                Text {
                    anchors.left: small.right
                    anchors.leftMargin: 6
                    anchors.right: close.left
                    anchors.verticalCenter: parent.verticalCenter
                    text: modelData.name || modelData.title
                    color: "#ffffff"
                    font.pixelSize: 13
                    elide: Text.ElideRight
                }
                TapArea {
                    id: close
                    anchors.right: parent.right
                    width: 32
                    height: 32
                    onTapped: shell.closeWindow(modelData.wid)
                    Glyph {
                        anchors.centerIn: parent
                        size: 16
                        color: "#ffffff"
                        name: "window-close,dialog-close"
                    }
                }
            }
            Rectangle {
                anchors.top: head.bottom
                anchors.topMargin: 4
                width: parent.width
                height: sw.cardW * 1.6
                color: Universal.accent
                Image {
                    anchors.centerIn: parent
                    anchors.verticalCenterOffset: -12
                    readonly property real s: parent.width * 0.32
                    width: s
                    height: s
                    sourceSize.width: Math.ceil(s * Screen.devicePixelRatio)
                    sourceSize.height: Math.ceil(s * Screen.devicePixelRatio)
                    source: Icons.url(modelData.icon || "", modelData.glyph || "", "#ffffff")
                    fillMode: Image.PreserveAspectFit
                }
                Text {
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 10
                    x: 10
                    width: parent.width - 20
                    text: modelData.title
                    color: "#ffffff"
                    font.pixelSize: 12
                    wrapMode: Text.Wrap
                    maximumLineCount: 3
                    elide: Text.ElideRight
                }
                TapArea {
                    anchors.fill: parent
                    onTapped: shell.activateWindow(modelData.wid)
                }
            }
        }
    }
}
