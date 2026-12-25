// Now playing (Groove's NowPlaying page): the album art filling the page under a black fade (0 to black, at 0.6),
// or the album glyph (188 px, at 0.5); at the bottom in white: the title (20), "Artist • Album" (15), the seek row
// (the time, the bar: played #A0FFFFFF, the rest #40FFFFFF, an 18 px white knob; the length) and the buttons
// (Previous, Play/Pause, Next, Repeat, Shuffle; on = a white disc at 0.2 behind it), then the up chevron (32 px)
// that slides the play queue up. Nothing playing: "Songs you play will show up here".
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Rectangle {
    id: page
    readonly property string title: "Now playing"
    property bool queueShown: false
    color: "#000000"
    function back() {
        if (queueShown) {
            queueShown = false
            return true
        }
        return false
    }

    Image {
        id: art
        anchors.fill: parent
        source: player.song.art || ""
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        sourceSize.width: Math.ceil(width * Screen.devicePixelRatio)
        visible: status === Image.Ready
    }
    Glyph {
        visible: art.status !== Image.Ready && player.hasSong
        anchors.horizontalCenter: parent.horizontalCenter
        y: 40
        size: 188
        name: "media-album-cover,folder-sound,audio-x-generic"
        color: "#ffffff"
        opacity: 0.5
    }
    Rectangle {
        anchors.fill: parent
        opacity: 0.6
        gradient: Gradient {
            GradientStop { position: 0.0; color: "transparent" }
            GradientStop { position: 1.0; color: "#000000" }
        }
    }

    Column {                                            // nothing playing
        visible: !player.hasSong
        x: 12
        y: 12
        width: parent.width - 24
        Text {
            width: parent.width
            bottomPadding: 8
            wrapMode: Text.Wrap
            text: "Songs you play will show up here"
            color: "#ffffff"
            font.pixelSize: 20
        }
        Text {
            width: parent.width
            bottomPadding: 24
            wrapMode: Text.Wrap
            text: "What are you in the mood for?"
            color: "#ffffff"
            opacity: 0.6
            font.pixelSize: 15
        }
        Row {
            spacing: 12
            Glyph {
                size: 20
                name: "media-playlist-shuffle,media-playback-start"
                color: "#ffffff"
            }
            Text {
                text: "Play something from your music"
                color: Universal.accent
                font.pixelSize: 15
                TapArea { anchors.fill: parent; anchors.margins: -10; wash: false
                          onTapped: player.shuffleAll(library.allPaths()) }
            }
        }
    }

    Column {
        id: bottom
        visible: player.hasSong
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 8
        x: 12
        width: parent.width - 24
        Text {
            width: parent.width
            text: player.song.title || ""
            color: "#ffffff"
            font.pixelSize: 20
            elide: Text.ElideRight
        }
        Text {
            width: parent.width
            text: (player.song.artist || "") + " \u2022 " + (player.song.album || "")
            color: "#ffffff"
            font.pixelSize: 15
            elide: Text.ElideRight
        }
        Item {                                          // the seek row
            width: parent.width
            height: 48
            Text {
                id: elapsed
                width: 40
                anchors.verticalCenter: parent.verticalCenter
                text: seek.pressed ? Math.floor(seek.value / 60) + ":" + ("0" + Math.floor(seek.value % 60)).slice(-2)
                                   : player.timeText
                color: "#ffffff"
                font.pixelSize: 12
            }
            Slider {
                id: seek
                anchors.left: elapsed.right
                anchors.right: total.left
                anchors.verticalCenter: parent.verticalCenter
                from: 0
                to: Math.max(1, player.duration)
                onPressedChanged: if (!pressed) player.seek(value)
                background: Rectangle {
                    x: seek.leftPadding
                    y: seek.topPadding + seek.availableHeight / 2 - height / 2
                    width: seek.availableWidth
                    height: 3
                    color: "#40ffffff"
                    Rectangle {
                        width: seek.visualPosition * parent.width
                        height: parent.height
                        color: "#a0ffffff"
                    }
                }
                handle: Rectangle {
                    x: seek.leftPadding + seek.visualPosition * (seek.availableWidth - width)
                    y: seek.topPadding + seek.availableHeight / 2 - height / 2
                    width: 18
                    height: 18
                    radius: 9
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
                width: 40
                horizontalAlignment: Text.AlignRight
                anchors.verticalCenter: parent.verticalCenter
                text: player.durationText
                color: "#ffffff"
                font.pixelSize: 12
            }
        }
        Row {                                           // the buttons
            id: buttons
            width: parent.width
            Repeater {
                model: 5
                delegate: Item {
                    // Not "bottom.width": in a delegate (its own context) "bottom" is the Item's own anchor line, which
                    // shadows the Column's id; the first test boot (2026-12-25) drew no buttons.
                    width: buttons.width / 5
                    height: 48
                    readonly property bool on: index === 3 ? player.repeat !== "off" : index === 4 && player.shuffle
                    Rectangle {
                        anchors.centerIn: parent
                        width: 40
                        height: 40
                        radius: 20
                        color: "#ffffff"
                        opacity: 0.2
                        visible: parent.on
                    }
                    Glyph {
                        anchors.centerIn: parent
                        size: index === 1 ? 28 : 20
                        color: "#ffffff"
                        name: index === 0 ? "media-skip-backward"
                              : index === 1 ? (player.playing ? "media-playback-pause" : "media-playback-start")
                              : index === 2 ? "media-skip-forward"
                              : index === 3 ? (player.repeat === "one" ? "media-repeat-single,media-playlist-repeat-song,media-playlist-repeat"
                                                                       : "media-playlist-repeat,media-repeat-all")
                              : "media-playlist-shuffle,media-random-tracks-amarok"
                    }
                    TapArea {
                        anchors.fill: parent
                        onTapped: {
                            if (index === 0) player.previous()
                            else if (index === 1) player.playPause()
                            else if (index === 2) player.next()
                            else if (index === 3) player.cycleRepeat()
                            else player.toggleShuffle()
                        }
                    }
                }
            }
        }
        Item {                                          // the chevron: the play queue
            width: parent.width
            height: 32
            Glyph {
                anchors.centerIn: parent
                size: 20
                name: "go-up,arrow-up"
                color: "#ffffff"
                rotation: page.queueShown ? 180 : 0
            }
            TapArea { anchors.fill: parent; wash: false; onTapped: page.queueShown = !page.queueShown }
        }
    }

    Rectangle {                                         // the play queue
        id: queue
        anchors.left: parent.left
        anchors.right: parent.right
        height: parent.height * 0.7
        y: page.queueShown ? parent.height - height : parent.height
        color: Universal.theme === Universal.Dark ? "#1f1f1f" : "#f2f2f2"
        Behavior on y { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
        Text {
            x: 12
            height: 44
            verticalAlignment: Text.AlignVCenter
            text: "Up next"
            color: Universal.foreground
            font.pixelSize: 20
        }
        Item {
            anchors.right: parent.right
            width: 48
            height: 44
            Glyph {
                anchors.centerIn: parent
                size: 20
                name: "go-down,arrow-down"
                color: Universal.foreground
            }
            TapArea { anchors.fill: parent; onTapped: page.queueShown = false }
        }
        ListView {
            id: qlist
            anchors.fill: parent
            anchors.topMargin: 44
            clip: true
            model: page.queueShown ? player.upNext : []
            delegate: Item {
                width: qlist.width
                height: 52
                Column {
                    x: 12
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 76
                    Text {
                        width: parent.width
                        text: modelData.title
                        color: modelData.current ? Universal.accent : Universal.foreground
                        font.pixelSize: 15
                        elide: Text.ElideRight
                    }
                    Text {
                        width: parent.width
                        text: modelData.artist
                        color: Universal.foreground
                        opacity: 0.6
                        font.pixelSize: 13
                        elide: Text.ElideRight
                    }
                }
                Text {
                    anchors.right: parent.right
                    anchors.rightMargin: 12
                    anchors.verticalCenter: parent.verticalCenter
                    text: modelData.duration
                    color: Universal.foreground
                    opacity: 0.6
                    font.pixelSize: 13
                }
                TapArea { anchors.fill: parent; onTapped: player.jump(modelData.index) }
            }
        }
    }
}
