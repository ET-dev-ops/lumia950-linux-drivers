// One slide drawn from lumia-office's deck.slides: its background, then each shape at its place (fractions of the
// slide), its fill, picture or text (sizes in points, scaled to the width). In the editing view an empty
// placeholder says "Double tap to add title" (subtitle, text) as on the phone, and a double tap edits a text.
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15

Rectangle {
    id: sv
    property var slide: null
    property bool editable: false
    signal editShape(string shapeId, string text, string ph)
    height: width / deck.aspect
    color: slide ? slide.bg : "#ffffff"
    clip: true
    readonly property real k: width / Math.max(1, deck.widthPt)     // px a point

    Repeater {
        model: sv.slide ? sv.slide.shapes : []
        delegate: Item {
            id: shape
            readonly property bool empty: modelData.text === ""
            readonly property bool isText: modelData.kind === "text"
            x: modelData.x * sv.width
            y: modelData.y * sv.height
            width: modelData.w * sv.width
            height: modelData.h * sv.height
            Rectangle {
                anchors.fill: parent
                visible: modelData.fill !== ""
                color: modelData.fill !== "" ? modelData.fill : "transparent"
            }
            Image {
                anchors.fill: parent
                visible: modelData.kind === "pic"
                source: modelData.image
                fillMode: Image.Stretch
                asynchronous: true
                sourceSize.width: Math.ceil(width * 2)
            }
            Rectangle {                                   // an empty placeholder while editing
                anchors.fill: parent
                visible: sv.editable && shape.isText && shape.empty && modelData.ph !== ""
                color: "transparent"
                border.color: "#a0a0a0"
                border.width: 1
                Text {
                    anchors.fill: parent
                    anchors.margins: 4
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    wrapMode: Text.Wrap
                    text: modelData.ph === "title" || modelData.ph === "ctrTitle" ? "Double tap to add title"
                          : modelData.ph === "subTitle" ? "Double tap to add subtitle" : "Double tap to add text"
                    color: "#808080"
                    font.pixelSize: Math.max(7, Math.min(16, 18 * sv.k * 2))
                }
            }
            Column {
                id: textCol
                x: 7.2 * sv.k
                width: parent.width - 14.4 * sv.k
                y: modelData.anchor === "ctr" ? (parent.height - height) / 2
                   : modelData.anchor === "b" ? parent.height - height - 3.6 * sv.k : 3.6 * sv.k
                Repeater {
                    model: shape.isText || modelData.kind === "box" ? modelData.paras : []
                    delegate: Text {
                        x: modelData.level * 27 * sv.k
                        width: textCol.width - x
                        text: (modelData.bullet ? "\u2022  " : "") + modelData.text
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                        font.pixelSize: Math.max(1, modelData.size * sv.k)
                        font.bold: modelData.b
                        font.italic: modelData.i
                        font.underline: modelData.u
                        color: modelData.color
                        horizontalAlignment: modelData.align === "center" || modelData.align === "ctr" ? Text.AlignHCenter
                                             : modelData.align === "right" || modelData.align === "r" ? Text.AlignRight
                                             : modelData.align === "justify" || modelData.align === "just"
                                               ? Text.AlignJustify : Text.AlignLeft
                    }
                }
            }
            MouseArea {
                anchors.fill: parent
                enabled: sv.editable && shape.isText && modelData.id !== ""
                onDoubleClicked: sv.editShape(modelData.id, modelData.text, modelData.ph)
            }
        }
    }
}
