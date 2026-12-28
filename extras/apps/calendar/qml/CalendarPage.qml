// The calendar page (SmallCalendarPage): the header (CalendarHeader), the mini month it opens (MiniCalendar),
// the view, the command bar and the navigation pane (CalendarListPane).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: page
    objectName: "calendar"
    property bool paneOpen: false
    property bool miniOpen: false
    property bool viewMenuOpen: false
    onMiniOpenChanged: if (miniOpen) mini.month = win.day

    function closeMenus() { calMenu.close(); viewMenuOpen = false }
    function openCalendarMenu(i) {
        var c = cal.calendars[Math.min(i, cal.calendars.length - 1)]
        calMenu.calendar = c
        calMenu.open()
    }
    function label() {
        var d = win.day
        if (win.view === "year")
            return "" + d.getFullYear()
        if (win.view === "week") {
            var s = win.weekStart(d), e = win.addDays(s, 6)
            if (s.getMonth() !== e.getMonth())
                return Qt.formatDate(s, s.getFullYear() !== e.getFullYear() ? "MMM yyyy" : "MMM") + " - " +
                        Qt.formatDate(e, "MMM yyyy")
        }
        return Qt.formatDate(d, "MMMM yyyy")
    }
    function viewIcon() {
        for (var i = 0; i < win.views.length; i++)
            if (win.views[i].id === win.view)
                return win.views[i].icon
        return "view-calendar"
    }

    // ---- header: hamburger, the month label (opens the mini month), back/forward, the view button
    Item {
        id: header
        width: parent.width
        height: 56
        z: 5
        Item {
            id: burger
            width: 48
            height: 48
            Glyph { anchors.centerIn: parent; size: 20; name: "application-menu,open-menu,format-justify-fill" }
            TapArea { anchors.fill: parent; onTapped: page.paneOpen = true }
        }
        Item {
            id: labelBox
            x: burger.width
            width: Math.min(monthLabel.implicitWidth + chevron.width + 8, parent.width - x - arrows.width - 4)
            height: 52
            Text {
                id: monthLabel
                objectName: "monthLabel"
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width - chevron.width - 4
                text: page.label()
                color: Universal.foreground
                font.pixelSize: 28
                font.weight: Font.Light
                elide: Text.ElideRight
            }
            Glyph {
                id: chevron
                anchors.left: monthLabel.right
                anchors.leftMargin: 4
                anchors.verticalCenter: parent.verticalCenter
                anchors.verticalCenterOffset: 3
                size: 14
                name: page.miniOpen ? "go-up,arrow-up" : "go-down,arrow-down"
            }
            TapArea { anchors.fill: parent; onTapped: page.miniOpen = !page.miniOpen }
        }
        Row {
            id: arrows
            anchors.right: parent.right
            height: 48
            Item {
                width: 40
                height: 48
                visible: win.view !== "agenda"
                Glyph { anchors.centerIn: parent; size: 16; name: "go-previous,arrow-left" }
                TapArea { anchors.fill: parent; onTapped: win.step(-1) }
            }
            Item {
                width: 40
                height: 48
                visible: win.view !== "agenda"
                Glyph { anchors.centerIn: parent; size: 16; name: "go-next,arrow-right" }
                TapArea { anchors.fill: parent; onTapped: win.step(1) }
            }
            Item {
                objectName: "viewButton"
                width: 48
                height: 48
                Glyph { anchors.centerIn: parent; size: 20; name: page.viewIcon() }
                TapArea { anchors.fill: parent; onTapped: page.viewMenuOpen = !page.viewMenuOpen }
            }
        }
    }

    // ---- the mini month under the header
    Rectangle {
        id: miniBox
        y: header.height
        width: parent.width
        height: page.miniOpen ? mini.height + 12 : 0
        clip: true
        z: 4
        color: Universal.background
        Behavior on height { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
        MiniMonth {
            id: mini
            x: 12
            width: parent.width - 24
            month: win.day
            selected: win.day
            showHeader: true
            dots: true
            onPicked: function (d) {
                win.day = d
                page.miniOpen = false
            }
        }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Universal.baseLowColor }
    }

    // ---- the view
    Loader {
        id: viewLoader
        y: header.height + miniBox.height
        width: parent.width
        height: parent.height - y - bar.height
        clip: true
        source: win.view === "day" ? "TimeGrid.qml" : win.view === "threeday" ? "TimeGrid.qml"
              : win.view === "week" ? "WeekView.qml" : win.view === "month" ? "MonthView.qml"
              : win.view === "year" ? "YearView.qml" : "AgendaView.qml"
    }

    AppBar {
        id: bar
        anchors.bottom: parent.bottom
        width: parent.width
        menu: [{text: "Search", act: function () { win.openSearch() }},
               {text: "Refresh", act: function () { cal.refresh() },
                enabled: cal.calendars.some(function (c) { return c.kind === "subscribed" })},
               {text: "Add calendars", act: function () { win.openAddCalendars() }},
               {text: "Settings", act: function () { win.openSettings() }}]
        AppBarButton {
            objectName: "newEvent"
            icon: "list-add,appointment-new"
            text: "New event"
            onClicked: win.newEvent(win.view === "day" || win.view === "threeday" || win.view === "week" ||
                                    win.view === "month" ? win.sec(win.day) + ((new Date()).getHours() + 1) * 3600
                                                         : 0, false)
        }
        AppBarButton {
            icon: "go-jump-today,view-calendar-day"
            text: "Today"
            onClicked: win.goToday()
        }
        leftContent: BusyIndicator {
            x: 8
            width: 32
            height: 48
            running: cal.busy
            visible: cal.busy
        }
    }

    // ---- the view menu (the header's view button)
    MouseArea {
        anchors.fill: parent
        visible: page.viewMenuOpen
        z: 54
        onClicked: page.viewMenuOpen = false
    }
    Rectangle {
        id: viewMenu
        objectName: "viewMenu"
        visible: page.viewMenuOpen
        z: 55
        anchors.right: parent.right
        y: header.height - 4
        width: 180
        height: viewCol.height + 8
        color: Universal.chromeMediumLowColor
        border.color: Universal.chromeHighColor
        Column {
            id: viewCol
            y: 4
            width: parent.width
            Repeater {
                model: win.views
                delegate: Item {
                    width: viewCol.width
                    height: 44
                    Rectangle {
                        anchors.fill: parent
                        visible: modelData.id === win.view
                        color: Universal.listLowColor
                    }
                    Glyph {
                        x: 12
                        anchors.verticalCenter: parent.verticalCenter
                        size: 18
                        name: modelData.icon
                        color: modelData.id === win.view ? Universal.accent : Universal.foreground
                    }
                    Text {
                        x: 44
                        anchors.verticalCenter: parent.verticalCenter
                        text: modelData.text
                        color: modelData.id === win.view ? Universal.accent : Universal.foreground
                        font.pixelSize: 15
                    }
                    TapArea {
                        anchors.fill: parent
                        onTapped: {
                            page.viewMenuOpen = false
                            win.setView(modelData.id)
                        }
                    }
                }
            }
        }
    }

    NavPane {
        id: pane
        anchors.fill: parent
        z: 60
        open: page.paneOpen
        onCloseRequested: page.paneOpen = false
        onCalendarHeld: function (c) {
            calMenu.calendar = c
            calMenu.open()
        }
    }

    CalendarMenu {
        id: calMenu
    }
}
