// The picture viewer (ViewerPage: a FlipView): swipe between the pictures, pinch or double-tap to zoom, a tap shows
// and hides the bar (#1F1F1F at 49 %). The bar: Rotate, Delete, File info; "..." for Slide show, Rotate left, Set as
// lock screen, Set as Start background, Open with. File info slides up from the bottom (320 px, FileInfoView).
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Rectangle {
    id: viewer
    color: "#000000"
    visible: false
    property bool chrome: true
    property bool infoShown: false
    property var info: ({})
    property var shown: []                          // the pictures as they were when the viewer opened
    readonly property int index: list.currentIndex
    readonly property var current: index >= 0 && index < list.count ? list.model[index] : null
    property alias bar: bar
    signal deleteAsked(int index)
    signal slideshow(int index)

    function openAt(i) {
        shown = photos.items
        visible = true
        chrome = true
        infoShown = false
        list.positionViewAtIndex(i, ListView.Beginning)
        list.currentIndex = i
    }
    function rotate(right) {                        // turn the picture, then show it again where it was
        var i = index
        if (photos.rotate(i, right)) {
            shown = photos.items
            list.positionViewAtIndex(i, ListView.Beginning)
            list.currentIndex = i
        }
    }
    function close() {
        infoShown = false
        bar.open = false
        visible = false
    }
    function back() {
        if (bar.open) {
            bar.open = false
            return true
        }
        if (infoShown) {
            infoShown = false
            return true
        }
        if (visible) {
            close()
            return true
        }
        return false
    }
    function showInfo() {
        info = photos.info(index)
        infoShown = true
        bar.open = false
    }
    function zoomCurrent(z) {
        if (list.currentItem)
            list.currentItem.zoomTo(z)
    }

    ListView {
        id: list
        anchors.fill: parent
        orientation: ListView.Horizontal
        snapMode: ListView.SnapOneItem
        highlightRangeMode: ListView.StrictlyEnforceRange
        boundsBehavior: Flickable.StopAtBounds
        cacheBuffer: 0
        interactive: !(currentItem && currentItem.zoomed)
        model: viewer.visible ? viewer.shown : []
        onCurrentIndexChanged: if (viewer.infoShown) viewer.info = photos.info(currentIndex)
        delegate: Flickable {
            id: zf
            width: list.width
            height: list.height
            clip: true
            contentWidth: width
            contentHeight: height
            interactive: zoomed
            boundsBehavior: Flickable.StopAtBounds
            property real zoom: 1
            readonly property bool zoomed: zoom > 1.01
            function zoomTo(z) {                       // the same way as a pinch (resizeContent), about the middle
                resizeContent(width * z, height * z, Qt.point(contentX + width / 2, contentY + height / 2))
                zoom = z
                returnToBounds()
            }
            Image {
                width: zf.contentWidth
                height: zf.contentHeight
                visible: !modelData.video
                source: modelData.video ? "" : modelData.url
                sourceSize.width: Math.ceil(list.width * Screen.devicePixelRatio * 1.5)
                sourceSize.height: Math.ceil(list.height * Screen.devicePixelRatio * 1.5)
                fillMode: Image.PreserveAspectFit
                autoTransform: true
                asynchronous: true
                smooth: true
            }
            Column {
                visible: modelData.video
                anchors.centerIn: parent
                spacing: 12
                Glyph {
                    anchors.horizontalCenter: parent.horizontalCenter
                    size: 60
                    name: "media-playback-start"
                    color: "#ffffff"
                }
                Text {
                    text: modelData.name
                    color: "#ffffff"
                    font.pixelSize: 15
                }
            }
            PinchArea {
                width: zf.contentWidth
                height: zf.contentHeight
                property real start: 1
                onPinchStarted: start = zf.zoom
                onPinchUpdated: function (pinch) {
                    var z = Math.max(1, Math.min(6, start * pinch.scale))
                    zf.resizeContent(zf.width * z, zf.height * z, pinch.center)
                    zf.zoom = z
                }
                onPinchFinished: zf.returnToBounds()
                MouseArea {
                    anchors.fill: parent
                    onClicked: tapTimer.restart()
                    onDoubleClicked: {
                        tapTimer.stop()
                        zf.zoomTo(zf.zoomed ? 1 : 2.5)
                    }
                }
            }
            Timer {
                id: tapTimer
                interval: 260
                onTriggered: {
                    if (modelData.video)
                        photos.openWith(list.currentIndex)
                    else
                        viewer.chrome = !viewer.chrome
                }
            }
        }
    }

    AppBar {
        id: bar
        visible: viewer.chrome && !viewer.infoShown
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        background: bar.open ? "#1f1f1f" : "#7d1f1f1f"     // see-through over the photo; solid with its menu open
        menu: [{"text": "Slide show", "act": function () { viewer.slideshow(viewer.index) }},
               {"text": "Rotate left", "act": function () { viewer.rotate(false) }},
               {"text": "Set as lock screen", "act": function () { photos.setLockScreen(viewer.index) }},
               {"text": "Set as Start background", "act": function () { photos.setStartBackground(viewer.index) }},
               {"text": "Open with", "act": function () { photos.openWith(viewer.index) }}]
        AppBarButton {
            icon: "object-rotate-right,transform-rotate"
            text: "Rotate"
            enabled: viewer.current !== null && !viewer.current.video
            onClicked: viewer.rotate(true)
        }
        AppBarButton {
            icon: "edit-delete,delete"
            text: "Delete"
            onClicked: viewer.deleteAsked(viewer.index)
        }
        AppBarButton {
            icon: "documentinfo,help-about"
            text: "File info"
            onClicked: viewer.showInfo()
        }
    }

    Rectangle {                                     // File info (FileInfoView, shown at the bottom)
        id: infoPane
        anchors.left: parent.left
        anchors.right: parent.right
        height: 320
        y: viewer.infoShown ? parent.height - height : parent.height
        color: "#1f1f1f"
        Behavior on y { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
        MouseArea { anchors.fill: parent }
        Text {
            x: 12
            y: 12
            text: "File Info"
            color: "#ffffff"
            font.pixelSize: 20
        }
        Text {
            anchors.right: parent.right
            anchors.rightMargin: 12
            y: 14
            text: "Close"
            color: Universal.accent
            font.pixelSize: 15
            TapArea { anchors.fill: parent; anchors.margins: -10; onTapped: viewer.infoShown = false }
        }
        Flickable {
            x: 12
            y: 51
            width: parent.width - 24
            height: parent.height - 59
            contentHeight: infoCol.height
            clip: true
            Column {
                id: infoCol
                width: parent.width
                spacing: 12
                Repeater {
                    model: [["File name", viewer.info.name], ["Date", viewer.info.date], ["Size", viewer.info.size],
                            ["Dimensions", viewer.info.dimensions], ["Device", viewer.info.device],
                            ["File Location", viewer.info.location]]
                    delegate: Column {
                        visible: !!modelData[1]
                        width: infoCol.width
                        Text {
                            text: modelData[0]
                            color: "#99ffffff"
                            font.pixelSize: 15
                        }
                        Text {
                            width: parent.width
                            text: modelData[1] || ""
                            color: "#ffffff"
                            font.pixelSize: 15
                            wrapMode: Text.WrapAnywhere
                        }
                    }
                }
            }
        }
    }
}
