// Settings (SettingsControl, the parts that mean something here): "Choose where we look for videos" (the watched
// folders), Looking again, and About.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Flickable {
    id: settings
    readonly property string title: "Settings"
    contentHeight: col.height + 24
    clip: true

    Column {
        id: col
        x: 12
        width: parent.width - 24
        spacing: 6
        Text {
            topPadding: 12
            text: "Videos"
            color: Universal.foreground
            font.pixelSize: 20
        }
        Text {
            width: parent.width
            wrapMode: Text.Wrap
            text: "Build your collection from your local video files"
            color: Universal.foreground
            opacity: 0.6
            font.pixelSize: 15
        }
        Text {
            width: parent.width
            wrapMode: Text.Wrap
            text: "Choose where we look for videos"
            color: Universal.accent
            font.pixelSize: 15
            TapArea { anchors.fill: parent; anchors.margins: -6; wash: false; onTapped: win.openFolders() }
        }
        Text {
            width: parent.width
            wrapMode: Text.Wrap
            text: library.busy ? "Adding your stuff" : library.count + (library.count === 1 ? " video" : " videos")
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
            text: "About"
            color: Universal.foreground
            font.pixelSize: 20
        }
        Text {
            width: parent.width
            wrapMode: Text.Wrap
            text: "Movies & TV for this phone: the personal videos in your folders and on removable storage, " +
                  "laid out like Windows 10 Mobile's Movies & TV and played by mpv. The store parts (Explore, " +
                  "Purchased) aren't here."
            color: Universal.foreground
            opacity: 0.6
            font.pixelSize: 15
        }
    }
}
