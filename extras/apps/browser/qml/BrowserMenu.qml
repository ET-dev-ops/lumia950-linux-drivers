// "...": opens upwards over the address bar. First the hub's four icons in a row, then the page's commands (the
// SpartanCommandBar of Edge's SmallScreenPage).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Rectangle {
    id: m
    property bool open: false
    readonly property var t: win.current
    readonly property bool page: t !== null && !t.blank
    readonly property bool fav: page && (browser.favorites, browser.isFavorite(t.address))
    readonly property var items: [
        {text: "New tab", on: true, act: function () { win.newTab(false, "", false) }},
        {text: "New InPrivate tab", on: true, act: function () { win.newTab(true, "", false) }},
        {text: "Forward", on: t !== null && t.view.canGoForward, act: function () { t.view.goForward() }},
        {text: "Find on page", on: page, act: function () { win.startFind() }},
        {text: fav ? "Remove from favorites" : "Add to favorites", on: page, act: function () {
            if (fav) {
                browser.removeFavorite(t.address)
            } else {
                browser.addFavorite(t.address, t.view.title)
                win.showNotice("Added to favorites", "", null)
            }
        }},
        {text: "Add to reading list", on: page, act: function () {
            browser.addReading(t.address, t.view.title)
            win.showNotice("Added to reading list", "", null)
        }},
        {text: "Share (copy the link)", on: page, act: function () {
            lumia.copyText(t.address)
            win.showNotice("Link copied", "", null)
        }},
        {text: "Settings", on: true, act: function () { pages.push(settingsPage) }}]

    height: open ? content.height : 0
    clip: true
    color: Universal.chromeMediumColor
    Behavior on height { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }

    Column {
        id: content
        width: parent.width
        Row {
            width: parent.width
            Repeater {
                model: [{icon: "bookmarks,rating", text: "Favorites"},
                        {icon: "view-readermode,view-list-icons", text: "Reading list"},
                        {icon: "clock,view-history", text: "History"},
                        {icon: "download,folder-download", text: "Downloads"}]
                delegate: Item {
                    width: content.width / 4
                    height: 64
                    Glyph {
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: 12
                        size: 22
                        name: modelData.icon
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: 40
                        text: modelData.text
                        color: Universal.foreground
                        font.pixelSize: 12
                    }
                    TapArea { anchors.fill: parent; onTapped: win.showHub(index) }
                }
            }
        }
        Rectangle { width: parent.width; height: 1; color: Universal.chromeHighColor }
        Repeater {
            model: m.items.length
            delegate: Item {
                readonly property var it: m.items[index]
                width: content.width
                height: 44
                opacity: it.on ? 1 : 0.4
                Text {
                    x: 12
                    anchors.verticalCenter: parent.verticalCenter
                    text: parent.it.text
                    color: Universal.foreground
                    font.pixelSize: 15
                }
                TapArea {
                    anchors.fill: parent
                    onTapped: {
                        var it = m.items[index]
                        if (!it.on)
                            return
                        m.open = false
                        it.act()
                    }
                }
            }
        }
        Item { width: 1; height: 6 }
    }
}
