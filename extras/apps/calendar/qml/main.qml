// lumia-calendar: the window, the date helpers every page uses, shared dialogs and the test run's steps (see
// lumia-calendar for what was taken from Windows 10 Mobile's Calendar).
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

ApplicationWindow {
    id: win
    title: "Calendar"
    width: 360
    height: 640
    visible: true
    color: Universal.background
    font.family: "Noto Sans"
    Universal.theme: lumia.dark ? Universal.Dark : Universal.Light
    Universal.accent: lumia.accent

    // ---- state: the view and the day it shows
    property string view: cal.setting("view", "agenda")
    property var day: midnightOf(new Date())
    property var today: midnightOf(new Date())
    property int firstDay: cal.setting("firstDay", -1) >= 0 ? cal.setting("firstDay", -1)
                                                              : Qt.locale().firstDayOfWeek % 7
    property bool weekNumbers: cal.setting("weekNumbers", false)
    property int workStart: cal.setting("workStart", 8)
    property int workEnd: cal.setting("workEnd", 17)
    readonly property string timeFormat: Qt.locale().timeFormat(Locale.ShortFormat).replace(":ss", "")
    readonly property bool hours12: timeFormat.indexOf("AP") >= 0 || timeFormat.indexOf("ap") >= 0
    readonly property var views: [
        {id: "agenda", text: "Agenda", icon: "view-calendar-agenda,view-calendar-list"},
        {id: "day", text: "Day", icon: "view-calendar-day"},
        {id: "threeday", text: "3 days", icon: "view-calendar-upcoming-days,view-calendar-workweek"},
        {id: "week", text: "Week", icon: "view-calendar-week"},
        {id: "month", text: "Month", icon: "view-calendar-month"},
        {id: "year", text: "Year", icon: "view-calendar,view-calendar-month"}
    ]

    Connections {
        target: cal
        function onSettingsChanged() {
            win.firstDay = cal.setting("firstDay", -1) >= 0 ? cal.setting("firstDay", -1) : Qt.locale().firstDayOfWeek % 7
            win.weekNumbers = cal.setting("weekNumbers", false)
            win.workStart = cal.setting("workStart", 8)
            win.workEnd = cal.setting("workEnd", 17)
        }
        function onMessage(text) { win.toast(text) }
    }
    Connections {
        target: lumia
        function onMessage(json) {          // a second start: lumia-calendar FILE.ics
            var args = JSON.parse(json)
            win.raise()
            win.requestActivate()
            for (var i = 0; i < args.length; i++)
                if (/\.ics$/i.test(args[i]) || args[i].indexOf("file://") === 0) {
                    cal.openFile(args[i])       // its importChanged opens the Import page
                    return
                }
        }
    }
    Connections {
        target: cal
        function onImportChanged() {
            if (cal.importing.events.length > 0 && stack.currentItem && stack.currentItem.objectName !== "import")
                openImport()
        }
    }
    Timer {                                 // a new day while the app is open
        interval: 60000
        running: true
        repeat: true
        onTriggered: {
            var t = midnightOf(new Date())
            if (t.getTime() !== win.today.getTime()) {
                if (sameDay(win.day, win.today))
                    win.day = t
                win.today = t
            }
        }
    }

    // ---- date helpers (local time; Unix seconds to and from the backend)
    function sec(d) { return Math.floor(d.getTime() / 1000) }
    function dateOf(s) { return new Date(s * 1000) }
    function midnightOf(d) { return new Date(d.getFullYear(), d.getMonth(), d.getDate()) }
    function addDays(d, n) { return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n) }
    function addMonths(d, n) {
        var x = new Date(d.getFullYear(), d.getMonth() + n, 1)
        var last = new Date(x.getFullYear(), x.getMonth() + 1, 0).getDate()
        return new Date(x.getFullYear(), x.getMonth(), Math.min(d.getDate(), last))
    }
    function sameDay(a, b) {
        return a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate()
    }
    function weekStart(d) { return addDays(midnightOf(d), -((d.getDay() - firstDay + 7) % 7)) }
    function timeText(s) {
        var t = Qt.formatTime(dateOf(s), timeFormat)
        return t
    }
    function hourText(h) {
        var d = new Date(2000, 0, 1, h)
        return hours12 ? Qt.formatTime(d, "h AP") : Qt.formatTime(d, "HH:mm")
    }
    function dayLabel(s) {                  // "Today", "Tomorrow", or "Monday, December 28"
        var d = dateOf(s)
        if (sameDay(d, today))
            return "Today"
        if (sameDay(d, addDays(today, 1)))
            return "Tomorrow"
        if (sameDay(d, addDays(today, -1)))
            return "Yesterday"
        return Qt.formatDate(d, d.getFullYear() === today.getFullYear() ? "dddd, MMMM d" : "dddd, MMMM d, yyyy")
    }
    function durationText(o) {
        var m = Math.round((o.end - o.start) / 60)
        if (o.allDay) {
            var days = Math.round((o.end - o.start) / 86400)
            return days > 1 ? days + " days" : "All day"
        }
        if (m < 60)
            return m + "m"
        if (m % 60 === 0)
            return (m / 60) + "h"
        return Math.floor(m / 60) + "h " + (m % 60) + "m"
    }
    function rangeText(o) {                 // "Monday, December 28, 2026 · 9:00 AM - 10:00 AM"
        var s = dateOf(o.start), e = dateOf(o.end)
        var fmt = "dddd, MMMM d, yyyy"
        if (o.allDay) {
            var last = addDays(midnightOf(e), -1)
            if (last <= s)
                return Qt.formatDate(s, fmt) + " · All day"
            return Qt.formatDate(s, "MMMM d") + " - " + Qt.formatDate(last, "MMMM d, yyyy") + " · All day"
        }
        if (sameDay(s, e) || o.end - o.start === 0)
            return Qt.formatDate(s, fmt) + " · " + timeText(o.start) + " - " + timeText(o.end)
        return Qt.formatDate(s, "MMM d") + ", " + timeText(o.start) + " - " + Qt.formatDate(e, "MMM d") + ", " +
                timeText(o.end)
    }
    function isoWeek(d) {                   // ISO 8601 week number
        var t = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()))
        var n = (t.getUTCDay() + 6) % 7
        t.setUTCDate(t.getUTCDate() - n + 3)
        var first = new Date(Date.UTC(t.getUTCFullYear(), 0, 4))
        return 1 + Math.round(((t - first) / 86400000 - 3 + (first.getUTCDay() + 6) % 7) / 7)
    }
    function shortDay(i) {                  // 0 Sunday .. 6 Saturday
        return Qt.locale().dayName(i, Locale.ShortFormat)
    }

    // ---- navigation
    function setView(v) {
        view = v
        cal.setSetting("view", v)
    }
    function goToday() { day = midnightOf(new Date()); today = day }
    function step(n) {                      // the header's arrows and swipes
        if (view === "day") day = addDays(day, n)
        else if (view === "threeday") day = addDays(day, 3 * n)
        else if (view === "week") day = addDays(day, 7 * n)
        else if (view === "month") day = addMonths(day, n)
        else if (view === "year") day = new Date(day.getFullYear() + n, day.getMonth(), 1)
        else day = addDays(day, 7 * n)
    }
    function openEvent(key) { stack.push(eventPage, {key: key}) }
    function editEvent(key, scope) { stack.push(editPage, {key: key, scope: scope}) }
    function newEvent(startSec, allDay) { stack.push(editPage, {key: "", startAt: startSec || 0, allDayNew: !!allDay}) }
    function openSettings() { stack.push(settingsPage) }
    function openSearch() { stack.push(searchPage) }
    function openAddCalendars() { stack.push(addPage) }
    function openImport() { stack.push(importPage) }
    function back() {
        var it = stack.currentItem
        if (it && typeof it.leave === "function" && !it.leave())
            return
        if (stack.depth > 1)
            stack.pop()
        else if (it.paneOpen)
            it.paneOpen = false
        else if (it.viewMenuOpen)
            it.viewMenuOpen = false
        else if (it.miniOpen)
            it.miniOpen = false
    }
    function toast(text) {
        toastBox.text = text
        toastBox.visible = true
        toastTimer.restart()
    }
    function askScope(key, action, then) {  // "Just this one" or "The whole series"
        scopeDialog.key = key
        scopeDialog.action = action
        scopeDialog.then = then
        scopeDialog.open()
    }
    function askDelete(key, scope, title) {
        deleteDialog.key = key
        deleteDialog.scope = scope
        deleteDialog.what = title
        deleteDialog.open()
    }
    function pickDate(d, then) {
        datePicker.value = d
        datePicker.then = then
        pickerMonth.month = d
        datePicker.open()
    }
    function pickTime(d, then) {
        timePicker.value = d
        timePicker.then = then
        timePicker.open()
    }

    StackView {
        id: stack
        anchors.fill: parent
        initialItem: calendarPage
        focus: true
        Keys.onEscapePressed: win.back()
        Keys.onBackPressed: win.back()
    }

    // the phone's keyboard shortcuts (the package's accelerator table)
    Shortcut { sequence: "Ctrl+N"; onActivated: if (stack.depth === 1) win.newEvent(0, false) }
    Shortcut { sequence: "Ctrl+Alt+1"; onActivated: win.setView("day") }
    Shortcut { sequence: "Ctrl+Alt+2"; onActivated: win.setView("threeday") }
    Shortcut { sequence: "Ctrl+Alt+3"; onActivated: win.setView("week") }
    Shortcut { sequence: "Ctrl+Alt+4"; onActivated: win.setView("month") }
    Shortcut { sequence: "Ctrl+G"; onActivated: if (stack.depth === 1) stack.get(0).miniOpen = !stack.get(0).miniOpen }
    Shortcut { sequence: "Ctrl+E"; onActivated: if (stack.depth === 1) win.openSearch() }

    Rectangle {                              // a short note over the command bar
        id: toastBox
        property alias text: toastText.text
        visible: false
        z: 90
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 48
        width: parent.width
        height: toastText.implicitHeight + 20
        color: Universal.chromeMediumColor
        Text {
            id: toastText
            x: 12
            width: parent.width - 24
            anchors.verticalCenter: parent.verticalCenter
            color: Universal.foreground
            font.pixelSize: 14
            wrapMode: Text.Wrap
        }
        Timer {
            id: toastTimer
            interval: 3500
            onTriggered: toastBox.visible = false
        }
    }

    Dialog {                                 // a repeating event: this one or the series
        id: scopeDialog
        property string key
        property string action
        property var then
        anchors.centerIn: parent
        width: parent.width - 24
        modal: true
        title: action === "delete" ? "Delete a repeating event" : "Edit a repeating event"
        Label {
            width: scopeDialog.availableWidth
            wrapMode: Text.Wrap
            text: scopeDialog.action === "delete" ? "Do you want to delete just this one, or the whole series?"
                                                  : "Do you want to change just this one, or the whole series?"
        }
        footer: Column {
            width: scopeDialog.width
            padding: 12
            spacing: 8
            Button {
                objectName: "justThisOne"
                width: parent.width - 24
                text: "Just this one"
                onClicked: { scopeDialog.close(); scopeDialog.then("one") }
            }
            Button {
                width: parent.width - 24
                text: "The whole series"
                onClicked: { scopeDialog.close(); scopeDialog.then("all") }
            }
            Button {
                width: parent.width - 24
                text: "Cancel"
                onClicked: scopeDialog.close()
            }
        }
    }

    Dialog {
        id: deleteDialog
        property string key
        property string scope: "all"
        property string what
        anchors.centerIn: parent
        width: parent.width - 24
        modal: true
        title: "Delete event?"
        Label {
            width: deleteDialog.availableWidth
            wrapMode: Text.Wrap
            text: (deleteDialog.what || "This event") + (deleteDialog.scope === "one"
                                                         ? " will be deleted on this day only." : " will be deleted.")
        }
        footer: DialogButtonBox {
            Button { text: "Delete"; DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole }
            Button { text: "Cancel"; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
        }
        onAccepted: {
            if (cal.remove(key, scope))
                win.leaveEvent()
        }
    }
    function deleteEvent(key, recurring, title, scope) {
        if (scope === "one" || (recurring && scope === "all"))   // the edit page: the scope is chosen already
            askDelete(key, scope, title)
        else if (recurring)
            askScope(key, "delete", function (sc) { if (cal.remove(key, sc)) win.leaveEvent() })
        else
            askDelete(key, "all", title)
    }
    function leaveEvent() {                 // back to the calendar after a delete
        while (stack.depth > 1 && (stack.currentItem.objectName === "event" || stack.currentItem.objectName === "edit"))
            stack.pop(StackView.Immediate)
        shown()
    }
    // An Immediate pop skips the transition that fades the page under it back in (the style's pushExit faded it
    // out), so it stayed see-through: black (test boot 5c9f8d25). These pops show it again.
    function shown() {
        if (stack.currentItem)
            stack.currentItem.opacity = 1
    }
    function popHome() {
        stack.pop(null, StackView.Immediate)
        shown()
    }

    Popup {                                  // the date picker (DatePicker: a month to tap a day in)
        id: datePicker
        property var value: new Date()
        property var then
        anchors.centerIn: parent
        width: parent.width - 24
        height: pickerMonth.height + 64
        modal: true
        padding: 0
        background: Rectangle { color: Universal.chromeMediumLowColor; border.color: Universal.chromeHighColor }
        MiniMonth {
            id: pickerMonth
            x: 8
            y: 8
            width: parent.width - 16
            month: datePicker.value
            selected: datePicker.value
            showHeader: true
            onPicked: function (d) { datePicker.close(); datePicker.then(d) }
        }
        Button {
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.margins: 8
            text: "Cancel"
            onClicked: datePicker.close()
        }
    }

    TimePicker {
        id: timePicker
    }

    Component {
        id: calendarPage
        CalendarPage {}
    }
    Component {
        id: eventPage
        EventPage {}
    }
    Component {
        id: editPage
        EditPage {}
    }
    Component {
        id: settingsPage
        SettingsPage {}
    }
    Component {
        id: searchPage
        SearchPage {}
    }
    Component {
        id: addPage
        AddCalendarsPage {}
    }
    Component {
        id: importPage
        ImportPage {}
    }

    // test run (lumia_apps.TestRun): one page per step, on made-up events in memory
    function findKey(title) {
        var occ = cal.occurrences(sec(addDays(today, -7)), sec(addDays(today, 14)))
        for (var i = 0; i < occ.length; i++)
            if (occ[i].title === title && occ[i].start >= sec(today))
                return occ[i].key
        return occ.length ? occ[0].key : ""
    }
    function testStep(step) {
        var page = stack.get(0)
        var cur = stack.currentItem
        switch (step) {
        case "agenda": setView("agenda"); goToday(); break
        case "pane": page.paneOpen = true; break
        case "calendar-menu": page.openCalendarMenu(1); break
        case "day": page.closeMenus(); page.paneOpen = false; setView("day"); break
        case "threeday": setView("threeday"); break
        case "week": setView("week"); break
        case "month": setView("month"); break
        case "year": setView("year"); break
        case "minimonth": setView("agenda"); page.miniOpen = true; break
        case "views": page.miniOpen = false; page.viewMenuOpen = true; break
        case "event": page.viewMenuOpen = false; openEvent(findKey("Dentist")); break
        case "scope": popHome(); openEvent(findKey("Football practice"))
            stack.currentItem.edit(); break
        case "edit": scopeDialog.close(); editEvent(findKey("Football practice"), "all"); break
        case "repeat": cur.showRepeat(); break
        case "date": cur.testDate(); break
        case "time": datePicker.close(); cur.testTime(); break
        case "new": timePicker.close(); popHome(); newEvent(0, false)
            stack.currentItem.fillTest(); break
        case "search": stack.currentItem.save(); popHome(); openSearch()
            stack.currentItem.query = "foot"; break
        case "add-calendars": popHome(); openAddCalendars(); break
        case "settings": popHome(); openSettings(); break
        case "import": popHome(); cal.openFile(":sample"); break
        case "main": popHome(); setView("agenda"); break
        }
        return true
    }
}
