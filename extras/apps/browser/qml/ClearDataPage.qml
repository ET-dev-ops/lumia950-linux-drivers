// Clear browsing data. Qt WebEngine keeps no form data or passwords, so those two of Edge's list are not here.
// Cookies and site data are removed the next time Browser starts (lumia-browser), before Chromium opens them.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: cd
    property string done: ""

    Rectangle { anchors.fill: parent; color: Universal.background }
    PageHeader {
        id: head
        width: parent.width
        text: "Clear browsing data"
        large: true
        back: true
        onBackClicked: win.closePage()
    }
    Column {
        anchors.top: head.bottom
        x: 12
        width: parent.width - 24
        spacing: 2
        CheckBox { id: hist; text: "Browsing history"; checked: true }
        CheckBox { id: site; text: "Cookies and saved website data"; checked: true }
        CheckBox { id: cache; text: "Cached data and files"; checked: true }
        CheckBox { id: dls; text: "Download history"; checked: false }
        Item { width: 1; height: 12 }
        Button {
            text: "Clear"
            enabled: hist.checked || site.checked || cache.checked || dls.checked
            onClicked: {
                browser.clearData(hist.checked, site.checked, dls.checked)
                if (cache.checked) {
                    normalProfile.clearHttpCache()
                }
                cd.done = site.checked ? "Cleared. Cookies and saved website data go the next time Browser starts."
                                       : "Cleared."
            }
        }
        Item { width: 1; height: 8 }
        Label {
            width: parent.width
            visible: cd.done !== ""
            text: cd.done
            wrapMode: Text.Wrap
            color: Universal.baseMediumColor
        }
    }
}
