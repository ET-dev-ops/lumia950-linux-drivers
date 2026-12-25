// The presentation page (PowerPoint Mobile's edit view): the slide on a grey ground, "Slide 1 of 5", and the
// thumbnail strip with Add slide (+) at its end. A double tap on a text edits it ("Double tap to add title" on an
// empty placeholder). The ribbon's Home tab: New Slide, Delete Slide, Move Earlier, Move Later; Slide Show: From
// Beginning, From Current Slide.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: ed
    property alias palette: pal
    property int current: 0
    readonly property var slides: deck.slides
    readonly property var barButtons: [
        {"icon": "view-presentation,media-playback-start", "text": "Slide Show",
         "act": function () { win.startShow(ed.current) }}]
    readonly property var menuItems: []
    property string editId: ""

    function back() {
        if (pal.shown) {
            pal.shown = false
            return true
        }
        return false
    }
    function togglePalette() { pal.shown = !pal.shown }
    function go(i) {
        current = Math.max(0, Math.min(slides.length - 1, i))
        strip.positionViewAtIndex(current, ListView.Contain)
    }
    function edit(shapeId, text) {
        editId = shapeId
        editText.text = text
        editDialog.open()
    }
    function testStep(step) {
        switch (step) {
        case "slide": go(1); break
        case "edit":
            var sh = slides[current].shapes
            for (var i = 0; i < sh.length; i++)
                if (sh[i].kind === "text" && sh[i].id !== "") {
                    edit(sh[i].id, sh[i].text)
                    break
                }
            break
        case "added":
            editDialog.close()
            go(deck.addSlide(current))
            break
        }
    }
    onSlidesChanged: if (current >= slides.length) current = Math.max(0, slides.length - 1)

    Rectangle {
        anchors.fill: parent
        color: "#e6e6e6"
    }
    Flickable {
        id: stage
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: strip.top
        contentHeight: big.height + 56
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        SlideView {
            id: big
            x: 12
            y: 16
            width: ed.width - 24
            slide: ed.slides.length ? ed.slides[ed.current] : null
            editable: true
            onEditShape: function (shapeId, text, ph) { ed.edit(shapeId, text) }
        }
        Rectangle {                                         // its shadow edge
            x: big.x
            y: big.y + big.height
            width: big.width
            height: 2
            color: "#c8c8c8"
        }
        Text {
            anchors.top: big.bottom
            anchors.topMargin: 12
            anchors.horizontalCenter: big.horizontalCenter
            text: "Slide " + (ed.current + 1) + " of " + ed.slides.length
            color: "#555555"
            font.pixelSize: 13
        }
    }

    ListView {                                              // the thumbnail strip
        id: strip
        anchors.bottom: pal.top
        anchors.left: parent.left
        anchors.right: parent.right
        height: 96
        orientation: ListView.Horizontal
        spacing: 10
        leftMargin: 12
        rightMargin: 12
        clip: true
        model: ed.slides
        delegate: Item {
            width: 112
            height: 96
            Text {
                y: 4
                text: index + 1
                color: "#555555"
                font.pixelSize: 12
            }
            Rectangle {
                x: 12
                y: 8
                width: 100
                height: thumb.height + 4
                color: index === ed.current ? Universal.accent : "#c8c8c8"
                SlideView {
                    id: thumb
                    x: 2
                    y: 2
                    width: 96
                    slide: modelData
                }
            }
            TapArea { anchors.fill: parent; wash: false; onTapped: ed.go(index) }
        }
        footer: Item {
            width: 76
            height: 96
            Rectangle {
                x: 10
                y: 8
                width: 60
                height: 56
                color: "transparent"
                border.color: "#a0a0a0"
                Glyph {
                    anchors.centerIn: parent
                    size: 24
                    name: "list-add"
                    color: "#333333"
                }
            }
            TapArea { anchors.fill: parent; onTapped: ed.go(deck.addSlide(ed.current)) }
        }
    }

    Palette {
        id: pal
        titles: ["Home", "Slide Show"]
        Command { visible: pal.tab === 0; icon: "list-add"; text: "New Slide"
                  onClicked: ed.go(deck.addSlide(ed.current)) }
        Command { visible: pal.tab === 0; icon: "edit-delete"; text: "Delete Slide"; enabled: ed.slides.length > 1
                  onClicked: { deck.removeSlide(ed.current); ed.go(ed.current) } }
        Command { visible: pal.tab === 0; icon: "go-previous,go-up"; text: "Move Earlier"; enabled: ed.current > 0
                  onClicked: { deck.moveSlide(ed.current, ed.current - 1); ed.go(ed.current - 1) } }
        Command { visible: pal.tab === 0; icon: "go-next,go-down"; text: "Move Later"
                  enabled: ed.current < ed.slides.length - 1
                  onClicked: { deck.moveSlide(ed.current, ed.current + 1); ed.go(ed.current + 1) } }
        Command { visible: pal.tab === 1; icon: "media-playback-start"; text: "From Beginning"
                  onClicked: { pal.shown = false; win.startShow(0) } }
        Command { visible: pal.tab === 1; icon: "media-skip-forward,media-playback-start"; text: "From Current Slide"
                  onClicked: { pal.shown = false; win.startShow(ed.current) } }
    }

    Dialog {
        id: editDialog
        modal: true
        x: 12
        y: 24
        width: ed.width - 24
        title: "Edit text"
        contentHeight: 160          // the dialog's own size; a ScrollView's set height alone ran under OK / Cancel
        ScrollView {
            anchors.fill: parent
            TextArea {
                id: editText
                wrapMode: TextEdit.Wrap
                selectByMouse: true
                color: "#000000"
            }
        }
        standardButtons: Dialog.Ok | Dialog.Cancel
        onAccepted: deck.setText(ed.current, ed.editId, editText.text)
    }
}
