// The phone's ribbon (Office Mobile's CommandPalette): a light sheet at the bottom of the page with the tab's name and
// a drop-down mark at its top (a tap lists the tabs: CommandPaletteTabSwitcher) and the tab's commands under it; the
// mark at the right hides it. The commands are the editor's children, each shown when its tab is chosen.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Rectangle {
    id: pal
    property bool shown: false
    property var titles: []
    property int tab: 0
    property bool listing: false
    default property alias content: body.data
    anchors.left: parent.left
    anchors.right: parent.right
    anchors.bottom: parent.bottom
    height: shown ? Math.min(parent.height * 0.62, 49 + (listing ? tabList.height : body.height) + 8) : 0
    color: "#f2f2f2"
    clip: true
    z: 40
    Behavior on height { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
    onShownChanged: listing = false

    MouseArea { anchors.fill: parent }             // taps on the sheet stay on it
    Rectangle { width: parent.width; height: 1; color: "#d4d4d4" }
    Item {
        id: head
        y: 1
        width: parent.width
        height: 48
        Text {
            id: tabName
            x: 12
            height: parent.height
            verticalAlignment: Text.AlignVCenter
            text: (pal.titles[pal.tab] || "") + "  \u25be"
            color: Universal.accent
            font.pixelSize: 20
            TapArea { anchors.fill: parent; anchors.margins: -6; wash: false; onTapped: pal.listing = !pal.listing }
        }
        Item {
            anchors.right: parent.right
            width: 48
            height: 48
            Glyph {
                anchors.centerIn: parent
                size: 20
                name: "go-down,arrow-down"
                color: "#333333"
            }
            TapArea { anchors.fill: parent; onTapped: pal.shown = false }
        }
    }
    Flickable {
        anchors.top: head.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        contentHeight: pal.listing ? tabList.height : body.height + 8
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: body
            visible: !pal.listing
            width: parent.width
        }
        Column {
            id: tabList
            visible: pal.listing
            width: parent.width
            Repeater {
                model: pal.titles
                delegate: Item {
                    width: tabList.width
                    height: 44
                    Text {
                        x: 12
                        height: parent.height
                        verticalAlignment: Text.AlignVCenter
                        text: modelData
                        color: index === pal.tab ? Universal.accent : "#000000"
                        font.pixelSize: 17
                    }
                    TapArea {
                        anchors.fill: parent
                        onTapped: {
                            pal.tab = index
                            pal.listing = false
                        }
                    }
                }
            }
        }
    }
}
