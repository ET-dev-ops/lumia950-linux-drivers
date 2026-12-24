// A site's tile: its first letter on a square in a colour taken from its name (top sites, favorites, history).
import QtQuick 2.15

Rectangle {
    id: t
    property string host
    readonly property string letter: {
        var h = host.replace(/^((www|m|en|mobile)\.)+/, "")   // all of them: en.m.wikipedia.org is W, not M
        return h ? h.charAt(0).toUpperCase() : "?"
    }
    readonly property var colours: ["#0078d7", "#e81123", "#00a300", "#8e44ad", "#d24726", "#008299", "#5c2d91",
                                    "#2d7d9a", "#bf0077", "#486860"]
    color: {
        var n = 0
        for (var i = 0; i < host.length; i++)
            n = (n * 31 + host.charCodeAt(i)) % 9973
        return colours[n % colours.length]
    }
    Text {
        anchors.centerIn: parent
        text: t.letter
        color: "#ffffff"
        font.pixelSize: Math.round(t.height * 0.45)
        font.weight: Font.Light
    }
}
