// One tab: the web view, and while it has no page the new tab page ("Where to next?" with top sites, or
// "Browsing InPrivate"). main.qml makes tabs with tabComponent.createObject(stage, {priv, profile}).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import QtWebEngine 1.10
import Metro 1.0

Item {
    id: tab
    property bool priv: false
    property WebEngineProfile profile
    property alias view: view
    property var shot: null                     // the last grabToImage result (the tabs page shows it)
    property bool crashed: false
    readonly property string address: view.url.toString()
    readonly property bool blank: address === "" || address === "about:blank"
    readonly property string label: blank ? (priv ? "InPrivate" : "New tab") : (view.title || browser.displayUrl(address))
    anchors.fill: parent
    visible: false

    function load(u) {
        crashed = false
        view.url = u
    }
    function capture() {
        if (!visible || width <= 0)
            return
        view.grabToImage(function (result) { tab.shot = result }, Qt.size(width / 2, height / 2))
    }

    WebEngineView {
        id: view
        anchors.fill: parent
        profile: tab.profile
        visible: !tab.blank
        settings.fullScreenSupportEnabled: true
        settings.touchIconsEnabled: false
        settings.dnsPrefetchEnabled: false
        settings.focusOnNavigationEnabled: true

        onNewViewRequested: function (request) {
            var bg = request.destination === WebEngineView.NewViewInBackgroundTab
            var t = win.newTab(tab.priv, "", bg)
            request.openIn(t.view)
        }
        onFullScreenRequested: function (request) {
            win.setFullScreen(request.toggleOn)
            request.accept()
        }
        onLoadingChanged: function (info) {
            if (info.status === WebEngineView.LoadSucceededStatus) {
                if (!tab.priv)
                    browser.visit(info.url.toString(), view.title)
                if (lumia.testRun)
                    view.runJavaScript(win.probeScript, function (r) { lumia.note("page probe: " + r) })
            } else if (info.status === WebEngineView.LoadFailedStatus) {
                lumia.note("load failed: " + info.errorString + " (" + info.errorDomain + " " + info.errorCode + ")")
            }
        }
        onUrlChanged: win.saveSession()
        onTitleChanged: if (!tab.priv && title) browser.setTitle(url.toString(), title)
        onFeaturePermissionRequested: function (origin, feature) {
            grantFeaturePermission(origin, feature, false)
            win.showNotice(browser.hostOf(origin.toString()) + " asked to use " + win.featureName(feature)
                           + ". Browser doesn't allow that yet.", "", null)
        }
        onRenderProcessTerminated: function (status, code) {
            if (status !== WebEngineView.NormalTerminationStatus) {
                tab.crashed = true
                lumia.note("page process ended: status " + status + ", code " + code)
            }
        }
        onFindTextFinished: function (result) {
            win.findCount = result.numberOfMatches
            win.findActive = result.activeMatch
        }
    }

    Rectangle {
        anchors.fill: parent
        visible: tab.crashed
        color: Universal.background
        z: 2
        Column {
            anchors.centerIn: parent
            width: parent.width - 48
            spacing: 12
            Text {
                width: parent.width
                text: "This page stopped working."
                color: Universal.foreground
                font.pixelSize: 20
                wrapMode: Text.Wrap
            }
            Button {
                text: "Reload"
                onClicked: { tab.crashed = false; view.reload() }
            }
        }
    }

    Flickable {
        id: ntp
        anchors.fill: parent
        visible: tab.blank
        contentHeight: ntpCol.height + 24
        clip: true
        readonly property var sites: (browser.historyStamp, browser.topSites())
        Rectangle {
            width: ntp.width
            height: Math.max(ntp.height, ntpCol.height + 24)
            color: tab.priv ? (lumia.dark ? "#1f1f1f" : "#2b2b2b") : Universal.background
        }
        Column {
            id: ntpCol
            x: 12
            y: 24
            width: parent.width - 24
            spacing: 12
            Text {
                width: parent.width
                text: tab.priv ? "Browsing InPrivate" : "Where to next?"
                color: tab.priv ? "#ffffff" : Universal.foreground
                font.pixelSize: 28
                font.weight: Font.Light
                wrapMode: Text.Wrap
            }
            Text {
                visible: tab.priv
                width: parent.width
                text: "Pages you open in InPrivate tabs leave no history, cookies or cached files on the phone "
                      + "once the InPrivate tabs are closed. Downloads and favorites stay."
                color: "#d0d0d0"
                font.pixelSize: 14
                wrapMode: Text.Wrap
            }
            Text {
                visible: !tab.priv && win.newTabWith === "top" && ntp.sites.length > 0
                text: "Top sites"
                color: Universal.baseMediumColor
                font.pixelSize: 15
            }
            Grid {
                id: tiles
                visible: !tab.priv && win.newTabWith === "top"
                columns: 4
                spacing: 8
                readonly property real side: (ntpCol.width - 3 * spacing) / 4
                Repeater {
                    model: ntp.sites
                    delegate: Item {
                        width: tiles.side
                        height: tiles.side + 22
                        SiteTile {
                            width: tiles.side
                            height: tiles.side
                            host: modelData.host
                        }
                        Text {
                            y: tiles.side + 4
                            width: parent.width
                            horizontalAlignment: Text.AlignHCenter
                            text: modelData.host
                            color: Universal.foreground
                            font.pixelSize: 11
                            elide: Text.ElideRight
                        }
                        TapArea { anchors.fill: parent; onTapped: tab.load(modelData.url) }
                    }
                }
            }
        }
    }
}
