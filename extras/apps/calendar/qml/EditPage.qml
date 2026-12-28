// A new or changed event (SmallImmersiveItemEditPage / EditableCoreItemProperties / RepeatSection): Event name
// with the calendar under it (CalendarSelector), Location, Start and End (date and time), All day, Repeat (with
// its interval, days of the week, "On day N" or "On the first Monday", and when it ends), Reminder and Notes.
// Save and Delete in the command bar; going back with changes asks first.
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    objectName: "edit"
    property string key: ""
    property string scope: "all"
    property real startAt: 0
    property bool allDayNew: false
    property var orig: ({})
    property bool ready: false

    // the fields being edited
    property string calendarId: ""
    property var start: new Date()
    property var end: new Date()
    property bool allDay: false
    property int reminder: -1
    property string freq: "none"
    property int interval: 1
    property var days: []
    property string monthly: "day"
    property string endsOn: "never"          // never, date, count
    property var until: new Date()
    property int count: 10
    property string otherRule: ""
    readonly property bool oneOfSeries: scope === "one" && orig.recurring === true
    readonly property var localCalendars: cal.calendars.filter(function (c) { return c.kind === "local" })
    readonly property var calendarInfo: {
        for (var i = 0; i < localCalendars.length; i++)
            if (localCalendars[i].id === calendarId)
                return localCalendars[i]
        return localCalendars.length ? localCalendars[0] : {name: "", color: Universal.accent}
    }

    Component.onCompleted: {
        var f = key ? cal.fields(key, scope) : cal.newFields(startAt, allDayNew)
        orig = f
        titleField.text = f.title || ""
        locationField.text = f.location || ""
        notesField.text = f.notes || ""
        calendarId = f.calendar
        allDay = f.allDay
        start = win.dateOf(f.start)
        end = win.dateOf(f.end)
        if (allDay)                          // the page shows the last day; the file keeps the day after
            end = win.addDays(end, -1) < start ? start : win.addDays(end, -1)
        reminder = f.reminder
        var r = f.rule || {}
        otherRule = r.other || ""
        freq = otherRule ? "keep" : (r.freq || "none")
        interval = r.interval || 1
        days = r.days || [(start.getDay() + 6) % 7]
        monthly = r.monthly || "day"
        endsOn = r.until ? "date" : r.count ? "count" : "never"
        until = r.until ? win.dateOf(r.until) : win.addMonths(start, 3)
        count = r.count || 10
        ready = true
        if (!key)
            titleField.forceActiveFocus()
    }

    function fieldsNow() {
        var s = allDay ? win.midnightOf(start) : start
        var e = allDay ? win.addDays(win.midnightOf(end), 1) : end
        return {key: key, scope: scope, calendar: calendarId, title: titleField.text, location: locationField.text,
                notes: notesField.text, start: win.sec(s), end: win.sec(e), allDay: allDay, reminder: reminder,
                rule: freq === "keep" ? {keep: true} : {freq: freq, interval: interval, days: days, monthly: monthly,
                                                         until: endsOn === "date" ? win.sec(until) : 0,
                                                         count: endsOn === "count" ? count : 0}}
    }
    function changed() {
        if (!ready)
            return false
        var a = fieldsNow(), o = orig
        if (a.title !== (o.title || "") || a.location !== (o.location || "") || a.notes !== (o.notes || "") ||
                a.calendar !== o.calendar || a.allDay !== o.allDay || a.reminder !== o.reminder)
            return true
        if (a.start !== o.start || (!allDay && a.end !== o.end) || (allDay && a.end !== Math.max(o.end, o.start + 86400)))
            return true
        var r = o.rule || {}
        return freq !== (r.other ? "keep" : (r.freq || "none")) || (freq !== "none" && freq !== "keep" &&
               (interval !== (r.interval || 1) || JSON.stringify(days) !== JSON.stringify(r.days || days) ||
                monthly !== (r.monthly || "day")))
    }
    function leave() {                      // win.back() asks this first
        if (changed()) {
            discard.open()
            return false
        }
        return true
    }
    function save() {
        if (!allDay && end < start) {
            win.toast("The end is before the start.")
            return
        }
        var k = cal.save(fieldsNow())
        if (k === "")
            return
        orig = fieldsNow()
        stack.pop()
        if (stack.currentItem && stack.currentItem.objectName === "event") {
            stack.currentItem.key = k
            stack.currentItem.load()
        }
        win.toast(key ? "Saved." : "Event added.")
    }
    function setStart(d) {                  // a new start keeps the event's length
        var len = end.getTime() - start.getTime()
        start = d
        end = new Date(d.getTime() + Math.max(0, len))
    }
    function dayText(d) { return Qt.formatDate(d, "ddd, MMM d, yyyy") }
    function ordinal(n) { return n === -1 ? "last" : ["", "first", "second", "third", "fourth"][n] || "" }
    function nthText() {
        var n = cal.nthOfMonth(win.sec(start))
        return "the " + ordinal(n[0]) + " " + Qt.locale().dayName((n[1] + 1) % 7)
    }
    function unitText() {
        var u = {daily: "day", weekly: "week", monthly: "month", yearly: "year"}[freq] || "day"
        return interval === 1 ? u : u + "s"
    }
    function toggleDay(py) {
        var d = days.slice()
        var i = d.indexOf(py)
        if (i >= 0) {
            if (d.length > 1)
                d.splice(i, 1)
        } else {
            d.push(py)
        }
        d.sort()
        days = d
    }
    // test run
    function showRepeat() { flick.contentY = Math.max(0, repeatBox.y - 8) }
    function testDate() { win.pickDate(start, function (d) {}) }
    function testTime() { win.pickTime(start, function (d) {}) }
    function fillTest() {
        titleField.text = "Coffee with Ben"
        locationField.text = "Cafe on Cairo Road"
        reminder = 15
    }

    PageHeader {
        id: header
        width: parent.width
        text: page.key ? "Edit event" : "New event"
        back: true
        onBackClicked: win.back()
    }
    Flickable {
        id: flick
        y: header.height
        width: parent.width
        height: parent.height - y - bar.height
        contentHeight: form.height + 32
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollIndicator.vertical: ScrollIndicator {}
        Column {
            id: form
            x: 12
            width: parent.width - 24
            spacing: 6

            TextField {
                id: titleField
                objectName: "titleField"
                width: parent.width
                height: 56
                placeholderText: "Event name"
                font.pixelSize: 21
            }
            Item {                                  // CalendarSelector
                width: Math.min(parent.width, 288)
                height: 30
                Rectangle {
                    id: swatch
                    width: 14
                    height: 14
                    anchors.verticalCenter: parent.verticalCenter
                    color: page.calendarInfo.color
                }
                Text {
                    id: calName
                    x: 22
                    width: Math.min(implicitWidth, parent.width - 40)
                    anchors.verticalCenter: parent.verticalCenter
                    text: page.calendarInfo.name
                    color: Universal.foreground
                    font.pixelSize: 15
                    elide: Text.ElideRight
                }
                Glyph {
                    x: calName.x + calName.width + 6
                    anchors.verticalCenter: parent.verticalCenter
                    size: 9
                    name: "go-down,arrow-down"
                    visible: !page.oneOfSeries && page.localCalendars.length > 1
                }
                TapArea {
                    anchors.fill: parent
                    enabled: !page.oneOfSeries && page.localCalendars.length > 1
                    onTapped: calendarMenu.open()
                }
                Popup {
                    id: calendarMenu
                    y: parent.height
                    width: Math.min(form.width, 288)
                    padding: 0
                    background: Rectangle { color: Universal.chromeMediumLowColor; border.color: Universal.chromeHighColor }
                    Column {
                        width: calendarMenu.width
                        Repeater {
                            model: page.localCalendars
                            delegate: Item {
                                width: calendarMenu.width
                                height: 44
                                Rectangle {
                                    x: 12
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: 14
                                    height: 14
                                    color: modelData.color
                                }
                                Text {
                                    x: 36
                                    width: parent.width - 48
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: modelData.name
                                    color: modelData.id === page.calendarId ? Universal.accent : Universal.foreground
                                    font.pixelSize: 15
                                    elide: Text.ElideRight
                                }
                                TapArea {
                                    anchors.fill: parent
                                    onTapped: {
                                        page.calendarId = modelData.id
                                        calendarMenu.close()
                                    }
                                }
                            }
                        }
                    }
                }
            }
            TextField {
                id: locationField
                width: parent.width
                placeholderText: "Location"
            }

            Label { text: "Start"; topPadding: 8; color: Universal.baseMediumColor; font.pixelSize: 13 }
            Row {
                spacing: 8
                Button {
                    objectName: "startDate"
                    width: page.allDay ? form.width : form.width * 0.6 - 4
                    text: page.dayText(page.start)
                    onClicked: win.pickDate(page.start, function (d) {
                        page.setStart(new Date(d.getFullYear(), d.getMonth(), d.getDate(), page.start.getHours(),
                                               page.start.getMinutes()))
                    })
                }
                Button {
                    visible: !page.allDay
                    width: form.width * 0.4 - 4
                    text: Qt.formatTime(page.start, win.timeFormat)
                    onClicked: win.pickTime(page.start, function (d) { page.setStart(d) })
                }
            }
            Label { text: "End"; topPadding: 4; color: Universal.baseMediumColor; font.pixelSize: 13 }
            Row {
                spacing: 8
                Button {
                    width: page.allDay ? form.width : form.width * 0.6 - 4
                    text: page.dayText(page.end)
                    onClicked: win.pickDate(page.end, function (d) {
                        var e = new Date(d.getFullYear(), d.getMonth(), d.getDate(), page.end.getHours(),
                                         page.end.getMinutes())
                        page.end = e < page.start ? (page.allDay ? page.start : page.end) : e
                    })
                }
                Button {
                    visible: !page.allDay
                    width: form.width * 0.4 - 4
                    text: Qt.formatTime(page.end, win.timeFormat)
                    onClicked: win.pickTime(page.end, function (d) {
                        page.end = d < page.start ? new Date(d.getTime() + 86400000) : d
                    })
                }
            }
            CheckBox {
                text: "All day"
                checked: page.allDay
                onToggled: {
                    page.allDay = checked
                    if (checked) {
                        page.start = win.midnightOf(page.start)
                        page.end = win.midnightOf(page.end) < page.start ? page.start : win.midnightOf(page.end)
                        if (page.reminder === 15 || page.reminder === 30)
                            page.reminder = 1080
                    } else {
                        var s = new Date(page.start.getFullYear(), page.start.getMonth(), page.start.getDate(),
                                         Math.max(8, Math.min(new Date().getHours() + 1, 20)))
                        page.start = s
                        page.end = new Date(s.getTime() + 3600000)
                        if (page.reminder === 1080)
                            page.reminder = 15
                    }
                }
            }

            // ---- Repeat
            Column {
                id: repeatBox
                objectName: "repeat"
                visible: !page.oneOfSeries
                width: parent.width
                spacing: 6
                Label { text: "Repeat"; topPadding: 8; color: Universal.baseMediumColor; font.pixelSize: 13 }
                ComboBox {
                    id: freqBox
                    width: parent.width
                    textRole: "text"
                    model: (page.otherRule ? [{id: "keep", text: page.otherRule}] : []).concat([
                        {id: "none", text: "Never"}, {id: "daily", text: "Daily"},
                        {id: "weekdays", text: "Every weekday"}, {id: "weekly", text: "Weekly"},
                        {id: "monthly", text: "Monthly"}, {id: "yearly", text: "Yearly"}])
                    currentIndex: {
                        for (var i = 0; i < model.length; i++)
                            if (model[i].id === page.freq)
                                return i
                        return 0
                    }
                    onActivated: function (i) { page.freq = model[i].id }
                }
                Row {
                    visible: ["daily", "weekly", "monthly", "yearly"].indexOf(page.freq) >= 0
                    spacing: 8
                    Label { text: "Every"; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 15 }
                    SpinBox {
                        from: 1
                        to: 99
                        value: page.interval
                        onValueModified: page.interval = value
                    }
                    Label { text: page.unitText(); anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 15 }
                }
                Grid {                               // the week's days, in two lines
                    visible: page.freq === "weekly"
                    columns: 4
                    columnSpacing: 0
                    Repeater {
                        model: 7
                        delegate: CheckBox {
                            readonly property int js: (win.firstDay + index) % 7
                            readonly property int py: (js + 6) % 7
                            width: form.width / 4
                            text: Qt.locale().dayName(js, Locale.ShortFormat)
                            checked: page.days.indexOf(py) >= 0
                            onToggled: page.toggleDay(py)
                        }
                    }
                }
                Column {
                    visible: page.freq === "monthly" || page.freq === "yearly"
                    RadioButton {
                        text: page.freq === "yearly" ? "On " + Qt.formatDate(page.start, "MMMM d")
                                                     : "On day " + page.start.getDate()
                        checked: page.monthly === "day"
                        onClicked: page.monthly = "day"
                    }
                    RadioButton {
                        text: "On " + page.nthText() + (page.freq === "yearly"
                                                        ? " of " + Qt.locale().monthName(page.start.getMonth()) : "")
                        checked: page.monthly === "nth"
                        onClicked: page.monthly = "nth"
                    }
                }
                Row {
                    visible: page.freq !== "none" && page.freq !== "keep"
                    spacing: 8
                    ComboBox {
                        id: endsBox
                        width: form.width * 0.45
                        model: ["No end date", "Until", "Times:"]
                        currentIndex: ["never", "date", "count"].indexOf(page.endsOn)
                        onActivated: function (i) { page.endsOn = ["never", "date", "count"][i] }
                    }
                    Button {
                        visible: page.endsOn === "date"
                        width: form.width * 0.55 - 8
                        text: Qt.formatDate(page.until, "MMM d, yyyy")
                        onClicked: win.pickDate(page.until, function (d) {
                            page.until = d < win.midnightOf(page.start) ? win.midnightOf(page.start) : d
                        })
                    }
                    SpinBox {
                        visible: page.endsOn === "count"
                        from: 1
                        to: 999
                        value: page.count
                        onValueModified: page.count = value
                    }
                }
            }

            Label { text: "Reminder"; topPadding: 8; color: Universal.baseMediumColor; font.pixelSize: 13 }
            ComboBox {
                width: parent.width
                textRole: "text"
                model: cal.reminderChoices
                currentIndex: {
                    for (var i = 0; i < model.length; i++)
                        if (model[i].minutes === page.reminder)
                            return i
                    return 0
                }
                displayText: page.reminder < 0 ? "None" : cal.reminderText(page.reminder)
                onActivated: function (i) { page.reminder = model[i].minutes }
            }

            Label { text: "Notes"; topPadding: 8; color: Universal.baseMediumColor; font.pixelSize: 13 }
            TextArea {
                id: notesField
                width: parent.width
                height: Math.max(96, implicitHeight)
                wrapMode: TextEdit.Wrap
                placeholderText: "Add a description"
            }
        }
    }

    AppBar {
        id: bar
        anchors.bottom: parent.bottom
        width: parent.width
        more: false
        AppBarButton {
            objectName: "saveButton"
            icon: "document-save,dialog-ok"
            text: "Save"
            onClicked: page.save()
        }
        AppBarButton {
            visible: page.key !== ""
            icon: "edit-delete,delete"
            text: "Delete"
            onClicked: win.deleteEvent(page.key, page.orig.recurring, titleField.text, page.scope)
        }
    }

    Dialog {
        id: discard
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: parent.width - 24
        modal: true
        title: "Discard changes?"
        Label {
            width: discard.availableWidth
            wrapMode: Text.Wrap
            text: "Your changes to this event haven't been saved."
        }
        footer: DialogButtonBox {
            Button { text: "Discard"; DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole }
            Button { text: "Keep editing"; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
        }
        onAccepted: {
            page.ready = false
            stack.pop()
        }
    }
}
