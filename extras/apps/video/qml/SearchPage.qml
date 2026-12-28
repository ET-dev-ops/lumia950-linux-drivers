// Search (SearchControl, SearchResultsPage): the search box, then "Results for “...”" with the videos whose name
// has the words, two to a row; none: "Sorry, we didn't find that in your collection."
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: searchPage
    readonly property string title: "Search"
    readonly property bool keepsFocus: true            // the search box has it (Back still reaches the window)
    property string text: ""
    readonly property var results: library.revision >= 0 && text !== "" ? library.search(text) : []
    readonly property var paths: {
        var out = []
        for (var i = 0; i < results.length; i++)
            out.push(results[i].path)
        return out
    }
    readonly property real tileW: Math.floor((width - 16) / 2)
    function search(words) {
        box.text = words
        text = words.trim()
    }
    Component.onCompleted: box.forceActiveFocus()

    TextField {
        id: box
        x: 12
        y: 12
        width: parent.width - 24
        placeholderText: "Search"
        inputMethodHints: Qt.ImhNoPredictiveText
        onAccepted: searchPage.text = text.trim()
    }
    Text {
        id: heading
        visible: searchPage.text !== ""
        anchors.top: box.bottom
        anchors.topMargin: 12
        x: 12
        width: parent.width - 24
        text: "Results for \u201c" + searchPage.text + "\u201d"
        color: Universal.foreground
        font.pixelSize: 20
        elide: Text.ElideRight
    }
    EmptyText {
        visible: searchPage.text !== "" && searchPage.results.length === 0
        anchors.top: heading.bottom
        anchors.topMargin: 8
        text: "Sorry, we didn't find that in your collection."
    }
    GridView {
        anchors.top: heading.bottom
        anchors.topMargin: 4
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        leftMargin: 8
        rightMargin: 8
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        cellWidth: searchPage.tileW
        cellHeight: Math.round((searchPage.tileW - 8) * 9 / 16) + 8 + 66
        model: searchPage.results
        delegate: VideoTile {
            width: searchPage.tileW
            height: Math.round((searchPage.tileW - 8) * 9 / 16) + 8 + 66
            video: modelData
            list: searchPage.paths
        }
    }
}
