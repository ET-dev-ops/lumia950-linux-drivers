// Slide show (SlideshowView): the pictures one after another from the one shown, each for 4 s, the old one fading
// out in 0.25 s and the new one in over the next 0.25 s (its two presenters A and B). A tap ends it.
import QtQuick 2.15
import QtQuick.Window 2.15

Rectangle {
    id: show
    color: "#000000"
    visible: false
    property var pictures: []
    property int at: 0
    property bool onA: true

    function start(from) {
        pictures = photos.items.filter(function (p) { return !p.video })
        var url = from >= 0 && from < photos.items.length ? photos.items[from].url : ""
        at = Math.max(0, pictures.map(function (p) { return p.url }).indexOf(url))
        a.source = pictures.length ? pictures[at].url : ""
        b.source = ""
        a.opacity = 1
        b.opacity = 0
        onA = true
        visible = true
        timer.restart()
    }
    function stop() {
        timer.stop()
        visible = false
        a.source = ""
        b.source = ""
    }
    function step() {
        if (pictures.length < 2)
            return
        at = (at + 1) % pictures.length
        var next = onA ? b : a
        next.source = pictures[at].url
        fade.from = onA ? a : b
        fade.to = next
        fade.restart()
        onA = !onA
    }

    Image {
        id: a
        anchors.fill: parent
        fillMode: Image.PreserveAspectFit
        autoTransform: true
        asynchronous: true
        sourceSize.width: Math.ceil(width * Screen.devicePixelRatio)
        sourceSize.height: Math.ceil(height * Screen.devicePixelRatio)
    }
    Image {
        id: b
        anchors.fill: parent
        fillMode: Image.PreserveAspectFit
        autoTransform: true
        asynchronous: true
        opacity: 0
        sourceSize.width: Math.ceil(width * Screen.devicePixelRatio)
        sourceSize.height: Math.ceil(height * Screen.devicePixelRatio)
    }
    SequentialAnimation {
        id: fade
        property Item from
        property Item to
        NumberAnimation { target: fade.from; property: "opacity"; to: 0; duration: 250 }
        NumberAnimation { target: fade.to; property: "opacity"; to: 1; duration: 250 }
    }
    Timer {
        id: timer
        interval: 4000
        repeat: true
        onTriggered: show.step()
    }
    MouseArea {
        anchors.fill: parent
        onClicked: show.stop()
    }
}
