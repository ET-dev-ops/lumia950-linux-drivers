// lumia-photos: the window (see lumia-photos for what was taken from Windows 10 Mobile's Photos). The app is dark
// whatever the desktop's theme (its App.xaml asks for Dark): black, white text, a dark grey strip (#1F1F1F) with
// COLLECTION, ALBUMS and FOLDERS in 15 px bold capitals, the selected one white, the others grey.
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

ApplicationWindow {
    id: win
    title: "Photos"
    width: 360
    height: 640
    visible: true
    color: "#000000"
    font.family: "Noto Sans"
    Universal.theme: Universal.Dark
    Universal.accent: lumia.accent

    property bool selecting: false
    property string folderPath: ""
    property string folderName: ""
    property string pendingFile: startFile
    property var toDelete: []

    function back() {
        if (slides.visible) {
            slides.stop()
            return
        }
        if (confirm.visible) {
            confirm.close()
            return
        }
        if (viewer.back())
            return
        if (jump.visible) {
            jump.visible = false
            return
        }
        if (bar.open) {
            bar.open = false
            return
        }
        if (selecting) {
            endSelect()
            return
        }
        if (folderPath !== "") {
            folderPath = ""
            return
        }
        if (pages.currentIndex !== 0)
            pages.currentIndex = 0
    }
    function endSelect() {
        selecting = false
        collection.clearChoice()
        folder.clearChoice()
    }
    function currentRows() { return folderPath !== "" ? folder : collection }
    function askDelete(list) {
        toDelete = list
        if (list.length > 0)
            confirm.open()
    }
    function toast(text) {
        toastText.text = text
        toastBox.visible = true
        toastTimer.restart()
    }
    function openPending() {
        if (pendingFile === "")
            return
        var i = photos.indexOf(pendingFile)
        if (i >= 0) {
            pendingFile = ""
            viewer.openAt(i)
        }
    }

    Connections {
        target: photos
        function onChanged() {
            collection.model = photos.rows(win.width)
            if (win.folderPath !== "")
                folder.model = photos.folderRows(win.width, win.folderPath)
            win.openPending()
        }
        function onMessage(text) { win.toast(text) }
        function onOpenPath(path) {
            win.pendingFile = path
            win.openPending()
        }
    }
    onWidthChanged: {
        collection.model = photos.rows(width)
        if (folderPath !== "")
            folder.model = photos.folderRows(width, folderPath)
    }
    onFolderPathChanged: folder.model = folderPath !== "" ? photos.folderRows(width, folderPath) : []
    Component.onCompleted: {
        collection.model = photos.rows(width)
        openPending()
    }

    Item {
        anchors.fill: parent
        focus: true
        Keys.onEscapePressed: win.back()
        Keys.onBackPressed: win.back()

        Rectangle {                                     // the pivot's header strip
            id: strip
            width: parent.width
            height: 48
            color: "#1f1f1f"
            visible: win.folderPath === ""
            Row {
                x: 12
                height: parent.height
                spacing: 20
                Repeater {
                    model: ["COLLECTION", "ALBUMS", "FOLDERS"]
                    delegate: Text {
                        height: strip.height
                        verticalAlignment: Text.AlignVCenter
                        text: modelData
                        color: index === pages.currentIndex ? "#ffffff" : "#99ffffff"
                        font.pixelSize: 15
                        font.bold: true
                        font.letterSpacing: 1.1
                        TapArea { anchors.fill: parent; anchors.margins: -6; wash: false
                                  onTapped: pages.currentIndex = index }
                    }
                }
            }
        }
        SwipeView {
            id: pages
            anchors.top: strip.bottom
            anchors.bottom: bar.top
            width: parent.width
            visible: win.folderPath === ""
            interactive: !win.selecting
            onCurrentIndexChanged: if (currentIndex !== 0) win.endSelect()
            PhotoRows {
                id: collection
                selecting: win.selecting
                emptyTitle: photos.busy ? "" : "Snap a few photos"
                emptyText: "They'll show up here as soon as you take them."
                onOpen: function (i) { viewer.openAt(i) }
                onMonthTapped: jump.visible = true
            }
            AlbumsView {
                onOpen: function (path, name) { win.folderName = name; win.folderPath = path }
            }
            FoldersView {
                onOpen: function (path, name) { win.folderName = name; win.folderPath = path }
            }
        }

        Rectangle {                                     // a folder's (or album's) own page
            id: folderHead
            visible: win.folderPath !== ""
            width: parent.width
            height: 48
            color: "#1f1f1f"
            Text {
                x: 12
                width: parent.width - 24
                height: parent.height
                verticalAlignment: Text.AlignVCenter
                text: win.folderName.toUpperCase()
                color: "#ffffff"
                font.pixelSize: 15
                font.bold: true
                font.letterSpacing: 1.1
                elide: Text.ElideRight
            }
        }
        PhotoRows {
            id: folder
            visible: win.folderPath !== ""
            anchors.top: folderHead.bottom
            anchors.topMargin: 8
            anchors.bottom: bar.top
            width: parent.width
            selecting: win.selecting
            onOpen: function (i) { viewer.openAt(i) }
        }

        Rectangle {                                     // the months to jump to (the zoomed-out list)
            id: jump
            visible: false
            anchors.fill: parent
            color: "#171717"
            z: 20
            ListView {
                anchors.fill: parent
                anchors.topMargin: 8
                model: jump.visible ? photos.months : []
                delegate: Item {
                    width: parent ? parent.width : 0
                    height: 56
                    Text {
                        x: 11
                        y: 8
                        height: 48
                        verticalAlignment: Text.AlignVCenter
                        text: modelData
                        color: "#ffffff"
                        font.pixelSize: 20
                    }
                    TapArea {
                        anchors.fill: parent
                        onTapped: {
                            var r = collection.rowOfMonth(modelData)
                            jump.visible = false
                            if (r >= 0)
                                collection.positionViewAtIndex(r, ListView.Beginning)
                        }
                    }
                }
            }
        }

        AppBar {
            id: bar
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            background: "#1f1f1f"
            visible: !viewer.visible
            more: !win.selecting
            menu: [{"text": "Slide show", "act": function () { slides.start(0) }},
                   {"text": "Refresh", "act": function () { photos.refresh() }}]
            leftContent: Text {
                visible: win.selecting
                x: 12
                height: 48
                verticalAlignment: Text.AlignVCenter
                text: {
                    var n = win.currentRows().chosenCount
                    return n === 0 ? "No item selected" : n === 1 ? "1 item selected" : n + " items selected"
                }
                color: "#99ffffff"
                font.pixelSize: 15
            }
            AppBarButton {
                visible: !win.selecting && (pages.currentIndex === 0 || win.folderPath !== "")
                icon: "edit-select-all,checkbox"
                text: "Select"
                onClicked: win.selecting = true
            }
            AppBarButton {
                visible: !win.selecting
                icon: "view-refresh"
                text: "Refresh"
                onClicked: photos.refresh()
            }
            AppBarButton {
                visible: win.selecting
                icon: "edit-delete,delete"
                text: "Delete"
                enabled: win.currentRows().chosenCount > 0
                onClicked: win.askDelete(win.currentRows().chosenList())
            }
            AppBarButton {
                visible: win.selecting
                icon: "dialog-cancel,window-close"
                text: "Cancel"
                onClicked: win.endSelect()
            }
        }

        Viewer {
            id: viewer
            anchors.fill: parent
            z: 30
            onDeleteAsked: function (i) { win.askDelete([i]) }
            onSlideshow: function (i) { slides.start(i) }
        }
        Slideshow {
            id: slides
            anchors.fill: parent
            z: 40
        }
    }

    Dialog {
        id: confirm
        modal: true
        x: 12
        y: (win.height - height) / 2
        width: win.width - 24
        title: win.toDelete.length > 1 ? "These items will be deleted." : "This item will be deleted."
        Text {
            width: parent.width
            wrapMode: Text.Wrap
            text: "They go to the wastebasket, where Dolphin can put them back."
            color: "#ffffff"
            font.pixelSize: 15
        }
        footer: DialogButtonBox {
            Button {
                text: "Delete"
                DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            }
            Button {
                text: "Cancel"
                DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            }
        }
        onAccepted: {
            var wasViewer = viewer.visible
            var at = viewer.index
            photos.remove(win.toDelete)
            win.endSelect()
            if (wasViewer) {
                if (photos.count === 0)
                    viewer.close()
                else
                    viewer.openAt(Math.min(at, photos.count - 1))
            }
        }
    }

    Rectangle {
        id: toastBox
        visible: false
        z: 90
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 56
        anchors.horizontalCenter: parent.horizontalCenter
        width: toastText.implicitWidth + 32
        height: 36
        color: "#2b2b2b"
        Text {
            id: toastText
            anchors.centerIn: parent
            color: "#ffffff"
            font.pixelSize: 15
        }
        Timer {
            id: toastTimer
            interval: 2500
            onTriggered: toastBox.visible = false
        }
    }

    // test run (lumia_apps.TestRun): one page per step, on made-up pictures in a temporary folder
    function testStep(step) {
        switch (step) {
        case "collection": pages.currentIndex = 0; collection.model = photos.rows(width); break
        case "months": jump.visible = true; break
        case "select": jump.visible = false; selecting = true; collection.toggle(1); break
        case "albums": endSelect(); pages.currentIndex = 1; break
        case "folders": pages.currentIndex = 2; break
        case "viewer": pages.currentIndex = 0; viewer.openAt(0); viewer.chrome = false; break
        case "bar": viewer.chrome = true; viewer.bar.open = true; break
        case "info": viewer.showInfo(); break
        case "zoom": viewer.infoShown = false; viewer.zoomCurrent(2.5); break
        case "slideshow": viewer.zoomCurrent(1); slides.start(viewer.index); break
        case "back": slides.stop(); viewer.close(); break
        }
        return step
    }
}
