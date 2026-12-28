// About this app.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Rectangle {
    id: ap
    property string title: "About"
    readonly property string chromium: youtube.chromiumVersion(win.baseUA)
    color: win.pal.page

    Flickable {
        anchors.fill: parent
        contentHeight: aboutCol.height + 32
        clip: true
        Column {
            id: aboutCol
            x: 16
            y: 16
            width: parent.width - 32
            spacing: 12
            Rectangle {
                width: 57
                height: 57
                color: win.pal.accent
                Glyph {
                    anchors.centerIn: parent
                    size: 30
                    name: "im-youtube,media-playback-start"
                    color: "#ffffff"
                }
            }
            Text {
                width: parent.width
                text: "YouTube"
                color: win.pal.fg
                font.pixelSize: 22
                font.weight: Font.Light
            }
            Text {
                width: parent.width
                wrapMode: Text.Wrap
                color: win.pal.fg
                font.pixelSize: 14
                text: "YouTube for the Lumia 950 on Linux, laid out like myTube, Ryken Studio's YouTube app for "
                      + "Windows 10 Mobile. The videos, lists and player are YouTube's own mobile site, shown with "
                      + "Qt WebEngine" + (ap.chromium ? " (Chromium " + ap.chromium + ")" : "") + "."
            }
            Text {
                width: parent.width
                wrapMode: Text.Wrap
                color: win.pal.subtle
                font.pixelSize: 13
                text: "Not made by YouTube, Google or Ryken Studio. Your sign-in, favorites and settings stay on "
                      + "the phone, in " + youtube.profileDir.replace(/\/profile$/, "") + "."
            }
        }
    }
}
