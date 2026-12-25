// The x at the right of an edit field that removes the field.
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: rb
    signal tapped()
    anchors.right: parent ? parent.right : undefined
    width: 40
    height: 40
    Glyph {
        anchors.centerIn: parent
        size: 16
        name: "edit-clear,window-close"
        color: Universal.baseMediumColor
    }
    TapArea {
        anchors.fill: parent
        onTapped: rb.tapped()
    }
}
