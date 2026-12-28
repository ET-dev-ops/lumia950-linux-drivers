// The player (Movies & TV's VideoPlayerPage and its TransportControls), always dark: black, the video (mpv's own
// window, placed by player.setVideoRect over "area"), the title strip on top (MetadataOverlay: back and the name),
// and the control panel at the bottom (ControlPanelGrid, at least 120 px, no background of its own): the seek bar
// (30 px, 12 px in; its filled part the accent's lighter shade), the times under it, then the buttons: Volume and
// Subtitles and audio on the left, Skip back 10 s, Play/Pause and Skip forward 30 s in the middle, More on the right
// (Zoom to fill, Repeat, Autoplay). A tap on the video shows or hides the controls; they hide after 5 s of playing.
// Portrait: the video stays between the strip and the panel. Landscape: it fills the screen while the controls
// are down and shrinks above them while they show. A flyout (Volume, Subtitles and audio, More) opens above the
// panel and the video shrinks above it: mpv's window would cover it otherwise.
// A video watched part way: "Resume" or "Restart" first.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Rectangle {
    id: page
    objectName: "player"
    readonly property string title: ""
    property string path: ""
    property var list: []
    property real resumeAt: 0
    property int ticket: -1
    property bool asking: resumeAt > 0
    property bool controlsUp: true
    property string flyout: ""                         // "", "volume", "tracks" or "more"
    color: "#000000"
    Universal.theme: Universal.Dark

    readonly property bool landscape: width > height
    readonly property bool barsUp: controlsUp || !player.playing || flyout !== "" || player.error !== "" || asking
    readonly property real areaTop: landscape && !barsUp ? 0 : topBar.height
    readonly property real areaBottom: flyout !== "" ? flyoutBox.y : (landscape && !barsUp ? height : panel.y)
    readonly property color seekColor: Qt.lighter(Universal.accent, 1.3)
    readonly property string name: asking || player.title === "" ? library.titleFor(path) : player.title

    function back() {
        if (flyout !== "") {
            flyout = ""
            return true
        }
        return false
    }
    function start(at) {
        asking = false
        ticket = player.open(path, list.length ? list : [path], at)
        place()
    }
    function resume() { start(resumeAt) }
    function restart() { start(0) }
    // After the bindings have settled. A Timer of this page, not Qt.callLater: a call left over from a page
    // already gone ran without its context ("player is not defined", test boot 5c9f8d25).
    function place() { placeTimer.restart() }
    Timer {
        id: placeTimer
        interval: 0
        onTriggered: page.placeNow()
    }
    function placeNow() {
        var h = areaBottom - areaTop
        var on = ticket === player.ticket && !asking && player.error === "" && h > 40
        var p = page.mapToItem(null, 0, areaTop)
        player.setVideoRect(ticket, p.x, p.y, page.width, Math.max(0, h), on)
    }
    function showControls() {
        controlsUp = true
        hideTimer.restart()
    }
    function toggleControls() {
        if (flyout !== "") {
            flyout = ""
            return
        }
        controlsUp = !controlsUp
        if (controlsUp)
            hideTimer.restart()
    }
    function skipForward() {
        player.skip(30)
        showControls()
    }
    function openVolume() { flyout = "volume"; showControls() }
    function openTracks() { flyout = "tracks"; showControls() }
    function openMore() { flyout = "more"; showControls() }
    function closePopups() { flyout = "" }

    Component.onCompleted: {
        if (!asking)
            start(0)
    }
    StackView.onRemoved: player.release(ticket)
    onAreaTopChanged: place()
    onAreaBottomChanged: place()
    onWidthChanged: place()
    onHeightChanged: place()
    onAskingChanged: place()
    Connections {
        target: player
        function onChanged() { page.place() }
        function onSurfaceTapped() { page.toggleControls() }
    }
    Timer {
        id: hideTimer
        interval: 5000
        running: page.controlsUp && player.playing && page.flyout === "" && !page.asking
        onTriggered: page.controlsUp = false
    }

    Item {                                              // where the video goes
        id: area
        x: 0
        y: page.areaTop
        width: page.width
        height: Math.max(0, page.areaBottom - page.areaTop)
        BusyIndicator {
            anchors.centerIn: parent
            width: 60
            height: 60
            running: player.loading && !page.asking
            visible: running
        }
        TapArea { anchors.fill: parent; wash: false; onTapped: page.toggleControls() }
    }

    Rectangle {                                         // ErrorBorder
        visible: player.error !== ""
        anchors.centerIn: area
        width: Math.min(320, page.width - 24)
        height: Math.max(96, errorText.implicitHeight + 24)
        color: "#000000"
        border.width: 1
        border.color: "#666666"
        Text {
            id: errorText
            anchors.centerIn: parent
            width: parent.width - 24
            wrapMode: Text.Wrap
            horizontalAlignment: Text.AlignHCenter
            text: player.error
            color: "#ffffff"
            font.pixelSize: 15
        }
    }

    Item {                                              // the title strip (MetadataOverlay)
        id: topBar
        width: page.width
        height: 48
        opacity: page.barsUp ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 200 } }
        Item {
            width: 48
            height: 48
            Glyph {
                anchors.centerIn: parent
                size: 20
                name: "go-previous,draw-arrow-back"
                color: "#ffffff"
            }
            TapArea { anchors.fill: parent; onTapped: win.back() }
        }
        Text {
            x: 52
            width: parent.width - 64
            height: 48
            verticalAlignment: Text.AlignVCenter
            text: page.name
            color: "#ffffff"
            font.pixelSize: 20
            elide: Text.ElideRight
        }
    }

    Item {                                              // the control panel (ControlPanelGrid)
        id: panel
        width: page.width
        height: 126
        y: page.height - height
        opacity: page.barsUp ? 1 : 0
        visible: opacity > 0
        enabled: !page.asking
        Behavior on opacity { NumberAnimation { duration: 200 } }

        Slider {
            id: seek
            x: 12
            y: 6
            width: parent.width - 24
            height: 30
            from: 0
            to: Math.max(1, player.duration)
            onPressedChanged: {
                if (!pressed)
                    player.seek(value)
                page.showControls()
            }
            background: Rectangle {
                x: seek.leftPadding
                y: seek.topPadding + seek.availableHeight / 2 - height / 2
                width: seek.availableWidth
                height: 2
                color: "#66ffffff"
                Rectangle {
                    width: seek.visualPosition * parent.width
                    height: parent.height
                    color: page.seekColor
                }
            }
            handle: Rectangle {
                x: seek.leftPadding + seek.visualPosition * (seek.availableWidth - width)
                y: seek.topPadding + seek.availableHeight / 2 - height / 2
                width: 8
                height: 24
                radius: 4
                color: seek.pressed ? "#ffffff" : page.seekColor
            }
            Connections {
                target: player
                function onPosition() { if (!seek.pressed) seek.value = player.time }
            }
            Component.onCompleted: value = player.time
        }
        Item {                                          // the times
            x: 12
            y: seek.y + seek.height - 2
            width: parent.width - 24
            height: 18
            Text {
                text: seek.pressed ? Math.floor(seek.value / 60) + ":" + ("0" + Math.floor(seek.value % 60)).slice(-2)
                                   : player.timeText
                color: "#ffffff"
                font.pixelSize: 12
            }
            Text {
                anchors.right: parent.right
                text: player.durationText
                color: "#ffffff"
                font.pixelSize: 12
            }
        }
        Item {                                          // the buttons
            y: parent.height - 16 - 52
            width: parent.width
            height: 52
            Row {
                x: 4
                height: 52
                PlayerButton {
                    glyph: player.muted || player.volume === 0 ? "audio-volume-muted"
                                                               : "audio-volume-high,audio-volume-medium"
                    chosen: page.flyout === "volume"
                    onTapped: page.flyout = page.flyout === "volume" ? "" : "volume"
                }
                PlayerButton {
                    glyph: "media-view-subtitles-symbolic,view-media-lyrics"
                    chosen: page.flyout === "tracks"
                    onTapped: page.flyout = page.flyout === "tracks" ? "" : "tracks"
                }
            }
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                height: 52
                spacing: 4
                PlayerButton {
                    glyph: "media-seek-backward,media-skip-backward"
                    number: "10"
                    onTapped: { player.skip(-10); page.showControls() }
                }
                Item {
                    width: 52
                    height: 52
                    Rectangle {
                        anchors.centerIn: parent
                        width: 44
                        height: 44
                        radius: 22
                        color: "transparent"
                        border.width: 2
                        border.color: "#ffffff"
                        Glyph {
                            anchors.centerIn: parent
                            size: 20
                            name: player.playing ? "media-playback-pause" : "media-playback-start"
                            color: "#ffffff"
                        }
                    }
                    TapArea { anchors.fill: parent; onTapped: { player.playPause(); page.showControls() } }
                }
                PlayerButton {
                    glyph: "media-seek-forward,media-skip-forward"
                    number: "30"
                    onTapped: page.skipForward()
                }
            }
            PlayerButton {
                anchors.right: parent.right
                anchors.rightMargin: 4
                glyph: "overflow-menu,view-more-symbolic"
                chosen: page.flyout === "more"
                onTapped: page.flyout = page.flyout === "more" ? "" : "more"
            }
        }
    }

    TapArea {                                           // a tap beside an open flyout closes it
        visible: page.flyout !== ""
        anchors.fill: parent
        wash: false
        onTapped: page.flyout = ""
    }
    Rectangle {                                         // the flyouts, over the panel
        id: flyoutBox
        visible: page.flyout !== ""
        x: page.flyout === "more" ? page.width - width - 8 : 8
        y: panel.y - height + 12
        width: Math.min(page.width - 16, 300)
        height: page.flyout === "volume" ? 64
              : page.flyout === "tracks" ? Math.max(48, trackList.contentHeight + 8)
              : page.flyout === "more" ? moreCol.height + 8 : 0
        color: "#2b2b2b"
        border.width: 1
        border.color: "#3d3d3d"
        TapArea { anchors.fill: parent; wash: false }  // taps inside stay inside

        Item {                                          // Volume: mute, the slider, the value
            visible: page.flyout === "volume"
            anchors.fill: parent
            Item {
                id: muteButton
                width: 48
                height: parent.height
                Glyph {
                    anchors.centerIn: parent
                    size: 20
                    name: player.muted ? "audio-volume-muted" : "audio-volume-high,audio-volume-medium"
                    color: "#ffffff"
                }
                TapArea { anchors.fill: parent; onTapped: player.toggleMute() }
            }
            Slider {
                id: volumeSlider
                anchors.left: muteButton.right
                anchors.right: volumeValue.left
                anchors.verticalCenter: parent.verticalCenter
                from: 0
                to: 100
                stepSize: 1
                value: player.volume
                onMoved: player.setVolume(value)
            }
            Text {
                id: volumeValue
                anchors.right: parent.right
                width: 44
                height: parent.height
                verticalAlignment: Text.AlignVCenter
                text: Math.round(volumeSlider.value)
                color: "#ffffff"
                font.pixelSize: 15
            }
        }
        ListView {                                      // Subtitles and audio
            id: trackList
            visible: page.flyout === "tracks"
            anchors.fill: parent
            anchors.margins: 4
            interactive: contentHeight > height
            clip: true
            model: player.tracks
            header: Text {
                visible: player.tracks.length === 0
                height: visible ? 40 : 0
                leftPadding: 12
                verticalAlignment: Text.AlignVCenter
                text: "Not available"
                color: "#ffffff"
                opacity: 0.6
                font.pixelSize: 15
            }
            delegate: Item {
                width: ListView.view.width
                height: modelData.kind === "head" ? 32 : 40
                Text {
                    x: 12
                    width: parent.width - 24
                    height: parent.height
                    verticalAlignment: Text.AlignVCenter
                    text: modelData.text
                    color: modelData.chosen ? page.seekColor : "#ffffff"
                    opacity: modelData.kind === "head" ? 0.6 : 1
                    font.pixelSize: modelData.kind === "head" ? 13 : 15
                    font.weight: modelData.chosen ? Font.DemiBold : Font.Normal
                    elide: Text.ElideRight
                }
                TapArea {
                    visible: modelData.kind !== "head"
                    anchors.fill: parent
                    onTapped: {
                        player.setTrack(modelData.kind, modelData.id)
                        page.flyout = ""
                    }
                }
            }
        }
        Column {                                        // More
            id: moreCol
            visible: page.flyout === "more"
            y: 4
            width: parent.width
            Repeater {
                model: [["zoom", "Zoom to fill", ""], ["repeat", "Repeat", "Repeat this video"],
                        ["autoplay", "Autoplay", "Start the next video automatically"]]
                delegate: Item {
                    width: moreCol.width
                    height: modelData[2] !== "" ? 60 : 44
                    readonly property bool isOn: modelData[0] === "zoom" ? player.zoom
                                             : modelData[0] === "repeat" ? player.repeat : player.autoplay
                    Column {
                        x: 12
                        width: parent.width - 80
                        anchors.verticalCenter: parent.verticalCenter
                        Text {
                            width: parent.width
                            text: modelData[1]
                            color: "#ffffff"
                            font.pixelSize: 15
                            elide: Text.ElideRight
                        }
                        Text {
                            visible: modelData[2] !== ""
                            width: parent.width
                            text: modelData[2]
                            color: "#ffffff"
                            opacity: 0.6
                            font.pixelSize: 12
                            elide: Text.ElideRight
                        }
                    }
                    Switch {
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        checked: parent.isOn
                        onToggled: parent.toggle()
                    }
                    function toggle() {
                        if (modelData[0] === "zoom")
                            player.toggleZoom()
                        else if (modelData[0] === "repeat")
                            player.toggleRepeat()
                        else
                            player.toggleAutoplay()
                    }
                    TapArea { anchors.fill: parent; z: -1; onTapped: parent.toggle() }
                }
            }
        }
    }

    Rectangle {                                         // Resume or Restart
        visible: page.asking
        anchors.centerIn: parent
        width: Math.min(page.width - 24, 340)
        height: askCol.height + 32
        color: "#2b2b2b"
        Column {
            id: askCol
            x: 16
            y: 16
            width: parent.width - 32
            spacing: 16
            Text {
                width: parent.width
                wrapMode: Text.Wrap
                text: page.name
                color: "#ffffff"
                font.pixelSize: 20
            }
            Row {
                spacing: 8
                Button {
                    text: "Resume"
                    width: (askCol.width - 8) / 2
                    highlighted: true
                    onClicked: page.resume()
                }
                Button {
                    text: "Restart"
                    width: (askCol.width - 8) / 2
                    onClicked: page.restart()
                }
            }
        }
    }
}
