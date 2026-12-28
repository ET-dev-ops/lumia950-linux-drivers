// Equalizer (Groove 10.18's, from Settings > Playback): "Presets" (Flat, Treble boost, Bass boost, Headphones,
// Laptop, Portable speakers, Home stereo, TV, Car, Custom), then five upright sliders LOW, MID LOW, MID, MID HIGH,
// HIGH from -6 to +6 dB (the scale at the left), white thumbs and a line in the accent colour through them. Moving a
// slider makes it Custom. mpv applies it at once (player.setEqGain; lumia-music).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Flickable {
    id: page
    readonly property string title: "Equalizer"
    readonly property var gains: player.eqGains
    readonly property var bands: ["LOW", "MID LOW", "MID", "MID HIGH", "HIGH"]
    function back() { return false }
    function closePopups() { presets.popup.close() }
    contentHeight: col.height + 24
    clip: true

    Column {
        id: col
        x: 12
        width: parent.width - 24
        spacing: 8
        Text {
            topPadding: 12
            text: "Presets"
            color: Universal.foreground
            font.pixelSize: 15
        }
        ComboBox {
            id: presets
            width: Math.min(parent.width, 280)
            model: player.eqPresets
            textRole: "name"
            currentIndex: {
                for (var i = 0; i < player.eqPresets.length; i++)
                    if (player.eqPresets[i].key === player.eqPreset)
                        return i
                return 0
            }
            onActivated: function (i) { player.setEqPreset(player.eqPresets[i].key) }
            // Plain items, not the style's ItemDelegate. With accessibility on (at-spi runs in the session), Qt 5.15
            // crashed as this page went away (test boots 5c9f8d25 and 2bd13912, the core dump): the combo box's
            // delegate model deleted an ItemDelegate still in the closed popup, its visibility changed in
            // ~QQuickItem, and the accessibility bridge asked the half-destroyed control for its role
            // (QQuickControlPrivate::accessibleRole -> a virtual call past QQuickItem's vtable). Plain items are
            // not accessible, so nothing asks them.
            delegate: Item {
                width: ListView.view ? ListView.view.width : presets.width
                height: 40
                Rectangle {
                    anchors.fill: parent
                    color: presets.highlightedIndex === index ? Universal.listMediumColor : "transparent"
                }
                Text {
                    x: 12
                    width: parent.width - 24
                    anchors.verticalCenter: parent.verticalCenter
                    text: index < player.eqPresets.length ? player.eqPresets[index].name : ""
                    color: index === presets.currentIndex ? Universal.accent : Universal.foreground
                    font.pixelSize: 15
                    elide: Text.ElideRight
                }
                TapArea {
                    anchors.fill: parent
                    onTapped: {
                        presets.popup.close()
                        player.setEqPreset(player.eqPresets[index].key)
                    }
                }
            }
        }
        Item {
            id: graph
            width: parent.width
            height: 300
            readonly property real colWidth: (width - 36) / 5
            readonly property real topY: 14
            readonly property real span: height - 60

            Repeater {                                  // the scale
                model: [["+6", 0], ["0", 0.5], ["-6", 1]]
                delegate: Item {
                    y: graph.topY + modelData[1] * graph.span - 8
                    width: graph.width
                    height: 16
                    Text {
                        width: 30
                        anchors.verticalCenter: parent.verticalCenter
                        text: modelData[0]
                        color: Universal.foreground
                        opacity: 0.6
                        font.pixelSize: 12
                    }
                    Rectangle {
                        x: 36
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width - 36
                        height: 1
                        color: Universal.foreground
                        opacity: 0.1
                    }
                }
            }
            // The line through the thumbs: straight pieces (Rectangles), not a Canvas. With a Canvas here the app
            // crashed on the phone as this page was destroyed (test boot 5c9f8d25, the "back" step); the Canvas was
            // the only new thing torn down there, so none is used.
            function pointX(k) { return k === 0 ? 36 : k === 6 ? width : 36 + colWidth * (k - 0.5) }
            function pointY(k) {
                var g = page.gains
                if (k === 0 || k === 6 || !g || g.length < 5)
                    return topY + span / 2
                return topY + (1 - ((g[k - 1] || 0) + 6) / 12) * span
            }
            Repeater {
                model: 6
                delegate: Rectangle {
                    readonly property real x1: graph.pointX(index)
                    readonly property real y1: graph.pointY(index)
                    readonly property real dx: graph.pointX(index + 1) - x1
                    readonly property real dy: graph.pointY(index + 1) - y1
                    x: x1
                    y: y1 - height / 2
                    width: Math.sqrt(dx * dx + dy * dy)
                    height: 3
                    color: Universal.accent
                    antialiasing: true
                    transformOrigin: Item.Left
                    rotation: Math.atan2(dy, dx) * 180 / Math.PI
                }
            }
            Repeater {                                  // the five sliders
                model: 5
                delegate: Item {
                    x: 36 + graph.colWidth * index
                    width: graph.colWidth
                    height: graph.height
                    Slider {
                        id: band
                        orientation: Qt.Vertical
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: graph.topY - topPadding
                        height: graph.span + topPadding + bottomPadding
                        width: 40
                        from: -6
                        to: 6
                        stepSize: 0.5
                        value: page.gains[index] || 0
                        onMoved: player.setEqGain(index, value)
                        background: Rectangle {
                            x: band.leftPadding + band.availableWidth / 2 - width / 2
                            y: band.topPadding
                            width: 2
                            height: band.availableHeight
                            color: Universal.foreground
                            opacity: 0.2
                        }
                        handle: Rectangle {
                            x: band.leftPadding + band.availableWidth / 2 - width / 2
                            y: band.topPadding + band.visualPosition * (band.availableHeight - height)
                            width: 20
                            height: 20
                            radius: 10
                            color: "#ffffff"
                            border.color: band.pressed ? Universal.accent : "#80000000"
                            border.width: 1
                        }
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: graph.topY + graph.span + 16
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.Wrap
                        text: page.bands[index]
                        color: Universal.foreground
                        opacity: 0.6
                        font.pixelSize: 12
                    }
                }
            }
        }
    }
}
