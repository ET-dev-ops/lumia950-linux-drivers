// The tabs page: the open tabs as cards, two to a row; the bar switches between tabs and InPrivate tabs, opens a
// new one, and "..." closes them all.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: tp
    property bool showPrivate: win.current ? win.current.priv : false
    readonly property var list: showPrivate ? win.privateTabs : win.normalTabs

    Rectangle { anchors.fill: parent; color: Universal.background }
    PageHeader {
        id: head
        width: parent.width
        text: tp.showPrivate ? "InPrivate tabs" : "Tabs"
        back: true
        onBackClicked: win.closePage()
    }
    GridView {
        id: grid
        anchors.top: head.bottom
        anchors.bottom: bar.top
        x: 6
        width: parent.width - 12
        clip: true
        cellWidth: width / 2
        cellHeight: cellWidth * 1.25
        model: tp.list
        delegate: Item {
            width: grid.cellWidth
            height: grid.cellHeight
            readonly property var t: modelData
            Rectangle {
                id: card
                anchors.fill: parent
                anchors.margins: 6
                color: Universal.chromeLowColor
                border.color: parent.t === win.current ? Universal.accent : Universal.chromeHighColor
                border.width: parent.t === win.current ? 2 : 1
                clip: true
                Image {
                    anchors.fill: parent
                    anchors.margins: card.border.width
                    anchors.bottomMargin: 30
                    source: parent.parent.t.shot && !parent.parent.t.blank ? parent.parent.t.shot.url : ""
                    fillMode: Image.PreserveAspectCrop
                    verticalAlignment: Image.AlignTop
                    asynchronous: true
                }
                SiteTile {
                    anchors.centerIn: parent
                    anchors.verticalCenterOffset: -15
                    width: 48
                    height: 48
                    visible: !parent.parent.t.shot || parent.parent.t.blank
                    host: parent.parent.t.blank ? "+" : browser.hostOf(parent.parent.t.address)
                }
                Rectangle {
                    anchors.bottom: parent.bottom
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.margins: card.border.width
                    height: 30
                    color: Universal.chromeMediumColor
                    Text {
                        x: 8
                        width: parent.width - 16
                        anchors.verticalCenter: parent.verticalCenter
                        text: card.parent.t.label
                        color: Universal.foreground
                        font.pixelSize: 12
                        elide: Text.ElideRight
                    }
                }
            }
            TapArea {
                anchors.fill: parent
                onTapped: { win.select(parent.t); win.closePage() }
            }
            Item {
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: 6
                width: 36
                height: 36
                Rectangle { anchors.fill: parent; anchors.margins: 6; color: "#80000000" }
                Glyph { anchors.centerIn: parent; size: 14; name: "window-close"; color: "#ffffff" }
                TapArea { anchors.fill: parent; onTapped: win.closeTab(parent.parent.t) }
            }
        }
    }
    AppBar {
        id: bar
        anchors.bottom: parent.bottom
        width: parent.width
        menu: [{text: tp.showPrivate ? "Close all InPrivate tabs" : "Close all tabs",
                act: function () { win.closeAll(tp.showPrivate); if (tp.list.length === 0) tp.showPrivate = false }}]
        AppBarButton {
            icon: "view-private,user-identity"
            text: "InPrivate"
            checked: tp.showPrivate
            onClicked: tp.showPrivate = !tp.showPrivate
        }
        AppBarButton {
            icon: "list-add,tab-new"
            text: "New tab"
            onClicked: { win.newTab(tp.showPrivate, "", false); win.closePage() }
        }
    }
}
