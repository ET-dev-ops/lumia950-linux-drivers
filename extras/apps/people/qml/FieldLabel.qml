// The small grey label over an edit field ("Name", "Company", "Add more").
import QtQuick 2.15
import QtQuick.Controls.Universal 2.15

Text {
    width: parent ? parent.width : 300
    color: Universal.baseMediumColor
    font.pixelSize: 13
    bottomPadding: 2
}
