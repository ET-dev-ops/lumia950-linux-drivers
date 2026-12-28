// Favorites: myTube's own list of videos (here: pages saved with "..." > Add to favorites), newest first. A tap opens
// one; a hold removes it.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Rectangle {
    id: favPage
    property string title: "Favorites"
    color: win.pal.page
    property var chosen: null

    EmptyText {
        y: 16
        visible: favList.count === 0
        text: "Videos you add to Favorites show here. On a video, tap ... and then Add to favorites."
        color: win.pal.subtle
    }
    ListView {
        id: favList
        anchors.fill: parent
        topMargin: 8
        clip: true
        model: youtube.favorites
        delegate: Item {
            width: favList.width
            height: 64
            Rectangle {
                id: thumbBox
                x: 16
                y: 8
                width: 85
                height: 48
                color: win.pal.pane
                Glyph {
                    anchors.centerIn: parent
                    size: 20
                    name: "media-playback-start"
                    color: win.pal.subtle
                }
            }
            Column {
                x: thumbBox.x + thumbBox.width + 12
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width - x - 16
                Text {
                    width: parent.width
                    text: modelData.title
                    color: win.pal.fg
                    font.pixelSize: 14
                    maximumLineCount: 2
                    wrapMode: Text.Wrap
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: modelData.when
                    color: win.pal.subtle
                    font.pixelSize: 13
                }
            }
            TapArea {
                anchors.fill: parent
                onTapped: { var u = youtube.pageFor(modelData.url); win.openUrl(u, "Favorites") }
                onHeld: { favPage.chosen = modelData; removeMenu.popup() }
            }
        }
    }
    Menu {
        id: removeMenu
        MenuItem {
            text: "Remove from favorites"
            onTriggered: if (favPage.chosen) youtube.removeFavorite(favPage.chosen.url)
        }
        MenuItem {
            text: "Copy link"
            onTriggered: if (favPage.chosen) lumia.copyText(favPage.chosen.url)
        }
    }
}
