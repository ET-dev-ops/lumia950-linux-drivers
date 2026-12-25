// The jump list: a tap on a letter in the app list shows every letter, 4 to a row (UIXMobile's
// GroupSelectorAlphabetReferenceSize 216 and font 81 at 1080x1920s20: 72 and 27 here); letters with apps are in the
// accent colour, the others dim. A tap on a letter goes there.
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Rectangle {
    id: jump
    color: Universal.background
    property var letters: []
    readonly property var all: ["#", "a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l", "m", "n", "o", "p",
                                "q", "r", "s", "t", "u", "v", "w", "x", "y", "z"]
    readonly property real side: Math.floor((width - 34 - 3 * 13) / 4)
    signal picked(string letter)
    signal dismissed()

    MouseArea {
        anchors.fill: parent
        onClicked: jump.dismissed()
    }
    Flickable {
        anchors.fill: parent
        contentHeight: grid.y + grid.height + 17
        Grid {
            id: grid
            x: 17
            y: 17
            columns: 4
            spacing: 13
            Repeater {
                model: jump.all
                Rectangle {
                    readonly property bool has: jump.letters.indexOf(modelData) >= 0
                    width: jump.side
                    height: jump.side
                    color: has ? Universal.accent : Universal.baseLowColor
                    Text {
                        anchors.left: parent.left
                        anchors.bottom: parent.bottom
                        anchors.leftMargin: 7
                        anchors.bottomMargin: 2
                        text: modelData
                        color: parent.has ? "#ffffff" : Universal.baseMediumLowColor
                        font.pixelSize: 27
                    }
                    TapArea {
                        anchors.fill: parent
                        enabled: parent.has
                        onTapped: jump.picked(modelData)
                    }
                }
            }
        }
    }
}
