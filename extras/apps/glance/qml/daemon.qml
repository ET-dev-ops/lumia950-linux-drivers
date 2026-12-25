// The background glance's window (lumia-glance without --settings): over everything, override-redirect so no
// panel, popup or keyboard is drawn above it and no app loses its focus; shown while glance.showing. A double tap
// wakes the phone (the setting "Double-tap to wake"); a single tap does nothing.
import QtQuick 2.15
import QtQuick.Window 2.15

Window {
    id: w
    title: "Glance screen"
    flags: Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.X11BypassWindowManagerHint
           | Qt.WindowDoesNotAcceptFocus
    color: "black"
    x: 0
    y: 0
    width: Screen.width
    height: Screen.height
    visible: glance.showing

    GlanceView {
        anchors.fill: parent
        running: w.visible
    }
    TapHandler {
        id: taps
        property real last: 0
        property point at: Qt.point(0, 0)
        onTapped: {
            var p = taps.point.position
            var t = Date.now()
            if (glance.settings.doubleTap && t - last < 500 && Math.abs(p.x - at.x) < 48
                    && Math.abs(p.y - at.y) < 48) {
                last = 0
                glance.wakeUp("double tap")
            } else {
                last = t
                at = Qt.point(p.x, p.y)
            }
        }
    }
    Component.onCompleted: glance.attachWindow(w)
}
