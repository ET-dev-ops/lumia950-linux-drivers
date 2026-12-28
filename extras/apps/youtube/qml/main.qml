// lumia-youtube: the window, myTube's top bar (and on Home its pivot, in the same coloured band), YouTube's mobile
// site under it in one web view, and the pages over it: Account, Favorites, Settings, About. See lumia-youtube for
// what was taken from myTube.
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import QtWebEngine 1.10
import Metro 1.0

ApplicationWindow {
    id: win
    title: "YouTube"
    width: 360
    height: 640
    visible: true
    font.family: "Noto Sans"

    // settings (Settings page; youtube.setting keeps them, in memory only during a test run)
    property string bgMode: youtube.setting("background", "system")   // not "background": ApplicationWindow's is FINAL
    property string schemeName: youtube.setting("scheme", "default")
    property bool backgroundPlay: youtube.setting("backgroundPlay", true)
    property bool youtubeBars: youtube.setting("youtubeBars", false)
    readonly property bool dark: bgMode === "dark" || (bgMode !== "light" && lumia.dark)
    // myTube's brushes for this scheme: topBar, topBarFg, topBarSecondary, topBarBorder, page, fg, subtle, pane,
    // appBar, appBarFg, accent, separator
    readonly property var pal: youtube.scheme(schemeName, dark, "" + lumia.accent)
    Universal.theme: dark ? Universal.Dark : Universal.Light
    Universal.accent: pal.accent
    Universal.foreground: pal.fg
    Universal.background: pal.page
    color: pal.page

    // where the app is
    property bool home: true                // Home: the pivot shows (Watch this, Subscriptions, Account)
    property int pivot: 0
    property string sectionTitle: ""        // the top bar's title off Home
    property bool searching: false
    property bool fullScreen: false
    property bool crashed: false
    property string baseUA: ""
    readonly property var account: youtube.account
    readonly property bool accountShown: home && pivot === 2 && pages.depth === 0
    readonly property string pageTitle: pages.depth > 0 && pages.currentItem ? pages.currentItem.title
                                        : home ? "Home" : sectionTitle
    readonly property bool canBack: pages.depth > 0 || searching || view.canGoBack || !home || pivot !== 0

    function alpha(c, a) {                  // colour C (a "#AARRGGBB" string or a color) at opacity A
        var q = Qt.darker(c, 1.0)
        return Qt.rgba(q.r, q.g, q.b, a)
    }
    function set(key, value) {
        youtube.setSetting(key, value)
        if (key === "background") bgMode = value
        else if (key === "scheme") schemeName = value
        else if (key === "backgroundPlay") backgroundPlay = value
        else if (key === "youtubeBars") { youtubeBars = value; view.reload() }
    }

    // ---- going places
    function load(url, label) {
        crashed = false
        view.url = lumia.testRun && url.indexOf("data:") !== 0 ? testPage(label || url) : url
    }
    function closePages() {
        if (pages.depth > 0)
            pages.clear()
        moreMenu.close()
    }
    function showPivot(i) {
        closePages()
        stopSearch()
        home = true
        pivot = i
        var want = i === 1 ? "subscriptions" : i === 0 ? "home" : ""
        if (want && youtube.pageKind(view.url.toString())[0] !== want)
            load(youtube.sectionUrl(want), youtube.sectionTitle(want))
    }
    function openSection(name) {                // Account's rows
        closePages()
        stopSearch()
        home = false
        sectionTitle = youtube.sectionTitle(name)
        load(youtube.sectionUrl(name), sectionTitle)
    }
    function openUrl(url, title) {
        closePages()
        stopSearch()
        home = false
        sectionTitle = title
        load(url, title)
    }
    function open(kind, url) {                  // a start's argument (youtube.openRequested)
        if (win.visibility === Window.Minimized || win.visibility === Window.Hidden)
            win.showMaximized()
        win.raise()
        win.requestActivate()
        if (kind === "external")
            lumia.openExternally(url)
        else if (kind === "search")
            openUrl(url, "Search")
        else if (kind === "page")
            openUrl(url, youtube.pageKind(url)[1] || "YouTube")
    }
    function search(text) {
        if (text.trim() !== "")
            openUrl(youtube.searchUrl(text), "Search")
    }
    function startSearch() {
        closePages()
        searching = true
        searchField.text = ""
        searchField.forceActiveFocus()
    }
    function stopSearch() {
        searching = false
        searchField.focus = false
    }
    function openFavorites() { closePages(); pages.push(favoritesPage) }
    function openSettings(tab) { closePages(); pages.push(settingsPage, {tab: tab || 0}) }
    function openAbout() { closePages(); pages.push(aboutPage) }
    function signIn() { openUrl(youtube.signInUrl, "Sign in") }
    function addAccount() { openUrl(youtube.addAccountUrl, "Add account") }
    function signOut() { openUrl(youtube.signOutUrl, "Sign out") }
    function goBack() {
        if (moreMenu.opened) moreMenu.close()
        else if (searching) stopSearch()
        else if (pages.depth > 1) pages.pop()
        else if (pages.depth === 1) pages.clear()         // StackView's pop() keeps its last page
        else if (fullScreen) view.triggerWebAction(WebEngineView.ExitFullScreen)
        else if (home && pivot === 2) showPivot(0)
        else if (view.canGoBack) view.goBack()
        else if (!home || pivot !== 0) showPivot(0)
    }
    // the top bar follows the page (YouTube's site changes pages itself; Back goes through them)
    function syncBar(u) {
        var k = youtube.pageKind(u)
        if (k[0] === "home" || k[0] === "subscriptions") {
            home = true
            if (pivot !== 2)
                pivot = k[0] === "home" ? 0 : 1
        } else if (k[0] !== "") {
            home = false
            sectionTitle = youtube.sectionTitle(k[0])
        } else if (k[1] !== "") {
            home = false
            sectionTitle = k[1]
        }
    }
    function setFullScreen(on) {
        fullScreen = on
        if (on)
            win.showFullScreen()
        else
            win.showMaximized()
    }

    // ---- a strip for short news ("Link copied")
    property string notice: ""
    function showNotice(text) {
        notice = text
        noticeTimer.restart()
    }
    Timer {
        id: noticeTimer
        interval: 4000
        onTriggered: win.notice = ""
    }

    // ---- page scripts
    // Background play: YouTube's mobile site pauses when the page becomes hidden (a minimized window, a phone's
    // screen going off). This keeps the Page Visibility API at "visible" and stops the visibilitychange events
    // before the site's own listeners; window.__lumiaRealHidden() still tells the truth (the test run logs it).
    WebEngineScript {
        id: visibleScript
        name: "lumia-youtube-visible"
        injectionPoint: WebEngineScript.DocumentCreation
        worldId: WebEngineScript.MainWorld
        runOnSubframes: true
        sourceCode: "(function(){if(window.__lumiaVisible)return;window.__lumiaVisible=true;" +
            "var D=Document.prototype,real=Object.getOwnPropertyDescriptor(D,'hidden');window.__lumiaBlocked=0;" +
            "window.__lumiaRealHidden=function(){try{return real.get.call(document)}catch(e){return null}};" +
            "try{Object.defineProperty(D,'hidden',{get:function(){return false},configurable:true});" +
            "Object.defineProperty(D,'visibilityState',{get:function(){return 'visible'},configurable:true});" +
            "Object.defineProperty(D,'webkitHidden',{get:function(){return false},configurable:true});" +
            "Object.defineProperty(D,'webkitVisibilityState',{get:function(){return 'visible'}," +
            "configurable:true})}catch(e){}" +
            "var stop=function(e){window.__lumiaBlocked++;e.stopImmediatePropagation()};" +
            "['visibilitychange','webkitvisibilitychange'].forEach(function(t){" +
            "window.addEventListener(t,stop,true);document.addEventListener(t,stop,true)})})();"
    }
    // myTube's bar replaces YouTube's own top bar and tab bar (Settings > General brings them back).
    WebEngineScript {
        id: barsScript
        name: "lumia-youtube-bars"
        injectionPoint: WebEngineScript.DocumentCreation
        worldId: WebEngineScript.MainWorld
        sourceCode: "(function(){if(!/(^|\\.)youtube\\.com$/.test(location.hostname))return;" +
            "var css='ytm-mobile-topbar-renderer,ytm-pivot-bar-renderer{display:none!important}';" +
            "function add(){var r=document.documentElement;if(!r)return setTimeout(add,20);" +
            "if(document.getElementById('lumia-youtube-bars'))return;var s=document.createElement('style');" +
            "s.id='lumia-youtube-bars';s.textContent=css;r.appendChild(s)}add()})();"
    }
    readonly property string accountProbe: "(function(){try{var c=window.ytcfg,li=null;" +
        "if(c&&c.get){li=c.get('LOGGED_IN');if(li===undefined)li=null}" +
        "var im=document.querySelector('ytm-topbar-menu-button-renderer img,ytm-profile-icon img');" +
        "return JSON.stringify({loggedIn:li,avatar:im&&im.src?im.src:''})}catch(e){return JSON.stringify(" +
        "{error:''+e})}})()"
    readonly property string visibilityProbe: "JSON.stringify({hidden:document.hidden,state:" +
        "document.visibilityState,realHidden:window.__lumiaRealHidden?window.__lumiaRealHidden():null," +
        "blocked:window.__lumiaBlocked||0})"

    WebEngineProfile {
        id: ytProfile
        // offTheRecord must be said: a WebEngineProfile made in QML starts off the record (lumia-browser found
        // every sign-in gone at the next start without it, 2026-12-25).
        offTheRecord: false
        storageName: "lumia-youtube"
        persistentCookiesPolicy: WebEngineProfile.AllowPersistentCookies
        persistentStoragePath: youtube.profileDir
        cachePath: youtube.cacheDir
    }

    Connections {
        target: youtube
        function onOpenRequested(kind, url) { win.open(kind, url) }
    }
    Component.onCompleted: {
        baseUA = ytProfile.httpUserAgent
        ytProfile.httpUserAgent = youtube.userAgent(baseUA)
        lumia.note("engine: " + baseUA)
        lumia.note("profile: off the record " + ytProfile.offTheRecord + ", storage " + ytProfile.persistentStoragePath
                   + "; background play " + backgroundPlay + ", dark pages " + youtube.forcedDark)
        if (!view.url.toString())
            load(youtube.sectionUrl("home"), "Watch this")
    }
    // Every window state change goes to the log, with whether a page may play on (background play).
    onVisibilityChanged: console.log("window: " + ["hidden", "auto", "windowed", "minimized", "maximized",
                                                   "full screen"][visibility] + " (" + visibility + ")"
                                     + (visibility === Window.Minimized ? "; background play "
                                        + backgroundPlay : ""))

    Shortcut { sequences: ["Alt+Left", "Back", "Escape"]; onActivated: win.goBack() }
    Shortcut { sequences: ["F5", "Ctrl+R"]; onActivated: view.reload() }
    Shortcut { sequences: ["Ctrl+F", "Ctrl+K"]; onActivated: win.startSearch() }

    // ---- the top bar: Home, the title, Search, the account; on Home the pivot under it in the same band
    Rectangle {
        id: topBar
        width: parent.width
        height: visible ? 48 + (pivotRow.visible ? 44 : 0) : 0
        visible: !win.fullScreen
        color: win.pal.topBar
        z: 10

        Row {
            id: barLeft
            x: 4
            height: 48
            Item {
                width: win.canBack ? 40 : 0
                height: 48
                visible: win.canBack
                Glyph {
                    anchors.centerIn: parent
                    size: 16
                    name: "go-previous,arrow-left"
                    color: win.pal.topBarFg
                }
                TapArea { anchors.fill: parent; onTapped: win.goBack() }
            }
            Item {
                width: 40
                height: 48
                Glyph {
                    anchors.centerIn: parent
                    size: 16
                    name: "go-home"
                    color: win.pal.topBarFg
                }
                TapArea { anchors.fill: parent; onTapped: win.showPivot(0) }
            }
        }
        Text {
            id: titleText
            visible: !win.searching
            anchors.left: barLeft.right
            anchors.leftMargin: 6
            anchors.right: barRight.left
            height: 48
            verticalAlignment: Text.AlignVCenter
            text: win.pageTitle.toUpperCase()
            color: win.pal.topBarFg
            font.pixelSize: 14
            font.weight: Font.Light
            elide: Text.ElideRight
        }
        TextField {
            id: searchField
            visible: win.searching
            anchors.left: barLeft.right
            anchors.leftMargin: 6
            anchors.right: barRight.left
            anchors.verticalCenter: titleText.verticalCenter
            height: 32
            placeholderText: "Search away!"
            placeholderTextColor: win.alpha(win.pal.topBarFg, 0.6)
            color: win.pal.topBarFg
            font.pixelSize: 14
            leftPadding: 0
            rightPadding: 0
            inputMethodHints: Qt.ImhNoPredictiveText
            background: Rectangle {
                color: "transparent"
                Rectangle {
                    anchors.bottom: parent.bottom
                    width: parent.width
                    height: 1
                    color: win.pal.topBarSecondary
                }
            }
            onAccepted: win.search(text)
        }
        Row {
            id: barRight
            anchors.right: parent.right
            height: 48
            Item {
                width: 44
                height: 48
                Glyph {
                    anchors.centerIn: parent
                    size: 16
                    name: "search,edit-find"
                    color: win.pal.topBarFg
                }
                TapArea {
                    anchors.fill: parent
                    onTapped: win.searching && searchField.text.trim() !== "" ? win.search(searchField.text)
                                                                              : win.startSearch()
                }
            }
            Item {
                width: 44
                height: 48
                AccountPicture {
                    anchors.centerIn: parent
                    size: 28
                    avatar: win.account.state === "in" ? win.account.avatar : ""
                    ring: win.pal.topBarFg
                }
                TapArea { anchors.fill: parent; onTapped: win.showPivot(2) }
            }
            Item {
                width: 36
                height: 48
                Text {
                    anchors.centerIn: parent
                    anchors.verticalCenterOffset: -5
                    text: "..."
                    color: win.pal.topBarFg
                    font.pixelSize: 20
                    font.letterSpacing: 2
                }
                TapArea {
                    anchors.fill: parent
                    onTapped: {
                        moreMenu.x = win.width - moreMenu.width - 4
                        moreMenu.y = 44
                        moreMenu.open()
                    }
                }
            }
        }

        Row {
            id: pivotRow
            visible: win.home && pages.depth === 0 && !win.searching
            x: 4
            y: 48
            height: 44
            Repeater {
                model: ["Watch this", "Subscriptions", "Account"]
                delegate: Text {
                    height: 44
                    leftPadding: 12
                    rightPadding: 12
                    verticalAlignment: Text.AlignVCenter
                    text: modelData
                    color: win.pal.topBarFg
                    opacity: index === win.pivot ? 1 : 0.5
                    Behavior on opacity { NumberAnimation { duration: 100 } }
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                    TapArea { anchors.fill: parent; wash: false; onTapped: win.showPivot(index) }
                }
            }
        }
        Rectangle {                     // the page's progress along the bar's foot
            anchors.bottom: parent.bottom
            height: 2
            width: parent.width * view.loadProgress / 100
            visible: view.loading && !win.accountShown
            color: win.pal.topBarFg
            opacity: 0.7
        }
        Rectangle {
            anchors.top: parent.bottom
            width: parent.width
            height: 1
            color: win.pal.topBarBorder
        }
    }

    Menu {
        id: moreMenu
        readonly property string address: view.url.toString()
        readonly property bool onYouTube: youtube.isYouTube(address)
        readonly property bool favorite: (youtube.favorites, onYouTube && youtube.isFavorite(address))
        MenuItem { text: "Refresh"; onTriggered: view.reload() }
        MenuItem {
            text: "Copy link"
            enabled: moreMenu.onYouTube
            onTriggered: { lumia.copyText(youtube.shareUrl(moreMenu.address)); win.showNotice("Link copied") }
        }
        MenuItem {
            text: moreMenu.favorite ? "Remove from favorites" : "Add to favorites"
            enabled: moreMenu.onYouTube
            onTriggered: {
                if (moreMenu.favorite) {
                    youtube.removeFavorite(moreMenu.address)
                    win.showNotice("Removed from favorites")
                } else {
                    youtube.addFavorite(moreMenu.address, view.title)
                    win.showNotice("Added to favorites")
                }
            }
        }
        MenuItem {
            text: "Open in browser"
            enabled: moreMenu.onYouTube
            onTriggered: lumia.openExternally(youtube.shareUrl(moreMenu.address))
        }
        MenuSeparator {}
        MenuItem { text: "Favorites"; onTriggered: win.openFavorites() }
        MenuItem { text: "Settings"; onTriggered: win.openSettings(0) }
        MenuItem { text: "About"; onTriggered: win.openAbout() }
    }

    // ---- YouTube's pages, and ours over them
    Item {
        id: stage
        anchors.top: topBar.bottom
        anchors.topMargin: win.fullScreen ? 0 : 1
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom

        WebEngineView {
            id: view
            anchors.fill: parent
            profile: ytProfile
            userScripts: win.backgroundPlay ? (win.youtubeBars ? [visibleScript] : [visibleScript, barsScript])
                                            : (win.youtubeBars ? [] : [barsScript])
            settings.fullScreenSupportEnabled: true
            settings.playbackRequiresUserGesture: false
            settings.touchIconsEnabled: false
            settings.dnsPrefetchEnabled: false
            settings.focusOnNavigationEnabled: true

            onNavigationRequested: function (request) {
                var u = request.url.toString()
                if (request.isMainFrame && !youtube.keepInside(u)) {
                    request.action = WebEngineNavigationRequest.IgnoreRequest
                    lumia.note("link to another site: to the browser")
                    lumia.openExternally(u)
                }
            }
            onNewViewRequested: function (request) {
                var u = request.requestedUrl.toString()
                if (youtube.keepInside(u))
                    view.url = u
                else
                    lumia.openExternally(u)
            }
            onUrlChanged: win.syncBar(url.toString())
            onFullScreenRequested: function (request) {
                win.setFullScreen(request.toggleOn)
                request.accept()
            }
            onLoadingChanged: function (info) {
                if (info.status === WebEngineView.LoadSucceededStatus) {
                    if (youtube.isYouTube(info.url.toString()))
                        view.runJavaScript(win.accountProbe, function (r) { youtube.accountProbe(r) })
                } else if (info.status === WebEngineView.LoadFailedStatus) {
                    lumia.note("load failed: " + info.errorString + " (" + info.errorDomain + " " + info.errorCode + ")")
                }
            }
            onJavaScriptConsoleMessage: function (level, message, line, source) {
                if (lumia.testRun && message.indexOf("test page:") === 0)
                    lumia.note(message)
            }
            onFeaturePermissionRequested: function (origin, feature) {
                grantFeaturePermission(origin, feature, false)
            }
            onRenderProcessTerminated: function (status, code) {
                if (status !== WebEngineView.NormalTerminationStatus) {
                    win.crashed = true
                    lumia.note("page process ended: status " + status + ", code " + code)
                }
            }
        }

        Rectangle {                     // the page's process ended
            anchors.fill: parent
            visible: win.crashed
            color: win.pal.page
            z: 2
            Column {
                anchors.centerIn: parent
                width: parent.width - 48
                spacing: 12
                Text {
                    width: parent.width
                    text: "This page stopped working."
                    color: win.pal.fg
                    font.pixelSize: 19
                    wrapMode: Text.Wrap
                }
                Button {
                    text: "Reload"
                    onClicked: { win.crashed = false; view.reload() }
                }
            }
        }

        AccountPane {
            anchors.fill: parent
            visible: win.accountShown
            z: 3
        }
        StackView {
            id: pages
            anchors.fill: parent
            visible: depth > 0
            z: 4
        }
        Banner {
            anchors.bottom: parent.bottom
            text: win.notice
            z: 5
        }
    }

    Component { id: favoritesPage; FavoritesPage {} }
    Component { id: settingsPage; SettingsPage {} }
    Component { id: aboutPage; AboutPage {} }

    // ---- test run: no YouTube page is loaded; each list shows a page made here, with a moving picture as video
    function testPage(label) {
        return "data:text/html;charset=utf-8," + encodeURIComponent(
            "<!DOCTYPE html><html><head><meta name='viewport' content='width=device-width'><title>" + label +
            "</title></head><body style='font-family:sans-serif;background:" + (dark ? "#181818;color:#eee" :
            "#f9f9f9;color:#111") + ";margin:16px'><h3>" + label + "</h3><p>Test page: the test run loads no " +
            "YouTube page.</p><canvas id='c' width='300' height='100'></canvas><br><video id='v' width='300' " +
            "height='100' muted playsinline></video><script>" +
            "var c=document.getElementById('c'),x=c.getContext('2d'),t=0,last='';function f(){t++;" +
            "x.fillStyle='hsl('+(t%360)+',60%,40%)';x.fillRect(0,0,300,100);x.fillStyle='#fff';" +
            "x.font='22px sans-serif';x.fillText('frame '+t,16,58);requestAnimationFrame(f)}f();" +
            "try{var v=document.getElementById('v');v.srcObject=c.captureStream(30);v.play().catch(function(e)" +
            "{console.log('test page: video '+e)})}catch(e){console.log('test page: video '+e)}" +
            "setInterval(function(){var s='hidden '+document.hidden+', real '+(window.__lumiaRealHidden?" +
            "window.__lumiaRealHidden():'n/a')+', blocked '+(window.__lumiaBlocked||0);if(s!==last){last=s;" +
            "console.log('test page: '+s+' at frame '+t)}},500)</script></body></html>")
    }
    Timer {                     // the "minimize" step: a probe while minimized, then back after 3 s
        id: restoreTimer
        interval: 3000
        onTriggered: {
            win.showMaximized()
            win.raise()
            win.requestActivate()
            view.runJavaScript(win.visibilityProbe, function (r) { lumia.note("visibility after: " + r) })
        }
    }
    Timer {
        id: minimizedProbe
        interval: 1500
        onTriggered: view.runJavaScript(win.visibilityProbe, function (r) { lumia.note("visibility minimized: " + r) })
    }
    function testStep(step) {
        switch (step) {
        case "home": showPivot(0); break
        case "minimize": win.showMinimized(); minimizedProbe.start(); restoreTimer.start(); break
        case "subscriptions": showPivot(1); break
        case "account": showPivot(2); break
        case "search": startSearch(); searchField.text = "lumia 950"; break
        case "section": openSection("watchlater"); break
        case "menu": moreMenu.x = win.width - moreMenu.width - 4; moreMenu.y = 44; moreMenu.open(); break
        case "favorites": moreMenu.close()
            youtube.addFavorite("https://m.youtube.com/watch?v=abcdefghijk", "Lumia 950 on Linux - YouTube")
            youtube.addFavorite("https://m.youtube.com/watch?v=bbbbbbbbbbb", "A song")
            openFavorites(); break
        case "settings": openSettings(0); break
        case "settings-theme": pages.currentItem.tab = 1; break
        case "settings-playback": pages.currentItem.tab = 2; break
        case "scheme": set("scheme", "classic2"); showPivot(0); break
        case "about": set("scheme", "default"); openAbout(); break
        case "main": showPivot(0); break
        }
        return true
    }
}
