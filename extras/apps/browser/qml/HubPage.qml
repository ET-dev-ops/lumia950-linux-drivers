// The hub: Favorites, Reading list, History and Downloads, as icon tabs. A tap opens the page; holding gives
// Open in new tab and Delete.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: hub
    property int startIndex: 0
    property alias index: pivot.currentIndex
    readonly property var titles: ["Favorites", "Reading list", "History", "Downloads"]
    readonly property var history: (browser.historyStamp, browser.historyRows(""))
    Component.onCompleted: pivot.currentIndex = startIndex

    function openUrl(url, inNew) {
        if (inNew)
            win.newTab(false, url, false)
        else
            win.current.load(url)
        win.closePage()
    }

    Rectangle { anchors.fill: parent; color: Universal.background }
    PageHeader {
        id: head
        width: parent.width
        text: hub.titles[pivot.currentIndex]
        back: true
        onBackClicked: win.closePage()
    }
    Pivot {
        id: pivot
        anchors.top: head.bottom
        anchors.bottom: parent.bottom
        width: parent.width
        titles: hub.titles
        glyphs: ["bookmarks,rating", "view-readermode,view-list-icons", "clock,view-history", "download,folder-download"]

        Item {          // favorites
            ListView {
                id: favList
                anchors.fill: parent
                clip: true
                model: browser.favorites
                delegate: SiteRow {
                    width: favList.width
                    title: modelData.title
                    detail: browser.displayUrl(modelData.url)
                    host: browser.hostOf(modelData.url)
                    onTapped: hub.openUrl(modelData.url, false)
                    menu: [{text: "Open in new tab", act: function () { hub.openUrl(modelData.url, true) }},
                           {text: "Delete", act: function () { browser.removeFavorite(modelData.url) }}]
                }
            }
            EmptyText {
                y: 12
                visible: browser.favorites.length === 0
                text: "No favorites yet. On a page, tap \u2026 and then Add to favorites."
            }
        }
        Item {          // reading list
            ListView {
                id: readList
                anchors.fill: parent
                clip: true
                model: browser.readingList
                delegate: SiteRow {
                    width: readList.width
                    title: modelData.title
                    detail: browser.displayUrl(modelData.url)
                    host: browser.hostOf(modelData.url)
                    onTapped: hub.openUrl(modelData.url, false)
                    menu: [{text: "Open in new tab", act: function () { hub.openUrl(modelData.url, true) }},
                           {text: "Delete", act: function () { browser.removeReading(modelData.url) }}]
                }
            }
            EmptyText {
                y: 12
                visible: browser.readingList.length === 0
                text: "Nothing saved to read later. On a page, tap \u2026 and then Add to reading list."
            }
        }
        Item {          // history
            ListView {
                id: histList
                anchors.fill: parent
                clip: true
                model: hub.history
                header: Item {
                    width: histList.width
                    height: hub.history.length ? 44 : 0
                    visible: hub.history.length > 0
                    Text {
                        x: 12
                        anchors.verticalCenter: parent.verticalCenter
                        text: "Clear all history"
                        color: Universal.accent
                        font.pixelSize: 15
                        TapArea {
                            anchors.fill: parent
                            anchors.margins: -8
                            onTapped: browser.clearData(true, false, false)
                        }
                    }
                }
                // Day headings (Last hour, Today, Yesterday, Last week, Older): a ListView makes no sections from
                // a JS array (the rows come as a QVariantList; seen on the phone, test boot 3), so a row draws the
                // heading itself when its day differs from the row before.
                delegate: Column {
                    width: histList.width
                    readonly property bool newDay: index === 0 || hub.history[index - 1].day !== modelData.day
                    Text {
                        x: 12
                        visible: parent.newDay
                        height: 32
                        verticalAlignment: Text.AlignBottom
                        text: modelData.day
                        color: Universal.accent
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                    }
                    SiteRow {
                        width: parent.width
                        title: modelData.title
                        detail: modelData.host + "  " + modelData.time
                        host: modelData.host
                        onTapped: hub.openUrl(modelData.url, false)
                        menu: [{text: "Open in new tab", act: function () { hub.openUrl(modelData.url, true) }},
                               {text: "Delete", act: function () { browser.deleteVisit(modelData.id) }}]
                    }
                }
            }
            EmptyText {
                y: 12
                visible: hub.history.length === 0
                text: "Pages you visit show up here."
            }
        }
        Item {          // downloads
            ListView {
                id: dlList
                anchors.fill: parent
                clip: true
                model: browser.downloads
                delegate: Item {
                    width: dlList.width
                    height: 60
                    readonly property bool done: modelData.state === "done"
                    Glyph {
                        x: 12
                        anchors.verticalCenter: parent.verticalCenter
                        size: 28
                        name: "document-save,download"
                        color: parent.done ? Universal.foreground : Universal.baseMediumColor
                    }
                    Column {
                        x: 56
                        width: parent.width - 68
                        anchors.verticalCenter: parent.verticalCenter
                        Text {
                            width: parent.width
                            text: modelData.name
                            color: Universal.foreground
                            font.pixelSize: 16
                            elide: Text.ElideMiddle
                        }
                        Text {
                            width: parent.width
                            text: (modelData.state === "done" ? modelData.sizeText
                                   : modelData.state === "downloading" ? "Downloading"
                                   : modelData.state === "cancelled" ? "Cancelled" : "Failed")
                                  + "  " + modelData.when
                            color: Universal.baseMediumColor
                            font.pixelSize: 12
                            elide: Text.ElideRight
                        }
                    }
                    TapArea {
                        anchors.fill: parent
                        onTapped: {
                            if (!parent.done)
                                return
                            if (browser.fileExists(modelData.path))
                                lumia.openExternally(modelData.path)
                            else
                                win.showNotice(modelData.name + " isn't in " + browser.downloadDir + " any more.", "", null)
                        }
                        onHeld: dlMenu.popup()
                    }
                    Menu {
                        id: dlMenu
                        MenuItem { text: "Open folder"; onTriggered: lumia.openExternally(browser.downloadDir) }
                        MenuItem { text: "Remove from list"; onTriggered: browser.removeDownload(modelData.id) }
                    }
                }
            }
            EmptyText {
                y: 12
                visible: browser.downloads.length === 0
                text: "Files you download show up here. They are saved in " + browser.downloadDir + "."
            }
        }
    }
}
