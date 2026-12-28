// Home's Account pivot, as myTube's AccountMenu: on the thumbnail colour, 16 px in from the sides, the account (its
// picture, Sign in or the account, Add account and Sign out), then the lists, one 48 px row each with its icon in
// the accent colour in a 72 px column: Favorites, Liked, Watch later, Playlists, History, Subscribed to; then
// Settings and About (myTube's bar under the menu).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Rectangle {
    id: pane
    color: win.pal.pane
    readonly property string state_: win.account.state
    readonly property var rows: [
        {key: "favorites", text: "Favorites", glyph: "favorite,favorites,bookmarks"},
        {key: "liked", text: "Liked", glyph: "love,emblem-favorite"},
        {key: "watchlater", text: "Watch later", glyph: "clock,chronometer"},
        {key: "playlists", text: "Playlists", glyph: "view-media-playlist,media-playlist-normal"},
        {key: "history", text: "History", glyph: "view-history,clock"},
        {key: "subscribedto", text: "Subscribed to", glyph: "system-users,user-group-properties"},
        {key: "settings", text: "Settings", glyph: "configure,settings-configure"},
        {key: "about", text: "About", glyph: "help-about"}
    ]

    function choose(key) {
        if (key === "favorites") win.openFavorites()
        else if (key === "settings") win.openSettings(0)
        else if (key === "about") win.openAbout()
        else win.openSection(key)
    }

    Flickable {
        anchors.fill: parent
        contentHeight: acctCol.height + 32
        clip: true
        Column {
            id: acctCol
            x: 16
            y: 16
            width: parent.width - 32

            Item {                      // the account
                width: acctCol.width
                height: 89
                AccountPicture {
                    anchors.verticalCenter: parent.verticalCenter
                    size: 57
                    avatar: pane.state_ === "in" ? win.account.avatar : ""
                    fill: win.pal.accent
                    glyphColor: "#ffffff"
                }
                Column {
                    x: 73
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - x
                    spacing: 2
                    Text {
                        width: parent.width
                        text: pane.state_ === "in" ? "Your account" : "Sign in"
                        color: win.pal.fg
                        font.pixelSize: 14
                        font.weight: Font.Bold
                        elide: Text.ElideRight
                    }
                    Text {
                        width: parent.width
                        text: pane.state_ === "in" ? "Signed in to YouTube with Google"
                              : "Your subscriptions, likes, Watch later and history"
                        color: win.pal.subtle
                        font.pixelSize: 13
                        wrapMode: Text.Wrap
                    }
                }
                TapArea {
                    anchors.fill: parent
                    onTapped: pane.state_ === "in" ? win.openSection("playlists") : win.signIn()
                }
            }
            Row {                       // Add account, Sign out (or Sign in)
                spacing: 8
                bottomPadding: 12
                Button {
                    text: pane.state_ === "in" ? "Add account" : "Sign in"
                    flat: true
                    onClicked: pane.state_ === "in" ? win.addAccount() : win.signIn()
                }
                Button {
                    visible: pane.state_ === "in"
                    text: "Sign out"
                    flat: true
                    onClicked: win.signOut()
                }
            }
            Repeater {
                model: pane.rows
                delegate: Item {
                    width: acctCol.width
                    height: 50
                    Rectangle { width: parent.width; height: 1; color: win.pal.separator }
                    Item {
                        id: iconBox
                        y: 1
                        width: 72
                        height: 48
                        Glyph {
                            anchors.centerIn: parent
                            size: 20
                            name: modelData.glyph
                            color: win.pal.accent
                        }
                    }
                    Text {
                        x: iconBox.width + 16
                        y: 1
                        height: 48
                        width: parent.width - x
                        verticalAlignment: Text.AlignVCenter
                        text: modelData.text
                        color: win.pal.fg
                        font.pixelSize: 14
                        elide: Text.ElideRight
                    }
                    TapArea { anchors.fill: parent; onTapped: pane.choose(modelData.key) }
                }
            }
        }
    }
}
