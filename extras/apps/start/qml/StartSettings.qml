// Start's settings, as the phone's Settings > Personalization > Start (PersonalizationSettingsHandlers.dll:
// SystemSettings_Personalize_Background_Mode_Selector, _ImagePicker, _TransparencySlider, _MoreTilesEnabled; their
// words in Windows.UI.SettingsHandlers-nt.pri and ShellFrameRes.dll.mui): the background (None, Tile picture, Full
// screen picture), the photo, the tiles' transparency over a full screen picture, Show more tiles. Start's menu (hold
// an empty place) opens it. Startup is ours (the phone has no other shell): whether the phone starts on Start or on
// Plasma's desktop (lumia-start: startAtStartup).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import QtQuick.Window 2.15
import Metro 1.0

Item {
    id: sp
    objectName: "startSettings"
    visible: false
    property alias picker: picker
    readonly property var modes: ["none", "tile", "full"]

    function open() {
        picker.visible = false
        flick.contentY = 0
        visible = true
    }
    function close() {
        picker.visible = false
        visible = false
    }
    function showEnd() {                // the test run: the last setting in view
        flick.contentY = Math.max(0, flick.contentHeight - flick.height)
    }
    function back() {
        if (picker.visible) {
            picker.visible = false
            return true
        }
        if (visible) {
            close()
            return true
        }
        return false
    }

    Rectangle {
        anchors.fill: parent
        color: Universal.background
    }
    MouseArea {
        anchors.fill: parent
    }
    PageHeader {
        id: head
        width: parent.width
        text: "Start"
        large: true
        back: true
        onBackClicked: sp.close()
    }
    Flickable {
        id: flick
        anchors.top: head.bottom
        anchors.bottom: parent.bottom
        width: parent.width
        contentHeight: col.height + 24
        clip: true
        Column {
            id: col
            x: 12
            width: parent.width - 24
            spacing: 4

            Heading { text: "Background" }
            ComboBox {
                id: modeBox
                objectName: "backgroundMode"
                width: parent.width
                model: ["None", "Tile picture", "Full screen picture"]
                currentIndex: Math.max(0, sp.modes.indexOf(shell.backgroundMode))
                onActivated: function (i) {
                    shell.setBackgroundMode(sp.modes[i])
                    if (i > 0 && shell.backgroundImage === "")
                        picker.open()
                }
            }
            Item { width: 1; height: 8 }
            Row {
                spacing: 12
                Rectangle {
                    width: 72
                    height: 128
                    color: Universal.baseLowColor
                    Image {
                        anchors.fill: parent
                        visible: shell.backgroundImage !== ""
                        source: shell.backgroundImage
                        sourceSize.width: Math.ceil(width * Screen.devicePixelRatio)
                        sourceSize.height: Math.ceil(height * Screen.devicePixelRatio)
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                    }
                    BusyIndicator {                 // the chosen picture is being made (shell.backgroundBusy)
                        anchors.centerIn: parent
                        running: shell.backgroundBusy
                        visible: running
                    }
                }
                Button {
                    anchors.bottom: parent.bottom
                    text: shell.backgroundImage === "" ? "Choose photo" : "Change photo"
                    onClicked: picker.open()
                }
            }

            Column {
                width: parent.width
                visible: shell.backgroundMode === "full"
                Heading { text: "Tile transparency" }
                Row {
                    width: parent.width
                    spacing: 8
                    Slider {
                        id: alpha
                        width: parent.width - pct.width - 8
                        from: 0
                        to: 100
                        stepSize: 1
                        value: shell.tileTransparency
                        onPressedChanged: if (!pressed) shell.setTileTransparency(Math.round(value))
                    }
                    Text {
                        id: pct
                        width: 44
                        anchors.verticalCenter: parent.verticalCenter
                        text: Math.round(alpha.value) + "%"
                        color: Universal.foreground
                        font.pixelSize: 15
                    }
                }
            }

            Heading { text: "Tiles" }
            ToggleRow {
                text: "Show more tiles"
                checked: shell.moreTiles
                onToggled: function (on) { shell.setMoreTiles(on) }
            }

            Heading { text: "Startup" }
            ToggleRow {
                objectName: "startAtStartup"
                text: "Start screen when the phone starts"
                caption: shell.startAtStartup ? "The phone starts on Start." :
                         "The phone starts on the desktop. \"Start screen\" in its menu opens Start; hold it there " +
                         "for \"Open at startup\"."
                checked: shell.startAtStartup
                onToggled: function (on) { shell.setStartAtStartup(on) }
            }
        }
    }

    PicturePicker {
        id: picker
        anchors.fill: parent
        visible: false
        onPicked: function (path) {
            shell.setBackgroundImage(path)
            picker.visible = false
        }
    }
}
