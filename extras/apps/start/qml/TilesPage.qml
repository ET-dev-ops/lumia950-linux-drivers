// Start's tiles: a grid 6 cells wide in portrait (8 with "Show more tiles"; more in landscape, the cells keep their
// size), the tiles placed in order at the first free place (lumia-start's pack()), 5 px apart (20 px at 1440x2560:
// the FFU's tile art is 147, 314 and 648 px for small, medium and wide), "All apps" at the end.
// Start's background picture is the page's size and some (pictureExtra), and moves up by that much over the whole
// scroll (parallax): pictureShift; Tile and StartScreen draw it.
// Hold a tile to edit: tap another to select it, drag the selected one to move it, tap an empty place or Back to
// finish. Hold an empty place for Start's menu.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    property bool animate: true
    property bool editing: false
    property int selected: -1           // the selected tile's place in tiles.json
    property bool dragging: false
    readonly property int cols: shell.columns(width, shell.moreTiles ? 1 : 0)
    readonly property real margin: 10
    readonly property real gap: 5
    readonly property real cell: Math.max(10, (width - 2 * margin - (cols - 1) * gap) / cols)
    readonly property var items: tiles.layout(cols, tiles.revision)
    readonly property int rows: {
        var r = 0
        for (var i = 0; i < items.length; i++)
            r = Math.max(r, items[i].row + items[i].h)
        return r
    }
    readonly property real pictureExtra: Math.round(height * 0.15)
    readonly property real pictureShift: {
        var range = flick.contentHeight - flick.height
        return range > 0 ? pictureExtra * Math.max(0, Math.min(1, flick.contentY / range)) : 0
    }
    signal launch(string appId)
    signal openApps()
    signal menu(real atY)

    function leaveEdit() {
        editing = false
        selected = -1
    }
    function editAt(n) {
        if (n >= 0 && n < items.length) {
            editing = true
            selected = items[n].index
        }
    }
    function resizeSelected() {
        if (selected >= 0)
            tiles.resize(selected)
    }
    // A change of the tiles makes every tile anew: changes asked from inside a tile wait until its handler is done.
    function later(f) { Qt.callLater(f) }
    function scrollTo(y) {
        scroll.stop()
        scroll.to = Math.max(0, Math.min(y, flick.contentHeight - flick.height))
        scroll.start()
    }
    function toTop() { scrollTo(0) }
    function toEnd() { scrollTo(flick.contentHeight) }

    // A dragged tile lands on the place of the tile under its middle (it takes that tile's turn in the order), or
    // at the end below the last row.
    function dropTile(from, cx, cy, t) {
        var col = Math.floor((cx - margin + gap / 2) / (cell + gap))
        var row = Math.floor((cy + gap / 2) / (cell + gap))
        var target = -1
        for (var i = 0; i < items.length; i++) {
            var it = items[i]
            if (col >= it.col && col < it.col + it.w && row >= it.row && row < it.row + it.h) {
                target = it.index
                break
            }
        }
        if (target < 0 && row >= rows && items.length > 0)
            target = items[items.length - 1].index
        if (target >= 0 && target !== from) {
            selected = target
            later(function () { tiles.move(from, target) })
        } else {
            t.home()
        }
    }

    NumberAnimation {
        id: scroll
        target: flick
        property: "contentY"
        duration: 300
        easing.type: Easing.OutCubic
    }

    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width
        contentHeight: grid.y + grid.height + allApps.height + 40
        flickableDirection: Flickable.VerticalFlick
        interactive: !page.dragging

        MouseArea {
            id: bg
            width: flick.contentWidth
            height: Math.max(flick.contentHeight, flick.height)
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            property real heldAt: 0
            function hold(mouse) {
                var t = Date.now()
                if (t - heldAt < 800)
                    return
                heldAt = t
                page.leaveEdit()
                page.menu(bg.mapToItem(null, mouse.x, mouse.y).y)
            }
            onClicked: function (mouse) {
                if (mouse.button === Qt.RightButton)
                    hold(mouse)
                else
                    page.leaveEdit()
            }
            onPressAndHold: function (mouse) { hold(mouse) }
        }

        Item {
            id: grid
            y: page.margin
            width: page.width
            height: Math.max(0, page.rows * (page.cell + page.gap) - page.gap)

            Repeater {
                model: page.items
                delegate: Tile {
                    id: t
                    info: modelData
                    pictureTop: flick.contentY - page.pictureShift - grid.y
                    pictureW: page.width
                    pictureH: page.height + page.pictureExtra
                    cell: page.cell
                    gap: page.gap
                    margin: page.margin
                    animate: page.animate && !page.editing
                    editing: page.editing
                    selected: page.editing && page.selected === modelData.index
                    onTapped: {
                        if (page.editing)
                            page.selected = modelData.index
                        else
                            page.launch(modelData.id)
                    }
                    onHeld: {
                        page.editing = true
                        page.selected = modelData.index
                    }
                    onUnpin: {
                        var i = modelData.index
                        page.selected = -1
                        page.later(function () { tiles.unpin(i) })
                    }
                    onResize: {
                        var i = modelData.index
                        page.later(function () { tiles.resize(i) })
                    }
                    onDraggingChanged: page.dragging = dragging
                    onDropped: page.dropTile(modelData.index, cx, cy, t)
                }
            }
        }

        TapArea {
            id: allApps
            visible: !page.editing
            y: grid.y + grid.height + 16
            x: page.width - width - page.margin
            width: allRow.width + 16
            height: 36
            onTapped: page.openApps()
            Row {
                id: allRow
                anchors.centerIn: parent
                spacing: 6
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: "All apps"
                    color: Universal.foreground
                    font.pixelSize: 15
                }
                Glyph {
                    anchors.verticalCenter: parent.verticalCenter
                    size: 16
                    name: "go-next,arrow-right"
                }
            }
        }
    }

    Text {
        visible: page.items.length === 0
        anchors.centerIn: parent
        width: parent.width - 40
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        text: "Nothing is pinned to Start. Hold an app in All apps to pin it."
        color: Universal.baseMediumColor
        font.pixelSize: 15
    }
}
