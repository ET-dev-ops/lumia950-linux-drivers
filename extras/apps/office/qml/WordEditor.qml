// The document page (Word Mobile's editing view, in its Reflow / "Mobile View" form: the text wraps to the
// screen). The ribbon's Home tab: font size, Bold / Italic / Underline, font colour, Bullets, Numbering, indents,
// the alignments and the Styles; View: the word count. A picture, table or other part this app does not edit is
// a grey line ("[table] ...") and is written back as it was.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: ed
    property alias palette: pal
    property alias area: area
    readonly property var fmt: word.format
    readonly property int selStart: area.selectionStart
    readonly property int selEnd: area.selectionEnd
    readonly property var barButtons: [
        {"icon": "edit-undo", "text": "Undo", "act": function () { area.undo() }},
        {"icon": "edit-redo", "text": "Redo", "act": function () { area.redo() }}]
    readonly property var menuItems: []

    function back() {
        if (pal.shown) {
            pal.shown = false
            return true
        }
        return false
    }
    function togglePalette() { pal.shown = !pal.shown }
    function testStep(step) {
        switch (step) {
        case "bold": area.select(0, 4); word.toggle("b", 0, 4); break
        case "ribbon": pal.tab = 0; pal.shown = true; break
        case "heading": area.cursorPosition = 0; word.setHeading(2, 0, 0); break
        }
    }

    Flickable {
        id: flick
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: pal.top
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        TextArea.flickable: TextArea {
            id: area
            textFormat: TextEdit.RichText
            wrapMode: TextEdit.Wrap
            persistentSelection: true
            selectByMouse: true
            color: "#000000"
            selectionColor: Universal.accent
            leftPadding: 16
            rightPadding: 16
            topPadding: 16
            bottomPadding: 48
            background: null
            Component.onCompleted: word.attach(area.textDocument)
            onCursorPositionChanged: word.read_format(cursorPosition)
        }
        ScrollIndicator.vertical: ScrollIndicator { }
    }

    Palette {
        id: pal
        titles: ["Home", "View"]
        Row {                                            // Font Size: smaller, the size, larger
            visible: pal.tab === 0
            x: 4
            height: 44
            Command {
                square: true
                icon: "format-font-size-less,zoom-out"
                onClicked: word.setSize(Math.max(6, Math.round(ed.fmt.size || 11) - 1), ed.selStart, ed.selEnd)
            }
            Text {
                width: 56
                height: 44
                verticalAlignment: Text.AlignVCenter
                horizontalAlignment: Text.AlignHCenter
                text: Math.round(ed.fmt.size || 11)
                color: "#000000"
                font.pixelSize: 17
            }
            Command {
                square: true
                icon: "format-font-size-more,zoom-in"
                onClicked: word.setSize(Math.min(72, Math.round(ed.fmt.size || 11) + 1), ed.selStart, ed.selEnd)
            }
            Item { width: 12; height: 1 }
            Command { square: true; letter: "B"; checked: !!ed.fmt.b; onClicked: word.toggle("b", ed.selStart, ed.selEnd) }
            Command { square: true; letter: "I"; checked: !!ed.fmt.i; onClicked: word.toggle("i", ed.selStart, ed.selEnd) }
            Command { square: true; letter: "U"; checked: !!ed.fmt.u; onClicked: word.toggle("u", ed.selStart, ed.selEnd) }
        }
        Row {                                            // Font Color
            visible: pal.tab === 0
            x: 12
            height: 44
            spacing: 8
            Text {
                height: 44
                verticalAlignment: Text.AlignVCenter
                text: "Font Color"
                color: "#000000"
                font.pixelSize: 15
            }
            Repeater {
                model: ["#000000", "#C00000", "#ED7D31", "#00B050", "#0070C0", "#7030A0"]
                delegate: Rectangle {
                    y: 9
                    width: 26
                    height: 26
                    color: modelData
                    border.width: (ed.fmt.color || "").toUpperCase() === modelData.toUpperCase() ? 3 : 0
                    border.color: "#ffffff"
                    TapArea { anchors.fill: parent; anchors.margins: -4; onTapped: word.setColor(modelData, ed.selStart, ed.selEnd) }
                }
            }
        }
        Row {                                            // lists and indents
            visible: pal.tab === 0
            x: 4
            Command { square: true; icon: "format-list-unordered"; checked: ed.fmt.list === "bullet"
                      onClicked: word.toggleList("bullet", ed.selStart, ed.selEnd) }
            Command { square: true; icon: "format-list-ordered"; checked: ed.fmt.list === "number"
                      onClicked: word.toggleList("number", ed.selStart, ed.selEnd) }
            Command { square: true; icon: "format-indent-less"; enabled: !!ed.fmt.list
                      onClicked: word.indent(-1, ed.selStart, ed.selEnd) }
            Command { square: true; icon: "format-indent-more"; enabled: !!ed.fmt.list
                      onClicked: word.indent(1, ed.selStart, ed.selEnd) }
        }
        Row {                                            // the alignments
            visible: pal.tab === 0
            x: 4
            Repeater {
                model: [["left", "format-justify-left"], ["center", "format-justify-center"],
                        ["right", "format-justify-right"], ["justify", "format-justify-fill"]]
                delegate: Command {
                    square: true
                    icon: modelData[1]
                    checked: ed.fmt.align === modelData[0]
                    onClicked: word.setAlign(modelData[0], ed.selStart, ed.selEnd)
                }
            }
        }
        Text {
            visible: pal.tab === 0
            x: 12
            height: 36
            verticalAlignment: Text.AlignBottom
            text: "Styles"
            color: "#767676"
            font.pixelSize: 13
        }
        Repeater {
            model: [[0, "Normal", 15], [1, "Heading 1", 20], [2, "Heading 2", 17], [3, "Heading 3", 15]]
            delegate: Command {
                visible: pal.tab === 0
                text: modelData[1]
                textSize: modelData[2]
                textBold: modelData[0] > 0
                checked: (ed.fmt.heading || 0) === modelData[0]
                onClicked: word.setHeading(modelData[0], ed.selStart, ed.selEnd)
            }
        }
        Item {                                           // View: the word count
            visible: pal.tab === 1
            width: parent.width
            height: 56
            Text {
                x: 12
                anchors.verticalCenter: parent.verticalCenter
                text: "Words  " + word.words
                color: "#000000"
                font.pixelSize: 17
            }
        }
    }
}
