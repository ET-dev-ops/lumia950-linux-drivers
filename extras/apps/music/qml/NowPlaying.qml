// Now playing (Groove 10.18's Now playing page on the phone): the album art filling the page, darkened (black at
// 0.6; our Qt has no blur), and over it the art at 240 x 240 in the middle of the space above the song's title (18,
// bold) and "Artist • Album" (16, light). Then the seek row (32 high: the time, the bar, the length) and the
// transport: Previous, Play/Pause, Next, Shuffle, Repeat (on: a dot under it) and More (Save as a playlist, Clear
// Now playing, Show album, Show artist); the chevron under them shows the list: the art goes to 78 x 78 at the top
// left beside the title, and the songs fill the space (the one that plays on white at 0.1). Nothing playing: "This
// is where you'll see the song you're playing and songs that are coming up."
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Rectangle {
    id: page
    readonly property string title: "Now playing"
    property bool queueShown: false
    readonly property bool hasArt: (player.song.art || "") !== ""
    color: "#000000"
    function back() {
        if (queueShown) {
            queueShown = false
            return true
        }
        return false
    }
    function openMore() { moreMenu.popup(Math.max(0, page.width - 220), Math.max(0, controls.y - 200)) }
    function closePopups() { moreMenu.close() }

    Image {
        id: backdrop
        anchors.fill: parent
        source: player.song.art || ""
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        sourceSize.width: Math.ceil(width * Screen.devicePixelRatio / 2)
        visible: status === Image.Ready
    }
    Rectangle {
        anchors.fill: parent
        color: "#000000"
        opacity: 0.6
    }

    Column {                                            // nothing playing
        visible: !player.hasSong
        x: 12
        y: 12
        width: parent.width - 24
        Text {
            width: parent.width
            bottomPadding: 24
            wrapMode: Text.Wrap
            text: "This is where you'll see the song you're playing and songs that are coming up."
            color: "#ffffff"
            font.pixelSize: 20
        }
        Row {
            spacing: 12
            Glyph {
                size: 20
                name: "media-playlist-shuffle,media-playback-start"
                color: "#ffffff"
            }
            Text {
                text: "Shuffle all music"
                color: Universal.accent
                font.pixelSize: 15
                TapArea { anchors.fill: parent; anchors.margins: -10; wash: false
                          onTapped: player.shuffleAll(library.allPaths()) }
            }
        }
    }

    Art {                                               // the art: 240 in the middle, or 78 beside the title
        id: cover
        visible: player.hasSong && page.hasArt
        width: page.queueShown ? 78 : 240
        height: width
        x: page.queueShown ? 16 : (page.width - width) / 2
        y: page.queueShown ? 16 : Math.max(16, (meta.y - height) / 2)
        source: player.song.art || ""
        Behavior on width { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
        Behavior on x { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
        Behavior on y { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
    }
    Column {                                            // the title, the artist and album
        id: meta
        visible: player.hasSong
        x: page.queueShown && cover.visible ? 110 : 16
        width: page.width - x - 16
        y: page.queueShown ? (cover.visible ? 16 + (78 - height) / 2 : 16) : controls.y - height - 8
        Text {
            width: parent.width
            text: player.song.title || ""
            color: "#ffffff"
            font.pixelSize: 18
            font.bold: true
            elide: Text.ElideRight
        }
        Text {
            width: parent.width
            text: (player.song.artist || "") + "  \u2022  " + (player.song.album || "")
            color: "#ffffff"
            font.pixelSize: 16
            font.weight: Font.Light
            elide: Text.ElideRight
        }
    }

    ListView {                                          // the list (Now playing's songs)
        id: qlist
        visible: page.queueShown
        anchors.left: parent.left
        anchors.right: parent.right
        y: (cover.visible ? 110 : meta.y + meta.height + 16)
        height: controls.y - y
        clip: true
        model: page.queueShown ? player.upNext : []
        onModelChanged: {
            for (var i = 0; i < model.length; i++)
                if (model[i].current) {
                    positionViewAtIndex(i, ListView.Contain)
                    break
                }
        }
        delegate: Rectangle {
            width: qlist.width
            height: 52
            color: modelData.current ? "#1affffff" : "transparent"
            Column {
                x: 16
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width - 80
                Text {
                    width: parent.width
                    text: modelData.title
                    color: modelData.current ? Qt.lighter(Universal.accent, 1.3) : "#ffffff"
                    font.pixelSize: 15
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: modelData.artist
                    color: "#ffffff"
                    opacity: 0.6
                    font.pixelSize: 13
                    elide: Text.ElideRight
                }
            }
            Text {
                anchors.right: parent.right
                anchors.rightMargin: 16
                anchors.verticalCenter: parent.verticalCenter
                text: modelData.duration
                color: "#ffffff"
                opacity: 0.6
                font.pixelSize: 13
            }
            TapArea {
                anchors.fill: parent
                onTapped: player.jump(modelData.index)
                onHeld: win.songMenu(modelData, "queue", modelData.pos)
            }
        }
    }

    Column {                                            // the seek row, the transport, the chevron
        id: controls
        visible: player.hasSong
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 4
        width: parent.width
        Item {
            x: 16
            width: parent.width - 32
            height: 32
            Text {
                id: elapsed
                width: Math.max(24, implicitWidth)
                anchors.verticalCenter: parent.verticalCenter
                text: seek.pressed ? Math.floor(seek.value / 60) + ":" + ("0" + Math.floor(seek.value % 60)).slice(-2)
                                   : player.timeText
                color: "#ffffff"
                font.pixelSize: 12
            }
            Slider {
                id: seek
                anchors.left: elapsed.right
                anchors.leftMargin: 8
                anchors.right: total.left
                anchors.rightMargin: 8
                anchors.verticalCenter: parent.verticalCenter
                from: 0
                to: Math.max(1, player.duration)
                onPressedChanged: if (!pressed) player.seek(value)
                background: Rectangle {
                    x: seek.leftPadding
                    y: seek.topPadding + seek.availableHeight / 2 - height / 2
                    width: seek.availableWidth
                    height: 2
                    color: "#40ffffff"
                    Rectangle {
                        width: seek.visualPosition * parent.width
                        height: parent.height
                        color: Universal.accent
                    }
                }
                handle: Rectangle {
                    x: seek.leftPadding + seek.visualPosition * (seek.availableWidth - width)
                    y: seek.topPadding + seek.availableHeight / 2 - height / 2
                    width: 16
                    height: 16
                    radius: 8
                    color: "#ffffff"
                }
                Connections {
                    target: player
                    function onPosition() { if (!seek.pressed) seek.value = player.time }
                }
                Component.onCompleted: value = player.time
            }
            Text {
                id: total
                anchors.right: parent.right
                width: Math.max(24, implicitWidth)
                horizontalAlignment: Text.AlignRight
                anchors.verticalCenter: parent.verticalCenter
                text: player.durationText
                color: "#ffffff"
                font.pixelSize: 12
            }
        }
        Row {                                           // Previous, Play/Pause, Next, Shuffle, Repeat, More
            id: transport
            width: parent.width
            Repeater {
                model: 6
                delegate: Item {
                    // Not an outer id named like an Item property ("bottom", "top"...): in a delegate those are the
                    // Item's own anchor lines (the first test boot, 2026-12-25, drew no buttons).
                    width: transport.width / 6
                    height: 52
                    readonly property bool on: index === 3 ? player.shuffle : index === 4 && player.repeat !== "off"
                    Glyph {
                        anchors.centerIn: parent
                        size: index === 1 ? 28 : index === 5 ? 18 : 20
                        color: "#ffffff"
                        name: index === 0 ? "media-skip-backward"
                              : index === 1 ? (player.playing ? "media-playback-pause" : "media-playback-start")
                              : index === 2 ? "media-skip-forward"
                              : index === 3 ? "media-playlist-shuffle,media-random-tracks-amarok"
                              : index === 4 ? (player.repeat === "one" ? "media-repeat-single,media-playlist-repeat-song,media-playlist-repeat"
                                                                       : "media-playlist-repeat,media-repeat-all")
                              : "overflow-menu,view-more-horizontal-symbolic,view-more-symbolic,application-menu"
                    }
                    Rectangle {                         // on: a dot under it
                        visible: parent.on
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: parent.height / 2 + 15
                        width: 4
                        height: 4
                        radius: 2
                        color: "#ffffff"
                    }
                    TapArea {
                        anchors.fill: parent
                        onTapped: {
                            if (index === 0) player.previous()
                            else if (index === 1) player.playPause()
                            else if (index === 2) player.next()
                            else if (index === 3) player.toggleShuffle()
                            else if (index === 4) player.cycleRepeat()
                            else page.openMore()
                        }
                    }
                }
            }
        }
        Item {                                          // the chevron: the list
            width: parent.width
            height: 28
            Glyph {
                anchors.centerIn: parent
                size: 18
                name: "go-up,arrow-up"
                color: "#ffffff"
                rotation: page.queueShown ? 180 : 0
            }
            TapArea { anchors.fill: parent; wash: false; onTapped: page.queueShown = !page.queueShown }
        }
    }

    Menu {
        id: moreMenu
        MenuItem { text: "Save as a playlist"; onTriggered: win.newPlaylist(player.queuePaths()) }
        MenuItem { text: "Clear Now playing"; onTriggered: player.clearQueue() }
        MenuItem { text: "Show album"; onTriggered: win.showAlbumOf(player.song.path) }
        MenuItem { text: "Show artist"; onTriggered: win.openArtist(player.song.artist) }
    }
}
