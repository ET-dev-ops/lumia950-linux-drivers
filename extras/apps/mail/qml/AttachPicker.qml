// Attach: the usual folders of the phone, then their folders and files (newest first).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    objectName: "attach"
    property var target: null           // the compose page
    property string path: ""
    property var trail: []              // the folders opened, for Back

    function goBack() {
        if (trail.length) {
            var t = trail.slice()
            path = t.pop()
            trail = t
        } else
            stack.pop()
    }
    function open(p) {
        var t = trail.slice()
        t.push(path)
        trail = t
        path = p
    }

    PageHeader {
        id: head
        width: parent.width
        large: true
        back: true
        text: "Attach"
        subtitle: page.path
        onBackClicked: page.goBack()
    }
    ListView {
        id: files
        anchors.top: head.bottom
        anchors.bottom: parent.bottom
        width: parent.width
        clip: true
        model: mail.listDir(page.path)
        delegate: Item {
            width: ListView.view.width
            height: 52
            Glyph {
                x: 14
                anchors.verticalCenter: parent.verticalCenter
                size: 22
                name: modelData.dir ? "folder" : "text-x-generic,document-new"
            }
            Column {
                x: 48
                width: parent.width - 60
                anchors.verticalCenter: parent.verticalCenter
                Text { width: parent.width; text: modelData.name; color: Universal.foreground; font.pixelSize: 15
                       elide: Text.ElideMiddle }
                Text { visible: text !== ""; text: modelData.size; color: Universal.baseMediumColor
                       font.pixelSize: 12 }
            }
            TapArea {
                anchors.fill: parent
                onTapped: {
                    if (modelData.dir)
                        page.open(modelData.path)
                    else {
                        page.target.addAttachment(modelData.name, modelData.path, modelData.size)
                        stack.pop()
                    }
                }
            }
        }
    }
    EmptyText {
        anchors.top: head.bottom
        anchors.topMargin: 20
        visible: files.count === 0
        text: "There's nothing here."
    }
}
