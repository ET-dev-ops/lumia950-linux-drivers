// The navigation bar (ShellChrome.dll: OnBackButtonPress, OnBackButtonPressAndHold, OnStartButtonPress,
// OnSearchButtonPress): Back, Start, Search. Back held opens the task switcher. Our own glyphs: Breeze's arrow and
// magnifier, and four outlined squares for Start.
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Rectangle {
    id: nav
    color: "#000000"
    readonly property color fg: "#ffffff"

    Row {
        anchors.fill: parent
        TapArea {
            width: nav.width / 3
            height: nav.height
            onTapped: shell.backPressed()
            onHeld: shell.backHeld()
            Glyph {
                anchors.centerIn: parent
                size: 22
                color: nav.fg
                name: "arrow-left,go-previous"
            }
        }
        TapArea {
            width: nav.width / 3
            height: nav.height
            onTapped: shell.startPressed()
            Grid {
                anchors.centerIn: parent
                columns: 2
                spacing: 2
                Repeater {
                    model: 4
                    Rectangle {
                        width: 8
                        height: 8
                        color: "transparent"
                        border.color: nav.fg
                        border.width: 1.5
                    }
                }
            }
        }
        TapArea {
            width: nav.width / 3
            height: nav.height
            onTapped: shell.searchPressed()
            Glyph {
                anchors.centerIn: parent
                size: 20
                color: nav.fg
                name: "search,edit-find,system-search"
            }
        }
    }
}
