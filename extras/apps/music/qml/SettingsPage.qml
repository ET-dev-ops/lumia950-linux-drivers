// Settings (Groove 10.18's settings page, the parts that mean something here): Music on this phone (the folder
// watched, and looking again), Playback (the Equalizer), App: Mode (Light, Dark, Use system setting), and About.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Flickable {
    id: page
    readonly property string title: "Settings"
    function back() { return false }
    contentHeight: col.height + 24
    clip: true

    Column {
        id: col
        x: 12
        width: parent.width - 24
        spacing: 6
        Text {
            topPadding: 12
            text: "Music on this phone"
            color: Universal.foreground
            font.pixelSize: 20
        }
        Text {
            width: parent.width
            wrapMode: Text.Wrap
            text: "Right now, we're watching these folders:"
            color: Universal.foreground
            opacity: 0.6
            font.pixelSize: 15
        }
        Text {
            width: parent.width
            wrapMode: Text.WrapAnywhere
            text: "~/Music"
            color: Universal.foreground
            font.pixelSize: 15
        }
        Text {
            width: parent.width
            wrapMode: Text.Wrap
            text: library.busy ? "Looking for music..." : library.count + (library.count === 1 ? " song" : " songs")
            color: Universal.foreground
            opacity: 0.6
            font.pixelSize: 13
        }
        Button {
            text: "Look again"
            enabled: !library.busy
            onClicked: library.refresh()
        }
        Text {
            topPadding: 18
            text: "Playback"
            color: Universal.foreground
            font.pixelSize: 20
        }
        Text {
            text: "Equalizer"
            color: Universal.accent
            font.pixelSize: 15
            TapArea { anchors.fill: parent; anchors.margins: -10; wash: false; onTapped: win.openEqualizer() }
        }
        Text {
            topPadding: 18
            text: "App"
            color: Universal.foreground
            font.pixelSize: 20
        }
        Text {
            text: "Mode"
            color: Universal.foreground
            font.pixelSize: 15
        }
        Repeater {
            model: [["light", "Light"], ["dark", "Dark"], ["system", "Use system setting"]]
            delegate: RadioButton {
                text: modelData[1]
                checked: library.mode === modelData[0]
                onClicked: library.setMode(modelData[0])
            }
        }
        Text {
            topPadding: 18
            text: "About"
            color: Universal.foreground
            font.pixelSize: 20
        }
        Text {
            width: parent.width
            wrapMode: Text.Wrap
            text: "Music for the Lumia 950, laid out like Windows 10 Mobile's Groove Music. mpv plays the songs; "
                  + "ffprobe reads their tags."
            color: Universal.foreground
            opacity: 0.6
            font.pixelSize: 15
        }
    }
}
