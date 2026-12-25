// Slide Show (PowerPoint Mobile's slideshowcontrol): the slides on black, turned to fill the screen while the phone is
// upright (the shell keeps portrait); a swipe or a tap goes forward (a swipe back, or a tap at the left edge, goes
// back); "Slide 2 of 5" shows for a moment; after the last, "End of slide show. Swipe forward to exit."
import QtQuick 2.15

Rectangle {
    id: show
    color: "#000000"
    visible: false
    property int at: 0
    readonly property var slides: deck.slides
    readonly property bool upright: height > width
    readonly property bool ended: at >= slides.length

    function start(i) {
        at = Math.max(0, Math.min(slides.length - 1, i))
        visible = true
        hint.flash()
    }
    function stop() { visible = false }
    function next() {
        if (ended) {
            stop()
            return
        }
        at += 1
        if (!ended)
            hint.flash()
    }
    function prev() {
        if (at > 0) {
            at -= 1
            hint.flash()
        }
    }

    Item {
        id: turned
        anchors.centerIn: parent
        width: show.upright ? show.height : show.width
        height: show.upright ? show.width : show.height
        rotation: show.upright ? 90 : 0
        SlideView {
            anchors.centerIn: parent
            visible: !show.ended
            width: Math.min(turned.width, turned.height * deck.aspect)
            slide: show.ended ? null : show.slides[show.at]
        }
        Text {
            visible: show.ended
            anchors.centerIn: parent
            text: "End of slide show. Swipe forward to exit."
            color: "#ffffff"
            font.pixelSize: 15
        }
        Rectangle {
            id: hint
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 16
            anchors.horizontalCenter: parent.horizontalCenter
            width: hintText.implicitWidth + 24
            height: 30
            color: "#cc000000"
            opacity: 0
            function flash() {
                fade.stop()
                opacity = 1
                fade.start()
            }
            Text {
                id: hintText
                anchors.centerIn: parent
                text: "Slide " + (show.at + 1) + " of " + show.slides.length
                color: "#ffffff"
                font.pixelSize: 13
            }
            SequentialAnimation {
                id: fade
                PauseAnimation { duration: 1500 }
                NumberAnimation { target: hint; property: "opacity"; to: 0; duration: 300 }
            }
        }
        MouseArea {
            anchors.fill: parent
            property real x0: 0
            onPressed: function (mouse) { x0 = mouse.x }
            onReleased: function (mouse) {
                var dx = mouse.x - x0
                if (dx < -40)
                    show.next()
                else if (dx > 40)
                    show.prev()
                else if (mouse.x < width * 0.2)
                    show.prev()
                else
                    show.next()
            }
        }
    }
}
