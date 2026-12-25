// The Collection's list (TimelineControl's "Riverflow"): month headers (48 px, 20 px text, the count at the right)
// and justified rows of pictures cropped to fill, 4 px apart, 11 px from the sides (lumia-photos layout_rows).
// While selecting, each picture has a check box top right and a 4 px accent border when chosen.
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

ListView {
    id: lv
    property bool selecting: false
    property var chosen: ({})               // picture index -> true
    property int chosenCount: 0
    property string emptyTitle: ""
    property string emptyText: ""
    signal open(int index)
    signal monthTapped()
    clip: true
    bottomMargin: 24
    cacheBuffer: 400
    boundsBehavior: Flickable.StopAtBounds

    function toggle(i) {
        var c = Object.assign({}, chosen)          // a new object, so the bindings see the change
        if (c[i])
            delete c[i]
        else
            c[i] = true
        chosen = c
        chosenCount = Object.keys(c).length
    }
    function clearChoice() {
        chosen = ({})
        chosenCount = 0
    }
    function chosenList() {
        return Object.keys(chosen).map(function (k) { return parseInt(k) })
    }
    function rowOfMonth(title) {
        for (var i = 0; i < count; i++)
            if (model[i].kind === "month" && model[i].title === title)
                return i
        return -1
    }

    delegate: Item {
        id: rowItem
        property var row: modelData
        width: lv.width
        height: row.kind === "month" ? 48 : row.h + 4

        Item {
            visible: rowItem.row.kind === "month"
            anchors.fill: parent
            Text {
                x: 11
                y: 8
                width: parent.width - 130
                height: 40
                verticalAlignment: Text.AlignVCenter
                text: rowItem.row.title || ""
                color: "#ffffff"
                font.pixelSize: 20
                elide: Text.ElideRight
            }
            Text {
                anchors.right: parent.right
                anchors.rightMargin: 11
                y: 8
                height: 40
                verticalAlignment: Text.AlignVCenter
                text: rowItem.row.count || ""
                color: "#99ffffff"
                font.pixelSize: 15
            }
            TapArea {
                anchors.fill: parent
                onTapped: lv.monthTapped()
            }
        }
        Row {
            visible: rowItem.row.kind === "row"
            x: 11
            spacing: 4
            Repeater {
                model: rowItem.row.kind === "row" ? rowItem.row.items : []
                delegate: Item {
                    id: cell
                    readonly property bool picked: lv.selecting && lv.chosen[modelData.i] === true
                    width: modelData.w
                    height: rowItem.row.h
                    Rectangle {
                        anchors.fill: parent
                        color: "#33ffffff"
                    }
                    Image {
                        anchors.fill: parent
                        visible: !modelData.video
                        source: modelData.video ? "" : modelData.url
                        sourceSize.width: Math.ceil(width * Screen.devicePixelRatio)
                        sourceSize.height: Math.ceil(height * Screen.devicePixelRatio)
                        fillMode: Image.PreserveAspectCrop
                        autoTransform: true
                        asynchronous: true
                        clip: true
                    }
                    Glyph {
                        visible: modelData.video
                        anchors.centerIn: parent
                        size: 32
                        name: "media-playback-start"
                        color: "#ffffff"
                    }
                    Rectangle {
                        anchors.fill: parent
                        visible: cell.picked
                        color: "transparent"
                        border.width: 4
                        border.color: Universal.accent
                    }
                    Rectangle {                         // the check box (20 x 20, top right)
                        visible: lv.selecting
                        width: 20
                        height: 20
                        anchors.top: parent.top
                        anchors.right: parent.right
                        anchors.topMargin: 2
                        anchors.rightMargin: 2
                        color: cell.picked ? Universal.accent : "#66ffffff"
                        border.width: 2
                        border.color: cell.picked ? Universal.accent : "#66000000"
                        Glyph {
                            visible: cell.picked
                            anchors.centerIn: parent
                            size: 14
                            name: "checkmark,dialog-ok-apply"
                            color: "#ffffff"
                        }
                    }
                    TapArea {
                        anchors.fill: parent
                        wash: false
                        onTapped: {
                            if (lv.selecting)
                                lv.toggle(modelData.i)
                            else
                                lv.open(modelData.i)
                        }
                    }
                }
            }
        }
    }

    Column {
        visible: lv.count === 0 && lv.emptyTitle !== ""
        anchors.centerIn: parent
        width: parent.width - 24
        spacing: 12
        Glyph {
            anchors.horizontalCenter: parent.horizontalCenter
            size: 60
            name: "image-x-generic,photo"
            color: "#ffffff"
        }
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            text: lv.emptyTitle
            color: "#ffffff"
            font.pixelSize: 24
        }
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            text: lv.emptyText
            color: "#ffffff"
            font.pixelSize: 15
        }
    }
}
