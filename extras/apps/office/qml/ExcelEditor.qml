// The workbook page (Excel Mobile's editing view): the formula bar (Insert Function "fx", the cell's name, its
// entry, and Cancel / Enter while typing), the grid with its column letters and row numbers, and the sheet tabs at
// the bottom with Add Sheet (+); a long press on a tab renames it. The ribbon's Home tab: AutoSum (Sum, Average,
// Count Numbers, Max, Min) and Clear; Formulas: a function to start the entry with.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: ed
    property alias palette: pal
    readonly property int cellW: 72
    readonly property int cellH: 26
    readonly property int headW: 36
    readonly property var barButtons: []
    readonly property var menuItems: []
    property int renaming: -1

    function back() {
        if (pal.shown) {
            pal.shown = false
            return true
        }
        if (entry.activeFocus) {
            cancel()
            return true
        }
        return false
    }
    function togglePalette() { pal.shown = !pal.shown }
    function colName(c) {
        var s = ""
        c += 1
        while (c > 0) {
            var m = (c - 1) % 26
            s = String.fromCharCode(65 + m) + s
            c = Math.floor((c - 1) / 26)
        }
        return s
    }
    function commitEntry() {
        if (entry.text !== excel.entry)
            excel.commit(entry.text)
    }
    function enter() {                       // Enter: keep the entry and go down a cell
        commitEntry()
        entry.focus = false
        pick(excel.row + 1, excel.column)
    }
    function cancel() {
        entry.text = excel.entry
        entry.focus = false
    }
    function pick(r, c) {
        if (entry.activeFocus)
            commitEntry()
        excel.select(r, c)
        var x = c * cellW, y = r * cellH
        if (x < table.contentX)
            table.contentX = x
        else if (x + cellW > table.contentX + table.width)
            table.contentX = x + cellW - table.width
        if (y < table.contentY)
            table.contentY = y
        else if (y + cellH > table.contentY + table.height)
            table.contentY = y + cellH - table.height
    }
    function startFunction(fn) {
        pal.shown = false
        entry.text = "=" + fn + "("
        entry.forceActiveFocus()
        entry.cursorPosition = entry.text.length
    }
    function testStep(step) {
        switch (step) {
        case "cell": pick(4, 1); break
        case "typed": entry.text = "12.5"; enter(); break
        case "ribbon": pal.tab = 0; pal.shown = true; break
        case "sheet2": pal.shown = false; excel.addSheet(); break
        }
    }

    Connections {
        target: excel
        function onCellChanged() { if (!entry.activeFocus) entry.text = excel.entry }
    }

    Rectangle {                                       // the formula bar
        id: fbar
        width: parent.width
        height: 44
        color: "#ffffff"
        z: 5
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: "#d4d4d4" }
        Text {
            id: fx
            x: 0
            width: 40
            height: 44
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            text: "fx"
            color: "#333333"
            font.pixelSize: 17
            font.italic: true
            TapArea { anchors.fill: parent; onTapped: { pal.tab = 1; pal.shown = true } }
        }
        Text {
            id: nameBox
            anchors.left: fx.right
            width: 44
            height: 44
            verticalAlignment: Text.AlignVCenter
            text: excel.cellName
            color: "#767676"
            font.pixelSize: 13
        }
        TextField {
            id: entry
            anchors.left: nameBox.right
            anchors.right: entry.activeFocus ? cancelBox.left : parent.right
            anchors.rightMargin: 4
            anchors.verticalCenter: parent.verticalCenter
            height: 36
            font.pixelSize: 15
            color: "#000000"
            placeholderText: ""
            background: Rectangle { color: "transparent" }
            text: excel.entry
            onAccepted: ed.enter()
        }
        Text {
            id: cancelBox
            visible: entry.activeFocus
            anchors.right: enterBox.left
            width: 40
            height: 44
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            text: "\u2715"
            color: "#a4262c"
            font.pixelSize: 18
            TapArea { anchors.fill: parent; onTapped: ed.cancel() }
        }
        Text {
            id: enterBox
            visible: entry.activeFocus
            anchors.right: parent.right
            width: 40
            height: 44
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            text: "\u2713"
            color: Universal.accent
            font.pixelSize: 20
            TapArea { anchors.fill: parent; onTapped: ed.enter() }
        }
    }

    Rectangle {                                       // the corner and the column letters
        id: colHead
        anchors.top: fbar.bottom
        width: parent.width
        height: 24
        color: "#f3f3f3"
        clip: true
        Row {
            x: ed.headW - table.contentX
            Repeater {
                model: table.columns
                delegate: Text {
                    width: ed.cellW
                    height: 24
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    text: ed.colName(index)
                    color: index === excel.column ? Universal.accent : "#555555"
                    font.pixelSize: 13
                    font.bold: index === excel.column
                }
            }
        }
        Rectangle { width: ed.headW; height: 24; color: "#e6e6e6" }
    }
    Rectangle {                                       // the row numbers
        anchors.top: colHead.bottom
        anchors.bottom: tabs.top
        width: ed.headW
        color: "#f3f3f3"
        clip: true
        Column {
            y: -table.contentY
            Repeater {
                model: table.rows
                delegate: Text {
                    width: ed.headW
                    height: ed.cellH
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    text: index + 1
                    color: index === excel.row ? Universal.accent : "#555555"
                    font.pixelSize: 13
                    font.bold: index === excel.row
                }
            }
        }
    }
    TableView {
        id: table
        anchors.top: colHead.bottom
        anchors.left: parent.left
        anchors.leftMargin: ed.headW
        anchors.right: parent.right
        anchors.bottom: tabs.top
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        model: excel.model
        columnWidthProvider: function (c) { return ed.cellW }
        rowHeightProvider: function (r) { return ed.cellH }
        delegate: Rectangle {
            implicitWidth: ed.cellW
            implicitHeight: ed.cellH
            color: "#ffffff"
            Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: "#e1e1e1" }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: "#e1e1e1" }
            Text {
                anchors.fill: parent
                anchors.leftMargin: 3
                anchors.rightMargin: 4
                verticalAlignment: Text.AlignVCenter
                horizontalAlignment: model.error ? Text.AlignHCenter : model.numeric ? Text.AlignRight : Text.AlignLeft
                text: model.display === undefined || model.display === null ? "" : model.display
                color: "#000000"
                font.pixelSize: 13
                elide: model.numeric ? Text.ElideNone : Text.ElideRight
                clip: true
            }
            TapArea {
                anchors.fill: parent
                wash: false
                onTapped: ed.pick(row, column)
                onDoubleClicked: {
                    ed.pick(row, column)
                    entry.forceActiveFocus()
                }
            }
        }
        Rectangle {                                   // the chosen cell
            parent: table.contentItem
            x: excel.column * ed.cellW - 1
            y: excel.row * ed.cellH - 1
            width: ed.cellW + 1
            height: ed.cellH + 1
            z: 10
            color: "transparent"
            border.width: 2
            border.color: Universal.accent
        }
    }

    Rectangle {                                       // the sheet tabs
        id: tabs
        anchors.bottom: pal.top
        width: parent.width
        height: 40
        color: "#f3f3f3"
        Rectangle { width: parent.width; height: 1; color: "#d4d4d4" }
        ListView {
            id: tabList
            anchors.fill: parent
            anchors.rightMargin: 44
            orientation: ListView.Horizontal
            clip: true
            model: excel.sheets
            delegate: Item {
                width: label.implicitWidth + 28
                height: 40
                Text {
                    id: label
                    anchors.centerIn: parent
                    text: modelData
                    color: index === excel.sheet ? Universal.accent : "#333333"
                    font.pixelSize: 15
                    font.bold: index === excel.sheet
                }
                Rectangle {
                    visible: index === excel.sheet
                    anchors.bottom: parent.bottom
                    width: parent.width
                    height: 3
                    color: Universal.accent
                }
                TapArea {
                    anchors.fill: parent
                    onTapped: {
                        if (entry.activeFocus)
                            ed.commitEntry()
                        excel.selectSheet(index)
                    }
                    onHeld: {
                        ed.renaming = index
                        renameField.text = modelData
                        renameDialog.open()
                    }
                }
            }
        }
        Item {                                        // Add Sheet
            anchors.right: parent.right
            width: 44
            height: 40
            Glyph {
                anchors.centerIn: parent
                size: 20
                name: "list-add"
                color: "#333333"
            }
            TapArea { anchors.fill: parent; onTapped: excel.addSheet() }
        }
    }

    Palette {
        id: pal
        titles: ["Home", "Formulas"]
        Text {
            visible: pal.tab === 0
            x: 12
            height: 32
            verticalAlignment: Text.AlignBottom
            text: "AutoSum"
            color: "#767676"
            font.pixelSize: 13
        }
        Repeater {
            model: [["SUM", "Sum"], ["AVERAGE", "Average"], ["COUNT", "Count Numbers"], ["MAX", "Max"], ["MIN", "Min"]]
            delegate: Command {
                visible: pal.tab === 0
                letter: "\u03a3"
                text: modelData[1]
                onClicked: {
                    pal.shown = false
                    excel.autoSum(modelData[0])
                }
            }
        }
        Command {
            visible: pal.tab === 0
            icon: "edit-clear,edit-delete"
            text: "Clear"
            onClicked: excel.commit("")
        }
        Repeater {
            model: ["SUM", "AVERAGE", "COUNT", "MAX", "MIN", "IF", "COUNTIF", "SUMIF", "ROUND", "CONCATENATE", "TODAY",
                    "NOW"]
            delegate: Command {
                visible: pal.tab === 1
                letter: "fx"
                text: modelData
                onClicked: ed.startFunction(modelData)
            }
        }
    }

    Dialog {
        id: renameDialog
        modal: true
        x: 12
        y: 60
        width: ed.width - 24
        title: "Rename sheet"
        TextField {
            id: renameField
            width: parent.width
            selectByMouse: true
        }
        standardButtons: Dialog.Ok | Dialog.Cancel
        onAccepted: {
            if (!excel.renameSheet(ed.renaming, renameField.text))
                win.toast("That sheet name can't be used.")
        }
    }
}
