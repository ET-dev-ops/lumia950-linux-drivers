// One tile of Start: the app's glyph (white line art) or its own icon on the accent colour, its name bottom left on
// medium and larger tiles, and for some apps live content (startmenu.dll's TILETEMPLATE*): the count of missed
// calls or unread messages beside the glyph (MetroCount), the newest unread message or the last web page sliding up
// over the front now and then (Flip), a mosaic of the people in People, today's date and the next event (Calendar),
// the newest pictures in turn (Cycle); Mail: the unread count and the newest unread mail flipping up. Start's background (Settings > Personalization > Start): with "Tile picture" the tiles
// are windows onto the picture (pictureTop: where it is, moved a little by the scrolling), with "Full screen picture"
// the accent is see-through (shell.tileAlpha, the transparency slider) over the picture behind. While editing: the selected tile has an unpin button top right and a resize button
// bottom right, and can be dragged to another place; the others shrink a little.
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0
import "icons.js" as Icons

Item {
    id: tile
    property var info: ({})
    property real cell: 50
    property real gap: 5
    property real margin: 10
    property bool animate: false
    property bool editing: false
    property bool selected: false
    property bool flipped: false
    property real pictureTop: 0         // the picture's top in the grid's coordinates (TilesPage)
    property real pictureW: 360
    property real pictureH: 640
    readonly property bool tilePicture: shell.backgroundMode === "tile"
    readonly property bool dragging: press.drag.active
    readonly property string size: info.size || "medium"
    readonly property bool small: size === "small"
    readonly property bool wideish: (info.w || 2) >= 4
    readonly property string kind: info.live || ""
    readonly property color fg: "#ffffff"
    readonly property real dpr: Screen.devicePixelRatio
    readonly property real iconSize: small ? height * 0.5 : Math.min(width, height) * 0.36
    readonly property Component frontFace: {
        if (kind === "phone" || kind === "messaging" || kind === "mail")
            return countFace
        if (kind === "people" && !small && live.people.length > 0)
            return peopleFace
        if (kind === "calendar")
            return calendarFace
        if (kind === "photos" && !small && live.photos.length > 0)
            return photoFace
        return plainFace
    }
    readonly property Component backFace: {
        if (small)
            return null
        if (kind === "messaging" && live.message)
            return messageFace
        if (kind === "mail" && live.mailNewest)
            return mailFace
        if (kind === "browser" && live.page)
            return pageFace
        return null
    }
    signal tapped()
    signal held()
    signal unpin()
    signal resize()
    signal dropped(real cx, real cy)

    x: margin + (info.col || 0) * (cell + gap)
    y: (info.row || 0) * (cell + gap)
    width: (info.w || 2) * cell + ((info.w || 2) - 1) * gap
    height: (info.h || 2) * cell + ((info.h || 2) - 1) * gap
    z: dragging ? 10 : (selected ? 5 : 0)
    Behavior on x { enabled: !tile.dragging; NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
    Behavior on y { enabled: !tile.dragging; NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }

    // Back to its place in the grid (after a drag that moved nothing).
    function home() {
        x = Qt.binding(function () { return margin + (info.col || 0) * (cell + gap) })
        y = Qt.binding(function () { return (info.row || 0) * (cell + gap) })
    }

    onDraggingChanged: if (!dragging) dropped(x + width / 2, y + height / 2)
    onBackFaceChanged: if (!backFace) flipped = false
    onEditingChanged: flipped = false

    Rectangle {
        id: face
        anchors.fill: parent
        color: tile.tilePicture ? "#000000"
               : shell.backgroundMode === "full" ? Qt.rgba(Universal.accent.r, Universal.accent.g, Universal.accent.b,
                                                           shell.tileAlpha)
               : Universal.accent
        clip: true
        scale: tile.editing && !tile.selected ? 0.9 : (press.pressed && !tile.editing ? 0.96 : 1)
        opacity: tile.editing && !tile.selected ? 0.7 : 1
        Behavior on scale { NumberAnimation { duration: 120 } }

        // Tile picture: this tile's part of the picture, which stays put while the tile moves (and drags).
        Image {
            visible: tile.tilePicture
            x: -tile.x
            y: tile.pictureTop - tile.y
            width: tile.pictureW
            height: tile.pictureH
            source: visible ? shell.backgroundImage : ""
            sourceSize.width: Math.ceil(tile.pictureW * tile.dpr)
            sourceSize.height: Math.ceil(tile.pictureH * tile.dpr)
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
        }
        Rectangle {
            visible: tile.tilePicture
            anchors.fill: parent
            color: "#26000000"          // keeps the white glyph and name readable on a light picture
        }

        // The front and, below it, the back; the pair slides up to show the back and down again.
        Item {
            width: face.width
            height: face.height * 2
            y: tile.flipped ? -face.height : 0
            Behavior on y { NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }
            Loader {
                width: face.width
                height: face.height
                sourceComponent: tile.frontFace
            }
            Loader {
                y: face.height
                width: face.width
                height: face.height
                active: tile.backFace !== null
                sourceComponent: tile.backFace
            }
        }
    }

    Timer {
        interval: 6000 + Math.floor(Math.random() * 5000)
        running: tile.animate && tile.backFace !== null
        repeat: true
        onTriggered: tile.flipped = !tile.flipped
    }

    MouseArea {
        id: press
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        preventStealing: tile.editing && tile.selected
        drag.target: tile.editing && tile.selected ? tile : null
        drag.threshold: 8
        property real heldAt: 0
        // lumia-touch makes a held finger a right-click; a mouse holds or right-clicks. Either counts once.
        function hold() {
            var t = Date.now()
            if (t - heldAt > 800) {
                heldAt = t
                tile.held()
            }
        }
        onClicked: function (mouse) {
            if (mouse.button === Qt.RightButton)
                hold()
            else
                tile.tapped()
        }
        onPressAndHold: hold()
    }

    // Editing: unpin (top right) and resize (bottom right).
    Rectangle {
        visible: tile.selected && !tile.dragging
        width: 24
        height: 24
        radius: 12
        x: tile.width - 18
        y: -6
        color: Universal.foreground
        Glyph {
            anchors.centerIn: parent
            size: 14
            name: "window-unpin,unpin,list-remove"
            color: Universal.background
        }
        TapArea {
            anchors.fill: parent
            anchors.margins: -6
            wash: false
            onTapped: tile.unpin()
        }
    }
    Rectangle {
        visible: tile.selected && !tile.dragging
        width: 24
        height: 24
        radius: 12
        x: tile.width - 18
        y: tile.height - 18
        color: Universal.foreground
        Glyph {
            anchors.centerIn: parent
            size: 14
            name: "transform-scale,view-fullscreen,zoom-fit-best"
            color: Universal.background
        }
        TapArea {
            anchors.fill: parent
            anchors.margins: -6
            wash: false
            onTapped: tile.resize()
        }
    }

    // ---- the faces

    Component {
        id: plainFace
        Item {
            Image {
                anchors.centerIn: parent
                anchors.verticalCenterOffset: tile.small ? 0 : -tile.height * 0.05
                width: tile.iconSize
                height: tile.iconSize
                sourceSize.width: Math.ceil(tile.iconSize * tile.dpr)
                sourceSize.height: Math.ceil(tile.iconSize * tile.dpr)
                source: Icons.url(tile.info.icon, tile.info.glyph, tile.fg)
                fillMode: Image.PreserveAspectFit
                smooth: true
                mipmap: true
            }
            Text {
                visible: tile.kind === "desktop" && tile.wideish
                x: 8
                y: 6
                text: "Manjaro · KDE Plasma"
                color: tile.fg
                opacity: 0.85
                font.pixelSize: 12
            }
            TileLabel {
                visible: !tile.small
                text: tile.info.name || ""
            }
        }
    }

    Component {
        id: countFace
        Item {
            id: cf
            readonly property int count: tile.kind === "phone" ? live.missed :
                                         tile.kind === "mail" ? live.mail : live.unread
            readonly property string countText: count > 99 ? "99+" : String(count)
            Row {
                anchors.centerIn: parent
                anchors.verticalCenterOffset: tile.small ? 0 : -tile.height * 0.05
                spacing: cf.count > 0 && !tile.small ? 6 : 0
                Image {
                    width: tile.iconSize
                    height: tile.iconSize
                    sourceSize.width: Math.ceil(tile.iconSize * tile.dpr)
                    sourceSize.height: Math.ceil(tile.iconSize * tile.dpr)
                    source: Icons.url(tile.info.icon, tile.info.glyph, tile.fg)
                    fillMode: Image.PreserveAspectFit
                    smooth: true
                    mipmap: true
                }
                Text {
                    visible: cf.count > 0 && !tile.small
                    anchors.verticalCenter: parent.verticalCenter
                    text: cf.countText
                    color: tile.fg
                    font.pixelSize: Math.max(16, tile.height * 0.23)
                }
            }
            Text {
                visible: tile.small && cf.count > 0
                anchors.top: parent.top
                anchors.right: parent.right
                anchors.margins: 3
                text: cf.countText
                color: tile.fg
                font.pixelSize: 11
                font.weight: Font.DemiBold
            }
            TileLabel {
                visible: !tile.small
                text: tile.info.name || ""
            }
        }
    }

    Component {
        id: messageFace
        Item {
            Column {
                x: 8
                y: 6
                width: parent.width - 16
                spacing: 2
                Text {
                    width: parent.width
                    text: live.message ? live.message.name : ""
                    color: tile.fg
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: live.message ? live.message.text : ""
                    color: tile.fg
                    opacity: 0.9
                    font.pixelSize: 12
                    wrapMode: Text.Wrap
                    maximumLineCount: tile.info.h >= 4 ? 8 : 3
                    elide: Text.ElideRight
                }
            }
            TileLabel { text: tile.info.name || "" }
            Text {
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                anchors.rightMargin: 8
                anchors.bottomMargin: 5
                text: live.unread > 0 ? String(live.unread) : ""
                color: tile.fg
                font.pixelSize: 11
            }
        }
    }

    Component {
        id: mailFace
        Item {
            Column {
                x: 8
                y: 6
                width: parent.width - 16
                spacing: 2
                Text {
                    width: parent.width
                    text: live.mailNewest ? live.mailNewest.from : ""
                    color: tile.fg
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: live.mailNewest ? live.mailNewest.subject : ""
                    color: tile.fg
                    opacity: 0.9
                    font.pixelSize: 12
                    wrapMode: Text.Wrap
                    maximumLineCount: tile.info.h >= 4 ? 8 : 3
                    elide: Text.ElideRight
                }
            }
            TileLabel { text: tile.info.name || "" }
            Text {
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                anchors.rightMargin: 8
                anchors.bottomMargin: 5
                text: live.mail > 0 ? String(live.mail) : ""
                color: tile.fg
                font.pixelSize: 11
            }
        }
    }

    Component {
        id: pageFace
        Item {
            Column {
                x: 8
                y: 6
                width: parent.width - 16
                spacing: 3
                Text {
                    width: parent.width
                    text: live.page ? live.page.title : ""
                    color: tile.fg
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                    wrapMode: Text.Wrap
                    maximumLineCount: 3
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: live.page ? live.page.host : ""
                    color: tile.fg
                    opacity: 0.85
                    font.pixelSize: 11
                    elide: Text.ElideRight
                }
            }
            TileLabel { text: tile.info.name || "" }
        }
    }

    Component {
        id: calendarFace
        Item {
            id: cal
            property date today: new Date()
            // lumia-calendar's next event (upcoming.json), on medium and larger tiles: its title, place and time
            readonly property var next: tile.kind === "calendar" && !tile.small && live.events.length > 0 ?
                                            live.events[0] : null
            function when(e) {
                if (e.allDay)
                    return "All day"
                var a = new Date(e.start), b = new Date(e.end)
                var t = Qt.formatTime(a, "h:mm AP") + (tile.wideish ? " - " + Qt.formatTime(b, "h:mm AP") : "")
                return a.toDateString() === cal.today.toDateString() ? t : Qt.formatDate(a, "ddd") + " " + t
            }
            Timer {
                interval: 60000
                running: true
                repeat: true
                onTriggered: cal.today = new Date()
            }
            Column {
                visible: cal.next !== null
                x: 8
                y: 6
                width: parent.width - 16
                spacing: 1
                Text {
                    width: parent.width
                    text: cal.next ? cal.next.title : ""
                    color: tile.fg
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    visible: text !== ""
                    text: cal.next ? cal.next.location : ""
                    color: tile.fg
                    opacity: 0.9
                    font.pixelSize: 12
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    text: cal.next ? cal.when(cal.next) : ""
                    color: tile.fg
                    opacity: 0.9
                    font.pixelSize: 12
                    elide: Text.ElideRight
                }
            }
            Text {
                visible: tile.small
                anchors.centerIn: parent
                text: Qt.formatDate(cal.today, "d")
                color: tile.fg
                font.pixelSize: tile.height * 0.45
                font.weight: Font.Light
            }
            Column {
                visible: !tile.small
                anchors.left: parent.left
                anchors.bottom: parent.bottom
                anchors.leftMargin: 8
                anchors.bottomMargin: 4
                Text {
                    text: Qt.formatDate(cal.today, cal.next ? "dddd d" : "dddd")
                    color: tile.fg
                    font.pixelSize: 12
                }
                Text {
                    visible: !cal.next
                    text: Qt.formatDate(cal.today, "d")
                    color: tile.fg
                    font.pixelSize: Math.max(24, tile.height * 0.3)
                    font.weight: Font.Light
                }
            }
        }
    }

    Component {
        id: peopleFace
        Item {
            id: ppl
            readonly property int pc: tile.wideish ? 6 : 3
            readonly property int pr: Math.max(1, Math.round(pc * tile.height / tile.width))
            readonly property var names: live.people
            property var turns: []
            Timer {
                interval: 3000
                running: tile.animate && ppl.names.length > ppl.pc * ppl.pr
                repeat: true
                onTriggered: {
                    var t = ppl.turns.slice()
                    var i = Math.floor(Math.random() * ppl.pc * ppl.pr)
                    t[i] = (t[i] || 0) + 1
                    ppl.turns = t
                }
            }
            Grid {
                anchors.fill: parent
                columns: ppl.pc
                Repeater {
                    model: ppl.pc * ppl.pr
                    Rectangle {
                        readonly property string person: ppl.names.length
                            ? ppl.names[(index + (ppl.turns[index] || 0) * ppl.pc * ppl.pr) % ppl.names.length] : ""
                        width: tile.width / ppl.pc
                        height: tile.height / ppl.pr
                        color: Qt.darker(Universal.accent, 1 + ((index * 3) % 5) * 0.09)
                        Text {
                            anchors.centerIn: parent
                            text: lumia.initials(parent.person)
                            color: tile.fg
                            font.pixelSize: parent.height * 0.36
                        }
                    }
                }
            }
            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                height: 26
                gradient: Gradient {
                    GradientStop { position: 0.0; color: "transparent" }
                    GradientStop { position: 1.0; color: Qt.rgba(0, 0, 0, 0.55) }
                }
            }
            TileLabel { text: tile.info.name || "" }
        }
    }

    Component {
        id: photoFace
        Item {
            id: ph
            property int i: 0
            readonly property var list: live.photos
            Image {
                anchors.fill: parent
                source: ph.list.length ? Icons.fileUrl(ph.list[ph.i % ph.list.length]) : ""
                sourceSize.width: Math.ceil(tile.width * tile.dpr)
                sourceSize.height: Math.ceil(tile.height * tile.dpr)
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
            }
            Timer {
                interval: 7000
                running: tile.animate && ph.list.length > 1
                repeat: true
                onTriggered: ph.i = ph.i + 1
            }
            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                height: 26
                gradient: Gradient {
                    GradientStop { position: 0.0; color: "transparent" }
                    GradientStop { position: 1.0; color: Qt.rgba(0, 0, 0, 0.55) }
                }
            }
            TileLabel { text: tile.info.name || "" }
        }
    }
}
