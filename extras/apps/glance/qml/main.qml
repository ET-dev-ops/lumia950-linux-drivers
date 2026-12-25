// lumia-glance --settings: the Glance screen settings window. The test run also shows the glance itself here, with
// made-up notifications and one real one (see lumia-glance).
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

ApplicationWindow {
    id: win
    title: "Glance screen"
    width: 360
    height: 640
    visible: true
    color: Universal.background
    font.family: "Noto Sans"
    Universal.theme: lumia.dark ? Universal.Dark : Universal.Light
    Universal.accent: lumia.accent

    function pickTime(key) { timeDialog.openFor(key) }

    StackView {
        id: stack
        anchors.fill: parent
        initialItem: settingsPage
    }
    Component {
        id: settingsPage
        SettingsPage {}
    }
    Component {
        id: glancePage
        GlanceView {}
    }
    TimeDialog { id: timeDialog }

    // The test run (lumia_apps.TestRun): one call per step, then a screenshot.
    function testStep(step) {
        var page = stack.depth > 0 ? stack.get(0) : null
        if (step === "settings") {
            page.toTop()
        } else if (step === "mode") {
            page.modeBox.popup.open()
        } else if (step === "night") {
            page.modeBox.popup.close()
            glance.testSet("night", "red")
            page.toEnd()
        } else if (step === "time") {
            timeDialog.openFor("nightStart")
        } else if (step === "glance") {
            timeDialog.close()
            glance.testSet("night", "off")
            glance.testAction("demo")
            stack.push(glancePage, {}, StackView.Immediate)
        } else if (step === "glance-title") {
            glance.testSet("detail", "title")
        } else if (step === "glance-night") {
            glance.testSet("detail", "detailed")
            glance.testSet("night", "red")
            glance.testNight(true)
        } else if (step === "glance-empty") {
            glance.testNight(false)
            glance.testSet("night", "off")
            glance.testAction("clear")
        } else if (step === "notify") {
            glance.testAction("send")
        } else if (step === "notify-seen") {
            return glance.testAction("seen")
        } else if (step === "notify-close") {
            glance.testAction("close")
        } else if (step === "notify-closed") {
            return glance.testAction("closed")
        } else if (step === "settings-end") {
            stack.pop(StackView.Immediate)
            stack.get(0).toTop()
        }
        return true
    }
}
