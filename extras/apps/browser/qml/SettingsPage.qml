// Settings (the sections of Edge's settings on the phone that apply here).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: sp
    readonly property string chromium: browser.chromiumVersion(win.baseUA)

    Rectangle { anchors.fill: parent; color: Universal.background }
    PageHeader {
        id: head
        width: parent.width
        text: "Settings"
        large: true
        back: true
        onBackClicked: win.closePage()
    }
    Flickable {
        anchors.top: head.bottom
        anchors.bottom: parent.bottom
        width: parent.width
        contentHeight: col.height + 24
        clip: true
        Column {
            id: col
            x: 12
            width: parent.width - 24
            spacing: 4

            // One group each: radio buttons in the same Column are otherwise one exclusive set (the first run
            // on the phone showed only "Same as the system" checked, the other two settings empty).
            ButtonGroup { id: themeGroup }
            ButtonGroup { id: siteGroup }
            ButtonGroup { id: newTabGroup }

            Label { text: "Choose a theme"; font.pixelSize: 15; topPadding: 8 }
            RadioButton {
                ButtonGroup.group: themeGroup
                text: "Same as the system"
                checked: win.theme === "system"
                onClicked: win.set("theme", "system")
            }
            RadioButton {
                ButtonGroup.group: themeGroup
                text: "Light"
                checked: win.theme === "light"
                onClicked: win.set("theme", "light")
            }
            RadioButton {
                ButtonGroup.group: themeGroup
                text: "Dark"
                checked: win.theme === "dark"
                onClicked: win.set("theme", "dark")
            }

            Label { text: "Website preference"; font.pixelSize: 15; topPadding: 12 }
            RadioButton {
                ButtonGroup.group: siteGroup
                text: "Mobile version"
                checked: win.site === "mobile"
                onClicked: win.set("site", "mobile")
            }
            RadioButton {
                ButtonGroup.group: siteGroup
                text: "Desktop version"
                checked: win.site === "desktop"
                onClicked: win.set("site", "desktop")
            }

            Label { text: "Open new tabs with"; font.pixelSize: 15; topPadding: 12 }
            RadioButton {
                ButtonGroup.group: newTabGroup
                text: "Top sites"
                checked: win.newTabWith === "top"
                onClicked: win.set("newTab", "top")
            }
            RadioButton {
                ButtonGroup.group: newTabGroup
                text: "A blank page"
                checked: win.newTabWith === "blank"
                onClicked: win.set("newTab", "blank")
            }

            Label { text: "Search in the address bar with"; font.pixelSize: 15; topPadding: 12 }
            ComboBox {
                width: parent.width
                model: ["Bing", "Google", "DuckDuckGo"]
                readonly property var keys: ["bing", "google", "duckduckgo"]
                currentIndex: Math.max(0, keys.indexOf(win.engine))
                onActivated: function (i) { win.set("engine", keys[i]) }
            }

            Label { text: "Clear browsing data"; font.pixelSize: 15; topPadding: 16 }
            Button {
                text: "Choose what to clear"
                onClicked: pages.push(clearPage)
            }

            Label { text: "About this app"; font.pixelSize: 15; topPadding: 16 }
            Label {
                width: parent.width
                wrapMode: Text.Wrap
                color: Universal.baseMediumColor
                text: "Browser for the Lumia 950 on Linux, laid out like the phone's own browser on Windows 10 "
                      + "Mobile. It shows pages with Qt WebEngine" + (sp.chromium ? " (Chromium " + sp.chromium + ")" : "")
                      + ". Downloads go to " + browser.downloadDir + "."
            }
        }
    }
}
