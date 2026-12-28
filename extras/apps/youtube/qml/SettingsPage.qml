// Settings, as myTube's SettingsControl: a pivot (15 px semibold headers) with General, Theme and Playback. Only
// the settings that mean something here: the rest of myTube's (Landscape browsing, live tile, Timeline, gamepad,
// quality, its own player) belong to its own player and Windows.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Rectangle {
    id: sp
    property string title: "Settings"
    property int tab: 0
    color: win.pal.page
    property bool cleared: false

    Row {
        id: tabRow
        x: 4
        height: 44
        Repeater {
            model: ["General", "Theme", "Playback"]
            delegate: Text {
                height: 44
                leftPadding: 12
                rightPadding: 12
                verticalAlignment: Text.AlignVCenter
                text: modelData
                color: win.pal.fg
                opacity: index === sp.tab ? 1 : 0.5
                font.pixelSize: 15
                font.weight: Font.DemiBold
                TapArea { anchors.fill: parent; wash: false; onTapped: sp.tab = index }
            }
        }
    }
    SwipeView {
        id: tabs
        anchors.top: tabRow.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        clip: true
        currentIndex: sp.tab
        onCurrentIndexChanged: sp.tab = currentIndex

        Flickable {                     // General
            contentHeight: genCol.height + 24
            clip: true
            Column {
                id: genCol
                x: 16
                width: parent.width - 32
                spacing: 8
                ToggleRow {
                    text: "Show YouTube's own bars"
                    caption: "YouTube's top bar and its tab bar, under this app's bar. Off: only this app's bar "
                             + "shows, as in myTube."
                    checked: win.youtubeBars
                    onToggled: function (on) { win.set("youtubeBars", on) }
                }
                Text {
                    width: parent.width
                    topPadding: 12
                    text: "Links to other sites open in the browser."
                    color: win.pal.subtle
                    font.pixelSize: 13
                    wrapMode: Text.Wrap
                }
                Text {
                    width: parent.width
                    topPadding: 12
                    text: "Cookies and site data"
                    color: win.pal.fg
                    font.pixelSize: 14
                }
                Text {
                    width: parent.width
                    text: sp.cleared ? "They go when YouTube starts next; you'll need to sign in again then."
                          : "Your Google sign-in and YouTube's own settings are kept in this app's profile."
                    color: win.pal.subtle
                    font.pixelSize: 13
                    wrapMode: Text.Wrap
                }
                Button {
                    text: "Clear cookies and site data"
                    enabled: !sp.cleared
                    onClicked: { youtube.clearSiteData(); sp.cleared = true }
                }
            }
        }

        Flickable {                     // Theme
            contentHeight: themeCol.height + 24
            clip: true
            Column {
                id: themeCol
                x: 16
                width: parent.width - 32
                spacing: 2
                ButtonGroup { id: bgGroup }
                ButtonGroup { id: schemeGroup }
                Text {
                    topPadding: 8
                    text: "Background"
                    color: win.pal.fg
                    font.pixelSize: 14
                }
                Repeater {
                    model: [{key: "system", text: "System"}, {key: "light", text: "Light"},
                            {key: "dark", text: "Dark"}]
                    delegate: RadioButton {
                        ButtonGroup.group: bgGroup
                        text: modelData.text
                        checked: win.bgMode === modelData.key
                        onClicked: win.set("background", modelData.key)
                    }
                }
                Text {
                    width: parent.width
                    text: "YouTube's pages follow the background from the next start."
                    color: win.pal.subtle
                    font.pixelSize: 13
                    wrapMode: Text.Wrap
                }
                Text {
                    topPadding: 16
                    text: "Color scheme"
                    color: win.pal.fg
                    font.pixelSize: 14
                }
                Repeater {
                    model: youtube.schemes
                    delegate: Item {
                        id: schemeRow
                        width: themeCol.width
                        height: schemeButton.height
                        readonly property var colors: youtube.scheme(modelData.key, win.dark, "" + lumia.accent)
                        RadioButton {
                            id: schemeButton
                            ButtonGroup.group: schemeGroup
                            text: modelData.name
                            checked: win.schemeName === modelData.key
                            onClicked: win.set("scheme", modelData.key)
                        }
                        Rectangle {             // the scheme's top bar, with its text colour
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            width: 44
                            height: 24
                            color: schemeRow.colors.page
                            border.width: 1
                            border.color: win.pal.separator
                            Rectangle {
                                anchors.fill: parent
                                color: schemeRow.colors.topBar
                                Text {
                                    anchors.centerIn: parent
                                    text: "Aa"
                                    color: schemeRow.colors.topBarFg
                                    font.pixelSize: 12
                                    font.weight: Font.DemiBold
                                }
                            }
                        }
                    }
                }
            }
        }

        Flickable {                     // Playback
            contentHeight: playCol.height + 24
            clip: true
            Column {
                id: playCol
                x: 16
                width: parent.width - 32
                spacing: 8
                ToggleRow {
                    text: "Continue playing when you leave the app"
                    caption: "A video keeps playing when YouTube is minimized or the screen goes off. "
                             + "From the next page you open."
                    checked: win.backgroundPlay
                    onToggled: function (on) { win.set("backgroundPlay", on) }
                }
                Text {
                    width: parent.width
                    topPadding: 12
                    text: "Videos play in YouTube's own web player (myTube's \"Use the official YouTube web "
                          + "player\"). Quality, captions and autoplay are in the player's own menu."
                    color: win.pal.subtle
                    font.pixelSize: 13
                    wrapMode: Text.Wrap
                }
            }
        }
    }
}
