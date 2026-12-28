// Personal (MyVideoGalleryPage): the sections Videos and Removable storage, "Sort by:" (Date added, A to Z, Most
// recent: an inline header and its value), the breadcrumb ("All folders" > folder > ...; a tap on "All folders"
// switches to "All videos", every video in one list), then two to a row (the handheld compact layout: 12 px from
// the edges, 4 px around each tile): the "Folders" group, then the videos.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: gallery
    readonly property string title: "Personal"
    property string section: "videos"
    property string folder: ""
    property bool flat: false
    readonly property var view: library.revision >= 0 ? library.view(section, folder, flat)
                                                       : ({"crumbs": [], "folders": [], "videos": []})
    readonly property var paths: {
        var out = []
        for (var i = 0; i < view.videos.length; i++)
            out.push(view.videos[i].path)
        return out
    }
    readonly property var sortNames: ({"added": "Date added", "az": "A to Z", "recent": "Most recent"})
    readonly property real tileW: Math.floor((width - 16) / 2)

    function back() {
        if (flat) {
            flat = false
            return true
        }
        if (folder !== "") {
            var c = view.crumbs
            folder = c.length > 1 ? c[c.length - 2].path : ""
            return true
        }
        if (section !== "videos") {
            section = "videos"
            return true
        }
        return false
    }
    function openFolder(path) {
        folder = path
        grid.positionViewAtBeginning()
    }
    function openSort() { sortBox.popup(sortLink, 0, sortLink.height) }
    function closeMenus() {
        sortBox.close()
        rootBox.close()
    }
    onSectionChanged: {
        folder = ""
        flat = false
    }

    Column {
        id: head
        width: parent.width
        Row {                                           // the sections of Personal
            x: 12
            height: 40
            spacing: 20
            Repeater {
                model: [["videos", "Videos"], ["removable", "Removable storage"]]
                delegate: Item {
                    width: label.implicitWidth
                    height: 40
                    readonly property bool chosen: gallery.section === modelData[0]
                    Text {
                        id: label
                        height: 36
                        verticalAlignment: Text.AlignVCenter
                        text: modelData[1]
                        color: parent.chosen ? Universal.foreground : Universal.baseMediumColor
                        font.pixelSize: 15
                        font.weight: parent.chosen ? Font.DemiBold : Font.Normal
                    }
                    Rectangle {
                        visible: parent.chosen
                        y: 36
                        width: parent.width
                        height: 2
                        color: Universal.accent
                    }
                    TapArea { anchors.fill: parent; anchors.margins: -6; wash: false
                              onTapped: gallery.section = modelData[0] }
                }
            }
        }
        Item {                                          // Sort by:
            width: parent.width
            height: 36
            visible: gallery.view.videos.length > 1 || gallery.flat
            Row {
                id: sortLink
                x: 12
                height: 36
                spacing: 4
                Text {
                    height: 36
                    verticalAlignment: Text.AlignVCenter
                    text: "Sort by:"
                    color: Universal.baseMediumColor
                    font.pixelSize: 15
                }
                Text {
                    height: 36
                    verticalAlignment: Text.AlignVCenter
                    text: gallery.sortNames[library.sort] || ""
                    color: Universal.accent
                    font.pixelSize: 15
                }
                Glyph {
                    anchors.verticalCenter: parent.verticalCenter
                    size: 12
                    name: "go-down,arrow-down"
                    color: Universal.accent
                }
            }
            TapArea { anchors.fill: sortLink; wash: false; onTapped: gallery.openSort() }
        }
        Item {                                          // the breadcrumb
            width: parent.width
            height: gallery.view.crumbs.length ? 36 : 0
            visible: height > 0
            Flickable {
                x: 12
                width: parent.width - 24
                height: 36
                contentWidth: crumbRow.width
                flickableDirection: Flickable.HorizontalFlick
                clip: true
                Row {
                    id: crumbRow
                    height: 36
                    spacing: 6
                    Repeater {
                        model: gallery.view.crumbs
                        delegate: Row {
                            height: 36
                            spacing: 6
                            readonly property bool last: index === gallery.view.crumbs.length - 1
                            Glyph {
                                visible: index > 0
                                anchors.verticalCenter: parent.verticalCenter
                                size: 13
                                name: "go-next,arrow-right"
                                color: Universal.baseMediumColor
                            }
                            Text {
                                height: 36
                                verticalAlignment: Text.AlignVCenter
                                text: modelData.name
                                color: parent.last ? Universal.foreground : Universal.baseMediumColor
                                font.pixelSize: 15
                                TapArea {
                                    anchors.fill: parent
                                    wash: false
                                    onTapped: {
                                        if (index === 0 && gallery.section === "videos" && parent.parent.last)
                                            rootBox.popup()
                                        else if (index === 0)
                                            gallery.folder = ""
                                        else
                                            gallery.openFolder(modelData.path)
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    GridView {
        id: grid
        anchors.top: head.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        leftMargin: 8
        rightMargin: 8
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        cellWidth: gallery.tileW
        cellHeight: Math.round((gallery.tileW - 8) * 9 / 16) + 8 + 66
        model: gallery.view.videos
        header: Column {
            width: grid.width - 16
            Text {
                visible: gallery.view.folders.length > 0
                x: 4
                topPadding: 8
                bottomPadding: 4
                text: "Folders"
                color: Universal.foreground
                font.pixelSize: 20
            }
            Flow {
                width: parent.width
                Repeater {
                    model: gallery.view.folders
                    delegate: FolderTile {
                        width: gallery.tileW
                        height: Math.round((gallery.tileW - 8) * 9 / 16) + 8 + 79
                        folder: modelData
                        onOpen: gallery.openFolder(path)
                    }
                }
            }
            Text {
                visible: gallery.view.videos.length > 0 && gallery.view.folders.length > 0
                x: 4
                topPadding: 12
                bottomPadding: 4
                text: "Videos"
                color: Universal.foreground
                font.pixelSize: 20
            }
        }
        delegate: VideoTile {
            width: gallery.tileW
            height: grid.cellHeight
            video: modelData
            list: gallery.paths
        }
        footer: Item { width: 1; height: 24 }
    }

    Column {                                            // nothing to show
        visible: !library.busy && gallery.view.folders.length === 0 && gallery.view.videos.length === 0
        y: head.height + 8
        width: parent.width
        spacing: 8
        EmptyText {
            text: gallery.section === "removable" ? (gallery.view.crumbs.length === 0
                      ? "There isn't any removable storage connected right now."
                      : "There aren't any videos in this folder.")
                  : gallery.folder !== "" ? "There aren't any videos in this folder."
                  : "This is where you\u2019ll see personal videos you copy from your PC."
        }
        EmptyText {
            visible: gallery.section === "videos" && gallery.folder === ""
            text: "Connect your phone to your PC, then copy files into your phone\u2019s Videos folder."
        }
    }
    Text {
        visible: library.busy && library.count === 0
        x: 12
        y: head.height + 8
        text: "Adding your stuff"
        color: Universal.baseMediumColor
        font.pixelSize: 15
    }

    Menu {
        id: sortBox
        MenuItem { text: "Date added"; font.weight: library.sort === "added" ? Font.DemiBold : Font.Normal
                   onTriggered: library.setSort("added") }
        MenuItem { text: "A to Z"; font.weight: library.sort === "az" ? Font.DemiBold : Font.Normal
                   onTriggered: library.setSort("az") }
        MenuItem { text: "Most recent"; font.weight: library.sort === "recent" ? Font.DemiBold : Font.Normal
                   onTriggered: library.setSort("recent") }
    }
    Menu {
        id: rootBox
        MenuItem { text: "All folders"; font.weight: gallery.flat ? Font.Normal : Font.DemiBold
                   onTriggered: gallery.flat = false }
        MenuItem { text: "All videos"; font.weight: gallery.flat ? Font.DemiBold : Font.Normal
                   onTriggered: gallery.flat = true }
    }
}
