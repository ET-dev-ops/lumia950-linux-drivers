// lumia-browser: the window, the tabs, the address bar at the bottom and the pages over it (see lumia-browser for
// what was taken from Windows 10 Mobile's Edge).
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import QtWebEngine 1.10
import Metro 1.0

ApplicationWindow {
    id: win
    title: current && !current.blank && current.view.title ? current.view.title : "Browser"
    width: 360
    height: 640
    visible: true
    font.family: "Noto Sans"

    // settings (Settings page)
    property string theme: lumia.setting("theme", "system")
    property string site: lumia.setting("site", "mobile")
    property string newTabWith: lumia.setting("newTab", "top")
    property string engine: lumia.setting("engine", "bing")
    readonly property bool dark: theme === "dark" || (theme === "system" && lumia.dark)
    Universal.theme: dark ? Universal.Dark : Universal.Light
    Universal.accent: lumia.accent
    color: Universal.background

    property var tabs: []
    property var current: null
    property string baseUA: ""
    property bool fullScreen: false
    property bool editing: false
    property bool finding: false
    property int findCount: 0
    property int findActive: 0
    readonly property var normalTabs: tabs.filter(function (t) { return !t.priv })
    readonly property var privateTabs: tabs.filter(function (t) { return t.priv })

    function set(key, value) {
        lumia.setSetting(key, value)
        if (key === "theme") theme = value
        else if (key === "newTab") newTabWith = value
        else if (key === "engine") engine = value
        else if (key === "site") {
            site = value
            applyUA()
            if (current && !current.blank)
                current.view.reload()
        }
    }
    function applyUA() {
        var ua = browser.userAgent(baseUA, site === "desktop")
        normalProfile.httpUserAgent = ua
        privateProfile.httpUserAgent = ua
    }

    // ---- tabs
    function newTab(priv, url, background) {
        var t = tabComponent.createObject(stage, {priv: priv, profile: priv ? privateProfile : normalProfile})
        tabs = tabs.concat([t])
        if (url)
            t.load(url)
        if (!background)
            select(t)
        return t
    }
    function select(t) {
        if (current && current !== t)
            current.capture()
        for (var i = 0; i < tabs.length; i++)
            tabs[i].visible = tabs[i] === t
        current = t
        stopFind()
        saveSession()
    }
    function closeTab(t) {
        var i = tabs.indexOf(t)
        if (i < 0)
            return
        var rest = tabs.slice()
        rest.splice(i, 1)
        tabs = rest
        if (current === t) {
            current = null
            var same = rest.filter(function (x) { return x.priv === t.priv })
            var next = same.length ? same[Math.min(i, same.length - 1)] : rest.length ? rest[rest.length - 1] : null
            if (next)
                select(next)
            else
                newTab(false, "", false)
        }
        t.destroy()
        saveSession()
    }
    function closeAll(priv) {
        var keep = tabs.filter(function (x) { return x.priv !== priv })
        var gone = tabs.filter(function (x) { return x.priv === priv })
        tabs = keep
        if (current && current.priv === priv) {
            current = null
            if (keep.length)
                select(keep[keep.length - 1])
            else
                newTab(false, "", false)
        }
        for (var i = 0; i < gone.length; i++)
            gone[i].destroy()
        saveSession()
    }
    function saveSession() {
        var urls = [], cur = 0
        for (var i = 0; i < tabs.length; i++) {
            if (tabs[i].priv)
                continue
            if (tabs[i] === current)
                cur = urls.length
            urls.push(tabs[i].blank ? "" : tabs[i].address)
        }
        browser.saveSession(urls, cur)
    }
    function open(text) {
        var u = browser.urlFor(text, engine)
        if (!u) {
            newTab(false, "", false)
            return
        }
        if (current && current.blank && !current.priv)
            current.load(u)
        else
            newTab(false, u, false)
    }
    function go(text) {
        var u = browser.urlFor(text, engine)
        if (!u)
            return
        stopEditing()
        current.load(u)
        current.view.forceActiveFocus()
    }
    function goBack() {
        if (pages.depth > 0) closePage()
        else if (menu.open) menu.open = false
        else if (editing) stopEditing()
        else if (finding) stopFind()
        else if (fullScreen) current.view.triggerWebAction(WebEngineView.ExitFullScreen)
        else if (current && current.view.canGoBack) current.view.goBack()
    }
    function setFullScreen(on) {
        fullScreen = on
        if (on)
            win.showFullScreen()
        else
            win.showMaximized()
    }
    function featureName(f) {
        switch (f) {
        case WebEngineView.Geolocation: return "your location"
        case WebEngineView.MediaAudioCapture: return "the microphone"
        case WebEngineView.MediaVideoCapture: return "the camera"
        case WebEngineView.MediaAudioVideoCapture: return "the camera and microphone"
        case WebEngineView.Notifications: return "notifications"
        default: return "the screen"
        }
    }

    // ---- address box and find bar
    function startEditing() {
        menu.open = false
        editing = true
        editField.text = current && !current.blank ? current.address : ""
        editField.selectAll()
        editField.forceActiveFocus()
    }
    function stopEditing() {
        editing = false
        editField.focus = false
    }
    function startFind() {
        menu.open = false
        finding = true
        findField.forceActiveFocus()
    }
    function stopFind() {
        if (!finding)
            return
        finding = false
        findCount = 0
        if (current)
            current.view.findText("")
    }

    // ---- the strip over the bar: a note, or a download
    property string notice: ""
    property string noticeAction: ""
    property var noticeAct: null
    function showNotice(text, action, act) {
        notice = text
        noticeAction = action || ""
        noticeAct = act || null
        noticeTimer.restart()
    }
    Timer {
        id: noticeTimer
        interval: 6000
        onTriggered: win.notice = ""
    }

    property var downloadsActive: []            // [{item, id, path}]
    property var dl: downloadsActive.length ? downloadsActive[downloadsActive.length - 1].item : null
    function startDownload(item, priv) {
        var name = browser.downloadName(item.downloadFileName)
        item.downloadDirectory = browser.downloadDir
        item.downloadFileName = name
        item.accept()
        var path = browser.downloadDir + "/" + name
        var id = priv ? 0 : browser.downloadStarted(path, item.url.toString())
        downloadsActive = downloadsActive.concat([{item: item, id: id, path: path, name: name}])
    }
    function finishDownload(item) {
        var rec = null, rest = []
        for (var i = 0; i < downloadsActive.length; i++)
            if (downloadsActive[i].item === item) rec = downloadsActive[i]
            else rest.push(downloadsActive[i])
        downloadsActive = rest
        if (!rec)
            return
        var state = item.state === WebEngineDownloadItem.DownloadCompleted ? "done"
                  : item.state === WebEngineDownloadItem.DownloadCancelled ? "cancelled" : "failed"
        if (rec.id)
            browser.downloadFinished(rec.id, state, item.receivedBytes)
        if (state === "done")
            showNotice(rec.name + " downloaded", "Open", function () { lumia.openExternally(rec.path) })
        else if (state === "failed")
            showNotice(rec.name + " didn't download: " + item.interruptReasonString, "", null)
    }

    WebEngineProfile {
        id: normalProfile
        // offTheRecord must be said: a WebEngineProfile made in QML starts off the record, and a storageName set
        // afterwards doesn't change that (Qt 5.15). Without it no cookie reached the disk and every sign-in was
        // gone at the next start (2026-12-25: the profile folder held only databases-off-the-record).
        offTheRecord: false
        storageName: "lumia-browser"
        persistentCookiesPolicy: WebEngineProfile.AllowPersistentCookies
        persistentStoragePath: browser.profileDir
        cachePath: browser.cacheDir
        onDownloadRequested: function (download) { win.startDownload(download, false) }
        onDownloadFinished: function (download) { win.finishDownload(download) }
    }
    WebEngineProfile {
        id: privateProfile
        offTheRecord: true
        onDownloadRequested: function (download) { win.startDownload(download, true) }
        onDownloadFinished: function (download) { win.finishDownload(download) }
    }
    Component {
        id: tabComponent
        BrowserTab {}
    }
    Connections {
        target: browser
        function onOpenRequested(text) {
            if (win.visibility === Window.Minimized || win.visibility === Window.Hidden)
                win.showMaximized()
            win.raise()
            win.requestActivate()
            win.open(text)
        }
    }

    Component.onCompleted: {
        baseUA = normalProfile.httpUserAgent
        applyUA()
        lumia.note("engine: " + baseUA)
        lumia.note("profile: off the record " + normalProfile.offTheRecord + ", cookies policy "
                   + normalProfile.persistentCookiesPolicy + ", storage " + normalProfile.persistentStoragePath)
        var s = browser.session
        if (s.tabs && s.tabs.length) {
            for (var i = 0; i < s.tabs.length; i++)
                newTab(false, s.tabs[i], true)
            select(tabs[Math.min(s.current || 0, tabs.length - 1)])
        } else {
            newTab(false, "", false)
        }
    }

    Shortcut { sequences: ["Alt+Left", "Back"]; onActivated: win.goBack() }
    Shortcut { sequence: "Alt+Right"; onActivated: if (current) current.view.goForward() }
    Shortcut { sequences: ["Ctrl+L", "F6"]; onActivated: win.startEditing() }
    Shortcut { sequence: "Ctrl+T"; onActivated: win.newTab(false, "", false) }
    Shortcut { sequence: "Ctrl+Shift+N"; onActivated: win.newTab(true, "", false) }
    Shortcut { sequence: "Ctrl+W"; onActivated: if (current) win.closeTab(current) }
    Shortcut { sequence: "Ctrl+F"; onActivated: win.startFind() }
    Shortcut { sequences: ["F5", "Ctrl+R"]; onActivated: if (current) current.view.reload() }

    // ---- the page
    Item {
        id: stage
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: win.fullScreen ? parent.bottom : bottomArea.top
    }
    MouseArea {                         // while typing an address or with the menu open, a tap on the page closes
        anchors.fill: stage
        visible: win.editing || menu.open
        z: 5
        onClicked: { win.stopEditing(); menu.open = false }
    }

    Column {
        id: bottomArea
        anchors.bottom: parent.bottom
        width: parent.width
        visible: !win.fullScreen
        z: 10

        Rectangle {                     // suggestions while typing an address
            width: parent.width
            height: win.editing ? sugg.height : 0
            visible: height > 0
            color: Universal.background
            Column {
                id: sugg
                width: parent.width
                Repeater {
                model: win.editing ? browser.suggest(editField.text) : []
                delegate: Item {
                    width: sugg.width
                    height: 52
                    Glyph {
                        x: 12
                        anchors.verticalCenter: parent.verticalCenter
                        size: 18
                        name: modelData.kind === "favorite" ? "bookmarks,rating" : "clock,view-history"
                        color: Universal.baseMediumColor
                    }
                    Column {
                        x: 44
                        width: parent.width - 56
                        anchors.verticalCenter: parent.verticalCenter
                        Text {
                            width: parent.width
                            text: modelData.title
                            color: Universal.foreground
                            font.pixelSize: 15
                            elide: Text.ElideRight
                        }
                        Text {
                            width: parent.width
                            text: modelData.url
                            color: Universal.accent
                            font.pixelSize: 12
                            elide: Text.ElideRight
                        }
                    }
                    TapArea {
                        anchors.fill: parent
                        // stopEditing() empties this list and destroys this row: take what's needed first
                        // (it logged "win is not defined" and loaded nothing, 2026-12-25).
                        onTapped: { var w = win, u = modelData.url; w.stopEditing(); w.current.load(u) }
                    }
                }
                }
            }
        }
        Banner {
            id: noticeBanner
            text: win.dl ? "Downloading " + win.dl.downloadFileName + "  "
                           + (win.dl.totalBytes > 0 ? Math.round(100 * win.dl.receivedBytes / win.dl.totalBytes) + "%"
                                                    : Math.round(win.dl.receivedBytes / 1024) + " KB")
                         : win.notice
            actionText: win.dl ? "Cancel" : win.noticeAction
            onAction: {
                if (win.dl)
                    win.dl.cancel()
                else if (win.noticeAct)
                    win.noticeAct()
                win.notice = ""
            }
        }
        BrowserMenu {
            id: menu
            width: parent.width
        }
        Rectangle {
            id: bar
            width: parent.width
            height: 48
            color: Universal.chromeMediumColor

            Rectangle {                 // the page's progress along the top of the bar
                height: 2
                width: win.current ? parent.width * win.current.view.loadProgress / 100 : 0
                visible: win.current && win.current.view.loading
                color: Universal.accent
            }
            Row {
                anchors.fill: parent
                visible: !win.editing && !win.finding
                Item {
                    width: 44
                    height: 48
                    enabled: win.current && win.current.view.canGoBack
                    opacity: enabled ? 1 : 0.35
                    Glyph { anchors.centerIn: parent; size: 20; name: "go-previous" }
                    TapArea { anchors.fill: parent; onTapped: win.current.view.goBack() }
                }
                Rectangle {
                    id: box
                    width: parent.width - 44 * 3
                    height: 34
                    anchors.verticalCenter: parent.verticalCenter
                    color: Universal.chromeLowColor
                    border.color: Universal.chromeHighColor
                    border.width: 1
                    readonly property bool secure: win.current && win.current.address.indexOf("https://") === 0
                    Glyph {
                        id: lock
                        x: 8
                        anchors.verticalCenter: parent.verticalCenter
                        size: 14
                        visible: box.secure
                        name: "object-locked,lock,security-high"
                        color: Universal.baseMediumColor
                    }
                    Text {
                        anchors.left: box.secure ? lock.right : parent.left
                        anchors.leftMargin: 8
                        anchors.right: reload.left
                        anchors.verticalCenter: parent.verticalCenter
                        text: win.current && !win.current.blank ? browser.displayUrl(win.current.address)
                                                                : "Search or enter web address"
                        color: win.current && !win.current.blank ? Universal.foreground : Universal.baseMediumColor
                        font.pixelSize: 15
                        elide: Text.ElideRight
                    }
                    TapArea { anchors.fill: parent; wash: false; onTapped: win.startEditing() }
                    Item {
                        id: reload
                        anchors.right: parent.right
                        width: 36
                        height: parent.height
                        visible: win.current && !win.current.blank
                        Glyph {
                            anchors.centerIn: parent
                            size: 16
                            name: win.current && win.current.view.loading ? "process-stop" : "view-refresh"
                        }
                        TapArea {
                            anchors.fill: parent
                            onTapped: win.current.view.loading ? win.current.view.stop() : win.current.view.reload()
                        }
                    }
                }
                Item {
                    width: 44
                    height: 48
                    Rectangle {
                        anchors.centerIn: parent
                        width: 22
                        height: 20
                        color: "transparent"
                        border.color: win.current && win.current.priv ? Universal.accent : Universal.foreground
                        border.width: 1.5
                        Text {
                            anchors.centerIn: parent
                            text: win.tabs.length
                            color: Universal.foreground
                            font.pixelSize: 11
                        }
                    }
                    TapArea { anchors.fill: parent; onTapped: win.showTabs() }
                }
                Item {
                    width: 44
                    height: 48
                    Row {
                        anchors.centerIn: parent
                        spacing: 4
                        Repeater {
                            model: 3
                            Rectangle { width: 3.5; height: 3.5; radius: 1.75; color: Universal.foreground }
                        }
                    }
                    TapArea { anchors.fill: parent; onTapped: menu.open = !menu.open }
                }
            }
            Row {                       // typing an address
                anchors.fill: parent
                visible: win.editing
                TextField {
                    id: editField
                    width: parent.width - 44
                    anchors.verticalCenter: parent.verticalCenter
                    placeholderText: "Search or enter web address"
                    inputMethodHints: Qt.ImhUrlCharactersOnly | Qt.ImhNoAutoUppercase | Qt.ImhNoPredictiveText
                    onAccepted: win.go(text)
                    Keys.onEscapePressed: win.stopEditing()
                }
                Item {
                    width: 44
                    height: 48
                    Glyph { anchors.centerIn: parent; size: 18; name: "window-close" }
                    TapArea { anchors.fill: parent; onTapped: win.stopEditing() }
                }
            }
            Row {                       // find on page
                anchors.fill: parent
                visible: win.finding
                TextField {
                    id: findField
                    width: parent.width - 44 * 3 - countText.width
                    anchors.verticalCenter: parent.verticalCenter
                    placeholderText: "Enter text to search"
                    onTextChanged: if (win.current) win.current.view.findText(text)
                    onAccepted: if (win.current) win.current.view.findText(text)
                    Keys.onEscapePressed: win.stopFind()
                }
                Text {
                    id: countText
                    width: findField.text ? implicitWidth + 12 : 0
                    height: 48
                    verticalAlignment: Text.AlignVCenter
                    horizontalAlignment: Text.AlignHCenter
                    text: findField.text ? (win.findCount ? win.findActive + "/" + win.findCount : "0") : ""
                    color: Universal.baseMediumColor
                    font.pixelSize: 13
                }
                Item {
                    width: 44
                    height: 48
                    Glyph { anchors.centerIn: parent; size: 18; name: "go-up,arrow-up" }
                    TapArea {
                        anchors.fill: parent
                        onTapped: win.current.view.findText(findField.text, WebEngineView.FindBackward)
                    }
                }
                Item {
                    width: 44
                    height: 48
                    Glyph { anchors.centerIn: parent; size: 18; name: "go-down,arrow-down" }
                    TapArea { anchors.fill: parent; onTapped: win.current.view.findText(findField.text) }
                }
                Item {
                    width: 44
                    height: 48
                    Glyph { anchors.centerIn: parent; size: 18; name: "window-close" }
                    TapArea { anchors.fill: parent; onTapped: win.stopFind() }
                }
            }
        }
    }

    // ---- pages over the browser: tabs, the hub, settings
    function closePage() {          // StackView keeps its last item: clear() takes it off
        if (pages.depth > 1)
            pages.pop()
        else
            pages.clear()
    }
    function showTabs() {
        menu.open = false
        if (current)
            current.capture()
        pages.push(tabsPage)
    }
    function showHub(index) {
        menu.open = false
        pages.push(hubPage, {startIndex: index})
    }
    StackView {
        id: pages
        anchors.fill: parent
        visible: depth > 0
        z: 100
        focus: depth > 0
        Keys.onEscapePressed: win.goBack()
    }
    Component { id: tabsPage; TabsPage {} }
    Component { id: hubPage; HubPage {} }
    Component { id: settingsPage; SettingsPage {} }
    Component { id: clearPage; ClearDataPage {} }

    // ---- test run (lumia_apps.TestRun)
    readonly property string probeScript: "JSON.stringify({width: innerWidth, height: innerHeight, " +
        "scale: devicePixelRatio, touch: 'ontouchstart' in window, points: navigator.maxTouchPoints, " +
        "webgl: !!document.createElement('canvas').getContext('webgl'), ua: navigator.userAgent})"
    // Every window state change goes to the log: minimizing ended the browser on the phone (2026-12-25, a
    // segfault with YouTube open), and the log shows what came just before.
    onVisibilityChanged: console.log("window: " + ["hidden", "auto", "windowed", "minimized", "maximized",
                                                   "full screen"][visibility] + " (" + visibility + ")")
    Timer {                     // the test run's "minimize" step: back after 2.5 s, before its screenshot
        id: restoreTimer
        interval: 2500
        onTriggered: { win.showMaximized(); win.raise(); win.requestActivate() }
    }
    readonly property string testPage: "<!DOCTYPE html><html><head><meta name='viewport' " +
        "content='width=device-width, initial-scale=1'><title>Browser test page</title><style>" +
        "body{font-family:sans-serif;margin:16px;line-height:1.4}h1{font-size:26px;font-weight:300}" +
        "input{font-size:16px;width:90%}</style></head><body><h1>Browser test page</h1><p id='o'></p>" +
        "<p>A Lumia 950 on Linux. Find on page looks for the word Lumia here, and Lumia here.</p>" +
        "<p><input placeholder='A text box'></p><p><a href='https://example.org/'>A link</a></p>" +
        "<canvas id='c' width='300' height='90'></canvas><br><video id='v' width='300' height='90' muted " +
        "playsinline></video>" +
        "<script>document.getElementById('o').textContent='Width ' + innerWidth + ' px at scale ' + " +
        "devicePixelRatio + ', touch ' + ('ontouchstart' in window);" +
        // a moving canvas, and a video made from it (no file, no download): the minimize step runs over both
        "var c=document.getElementById('c'),x=c.getContext('2d'),t=0;function f(){t++;" +
        "x.fillStyle='hsl('+(t%360)+',60%,40%)';x.fillRect(0,0,300,90);x.fillStyle='#fff';" +
        "x.font='24px sans-serif';x.fillText('frame '+t,16,55);requestAnimationFrame(f)}f();" +
        "try{var v=document.getElementById('v');v.srcObject=c.captureStream(30);v.play().catch(function(e)" +
        "{console.log('test page: video '+e)})}catch(e){console.log('test page: video '+e)}" +
        "document.addEventListener('visibilitychange',function(){console.log('test page: '+" +
        "document.visibilityState+' at frame '+t)})</script></body></html>"
    function testStep(step) {
        switch (step) {
        case "newtab": break
        // A data: address, not loadHtml(): after loadHtml() WebEngineView.url stays empty (Qt 5.15), so the tab
        // counted as blank and kept its new tab page on top (first browser run on the phone, 2026-12-24).
        case "page": current.load("data:text/html;charset=utf-8," + encodeURIComponent(testPage)); break
        case "minimize": win.showMinimized(); restoreTimer.start(); break
        case "menu": menu.open = true; break
        case "find": menu.open = false; startFind(); findField.text = "Lumia"; break
        case "favorite": stopFind(); browser.addFavorite(current.address, current.view.title)
            browser.addReading(current.address, current.view.title); showNotice("Added to favorites", "", null); break
        case "address": startEditing(); editField.text = "lu"; break
        case "tabs": stopEditing(); newTab(false, "", true); showTabs(); break
        case "private": pages.clear(); newTab(true, "", false); break
        case "hub-favorites": showHub(0); break
        case "hub-history": pages.currentItem.index = 2; break
        case "hub-downloads": pages.currentItem.index = 3; break
        case "settings": pages.clear(); pages.push(settingsPage); break
        case "clear": pages.push(clearPage); break
        case "main": pages.clear(); select(tabs[0]); break
        }
        return true
    }
}
