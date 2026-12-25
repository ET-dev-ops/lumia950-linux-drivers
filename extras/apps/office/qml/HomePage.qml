// The start page (Office Mobile's landing page, docsui): the app's name on its colour, then Recent (grouped Pinned /
// Today / Yesterday / This Week / Last Week / Older; a long press: Remove from list), Browse (the files in
// Documents and Downloads) and New ("Blank document" and so on). The texts are the phone's own.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: home
    readonly property string noun: office.kind === "excel" ? "workbook" : office.kind === "powerpoint"
                                                                         ? "presentation" : "document"
    readonly property string icon: office.kind === "excel" ? "x-office-spreadsheet"
                                   : office.kind === "powerpoint" ? "x-office-presentation" : "x-office-document"
    property alias tab: pivot.currentIndex
    property string held: ""

    function back() {
        if (pivot.currentIndex !== 0) {
            pivot.currentIndex = 0
            return true
        }
        return false
    }
    function grouped(list) {                     // the rows with a heading before each date group
        var out = [], last = ""
        for (var i = 0; i < list.length; i++) {
            if (list[i].group !== last) {
                out.push({"head": list[i].group})
                last = list[i].group
            }
            out.push(list[i])
        }
        return out
    }

    Rectangle {
        id: band
        width: parent.width
        height: 64
        color: office.brand
        Text {
            x: 12
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 10
            text: office.title
            color: "#ffffff"
            font.pixelSize: 28
            font.weight: Font.Light
        }
    }

    Pivot {
        id: pivot
        anchors.top: band.bottom
        anchors.topMargin: 4
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        titles: ["Recent", "Browse", "New"]
        ListView {
            id: recent
            clip: true
            model: home.grouped(office.recentFiles)
            delegate: FileRow {
                width: recent.width
                row: modelData
                icon: home.icon
                onHeld: function (path) {
                    home.held = path
                    rowMenu.popup()
                }
            }
            EmptyText {
                visible: recent.count === 0
                y: 8
                text: "You have no recent " + home.noun + "s."
            }
        }
        ListView {
            id: browse
            clip: true
            model: office.files
            header: Item {
                width: browse.width
                height: 36
                Text {
                    x: 12
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Documents and Downloads"
                    color: office.brand
                    font.pixelSize: 15
                }
            }
            delegate: FileRow {
                width: browse.width
                row: modelData
                icon: home.icon
            }
            EmptyText {
                visible: browse.count === 0
                y: 44
                text: "There are no " + home.noun + "s in Documents or Downloads."
            }
        }
        Item {
            Item {
                x: 12
                y: 12
                width: 120
                height: 190
                Rectangle {
                    id: page
                    width: 120
                    height: office.kind === "powerpoint" ? 68 : 155
                    color: "#ffffff"
                    border.color: "#c8c8c8"
                    border.width: 1
                    Rectangle {
                        visible: office.kind === "excel"
                        anchors.fill: parent
                        anchors.margins: 8
                        color: "transparent"
                        border.color: "#e1e1e1"
                        Grid {
                            columns: 4
                            Repeater {
                                model: 4 * 10
                                Rectangle { width: 26; height: 13.9; color: "transparent"; border.color: "#e8e8e8" }
                            }
                        }
                    }
                }
                Text {
                    anchors.top: page.bottom
                    anchors.topMargin: 8
                    width: 120
                    wrapMode: Text.Wrap
                    text: office.blankName
                    color: "#000000"
                    font.pixelSize: 15
                }
                TapArea { anchors.fill: parent; onTapped: office.newFile() }
            }
        }
    }

    Menu {
        id: rowMenu
        MenuItem {
            text: "Remove from list"
            onTriggered: office.forget(home.held)
        }
    }
}
