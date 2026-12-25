// Editing a contact (ContactEditPage.xbf, ContactEditNameDetailsPage.xbf): the picture, Name with Edit name, each
// field under its label (tap the label to change it, x to remove it), Add more (Phone, Email, Address, Other),
// and Save and Cancel. Leaving with changes asks "Save changes?" ("Save contact?" for a new one).
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Controls.Universal 2.15
import Metro 1.0

Item {
    id: ep
    objectName: "edit"
    property string key
    property var m: ({name: {}, phones: [], emails: [], addresses: []})
    property string start: ""
    property int rev: 0
    property var others: []              // the Other fields shown, in OTHER order
    readonly property var otherKeys: ({"Company": "company", "Job title": "title", "Website": "website",
                                        "Birthday": "birthday", "Anniversary": "anniversary", "Notes": "notes"})
    readonly property var labelNames: ({
        phone: {"Mobile": "Mobile phone", "Home": "Home phone", "Work": "Work phone", "Home fax": "Home fax",
                "Work fax": "Work fax", "Pager": "Pager", "Other": "Other phone"},
        email: {"Personal": "Personal email", "Work": "Work email", "Other": "Other email"},
        address: {"Home": "Home address", "Work": "Work address", "Other": "Other address"}})
    readonly property var lists: ({phone: "phones", email: "emails", address: "addresses"})
    readonly property var years: {
        var out = ["----"]
        for (var y = new Date().getFullYear(); y >= 1900; y--)
            out.push(String(y))
        return out
    }

    Component.onCompleted: {
        m = people.editModel(key)
        var o = []
        var all = people.labels("other")
        for (var i = 0; i < all.length; i++)
            if (m[otherKeys[all[i]]])
                o.push(all[i])
        others = o
        start = JSON.stringify(m)
    }

    function fullName() {
        var n = m.name || {}
        return [n.prefix, n.first, n.middle, n.last, n.suffix].filter(function (x) { return x }).join(" ")
    }
    function nameFromText(t) {            // typed in Name: all but the last word is the first name
        var n = m.name
        var words = t.trim().split(/\s+/).filter(function (x) { return x })
        if (n.prefix && words.length && words[0] === n.prefix)
            words.shift()
        else
            n.prefix = ""
        if (n.suffix && words.length && words[words.length - 1] === n.suffix)
            words.pop()
        else
            n.suffix = ""
        n.middle = ""
        n.first = words.length > 1 ? words.slice(0, -1).join(" ") : (words[0] || "")
        n.last = words.length > 1 ? words[words.length - 1] : ""
    }
    function dirty() { return JSON.stringify(m) !== start }
    function leave() {                    // win.back(): false keeps the page (it asks first)
        if (!dirty())
            return true
        askSave.open()
        return false
    }
    function save() {
        var w = win
        var k = people.save(m)
        if (!k) {
            w.showError("Can't save contact", people.lastError())
            return false
        }
        start = JSON.stringify(m)
        // A new contact's card replaces this page, animated. Test boot 5: an Immediate pop from here destroyed this
        // page's context while save() still ran ("win is not defined") and left the list hidden.
        if (key)
            stack.pop()
        else
            w.showSaved(k)
        return true
    }
    function addItem(kind) {
        var used = m[lists[kind]].map(function (e) { return e.label })
        var labels = people.labels(kind)
        var label = labels.filter(function (l) { return used.indexOf(l) < 0 })[0] || labels[labels.length - 1]
        var e = {label: label, value: "", i: -1}
        if (kind === "address") {
            e = {label: label, street: "", city: "", region: "", code: "", country: "", i: -1}
        }
        m[lists[kind]].push(e)
        rev++
    }
    function removeItem(kind, i) {
        m[lists[kind]].splice(i, 1)
        rev++
    }
    function addOther(f) {
        if (others.indexOf(f) < 0) {
            var all = people.labels("other")
            others = all.filter(function (x) { return x === f || others.indexOf(x) >= 0 })
        }
        rev++
        if (f === "Birthday" || f === "Anniversary")
            openDate(otherKeys[f])
    }
    function removeOther(f) {
        m[otherKeys[f]] = ""
        others = others.filter(function (x) { return x !== f })
        rev++
    }
    function openName() { nameDialog.open() }
    function openAddField() {
        var left = people.labels("other").filter(function (x) { return others.indexOf(x) < 0 })
        picker.ask("Add a field", ["Phone", "Email", "Address"].concat(left.length ? ["Other"] : []), function (k) {
            if (k === "Other")
                picker.ask("Add a field", left, function (f) { addOther(f) })
            else
                addItem(k.toLowerCase())
        })
    }
    function openDate(field) { dateDialog.openFor(field) }
    function closeAll() {
        nameDialog.close()
        picker.close()
        dateDialog.close()
    }
    function fillTest() {                 // the test run's new contact
        m.name.first = "Test"
        m.name.last = "Person"
        m.phones[0].value = "+1 425 555 0150"
        m.emails.push({label: "Personal", value: "test.person@example.com", i: -1})
        m.birthday = "1995-03-08"
        others = ["Birthday"]
        rev++
    }

    Rectangle { anchors.fill: parent; color: Universal.background }
    PageHeader {
        id: head
        width: parent.width
        text: ep.key ? "Edit contact" : "New contact"
    }
    Flickable {
        id: flick
        anchors.top: head.bottom
        anchors.bottom: bar.top
        width: parent.width
        contentHeight: form.height + 32
        clip: true
        boundsBehavior: Flickable.StopAtBounds

        Column {
            id: form
            x: 12
            y: 4
            width: parent.width - 24
            spacing: 14

            PersonPicture {
                visible: ep.key !== ""
                size: 96
                name: (ep.rev, ep.fullName())
                source: ep.m.photo || ""
            }

            Column {                      // Name, and Edit name
                width: parent.width
                FieldLabel { text: "Name" }
                Item {
                    width: parent.width
                    height: nameField.height
                    TextField {
                        id: nameField
                        width: parent.width - 44
                        text: (ep.rev, ep.fullName())
                        onTextEdited: ep.nameFromText(text)
                    }
                    Item {
                        anchors.right: parent.right
                        width: 40
                        height: parent.height
                        Glyph {
                            anchors.centerIn: parent
                            size: 20
                            name: "document-edit"
                        }
                        TapArea { anchors.fill: parent; onTapped: ep.openName() }
                    }
                }
            }

            Repeater {                    // phones and emails: a label and a text box
                model: (ep.rev, ep.m.phones.map(function (e, i) { return {kind: "phone", i: i} })
                                  .concat(ep.m.emails.map(function (e, i) { return {kind: "email", i: i} })))
                delegate: Column {
                    id: fieldCol
                    width: form.width
                    readonly property var e: ep.m[ep.lists[modelData.kind]][modelData.i]
                    LabelPicker {
                        text: ep.labelNames[modelData.kind][fieldCol.e.label] || fieldCol.e.label
                        onPick: picker.ask("Change label", people.labels(modelData.kind), function (l) {
                            ep.m[ep.lists[modelData.kind]][modelData.i].label = l
                            ep.rev++
                        })
                    }
                    Item {
                        width: parent.width
                        height: valueField.height
                        TextField {
                            id: valueField
                            width: parent.width - 44
                            text: fieldCol.e.value
                            inputMethodHints: modelData.kind === "phone" ? Qt.ImhDialableCharactersOnly
                                                                         : Qt.ImhEmailCharactersOnly
                            onTextEdited: ep.m[ep.lists[modelData.kind]][modelData.i].value = text
                        }
                        RemoveButton { onTapped: ep.removeItem(modelData.kind, modelData.i) }
                    }
                }
            }

            Repeater {                    // addresses: a label and five boxes
                model: (ep.rev, ep.m.addresses.length)
                delegate: Column {
                    id: addrCol
                    width: form.width
                    spacing: 4
                    readonly property int ai: index
                    readonly property var a: ep.m.addresses[index]
                    Item {
                        width: parent.width
                        height: 30
                        LabelPicker {
                            width: parent.width - 44
                            text: ep.labelNames.address[addrCol.a.label] || addrCol.a.label
                            onPick: picker.ask("Change label", people.labels("address"), function (l) {
                                ep.m.addresses[addrCol.ai].label = l
                                ep.rev++
                            })
                        }
                        RemoveButton { onTapped: ep.removeItem("address", addrCol.ai) }
                    }
                    Repeater {
                        model: [["street", "Street"], ["city", "City"], ["region", "State/province"],
                                ["code", "Zip/postal code"], ["country", "Country/region"]]
                        delegate: TextField {
                            width: parent.width - 44
                            placeholderText: modelData[1]
                            text: ep.m.addresses[addrCol.ai][modelData[0]] || ""
                            onTextEdited: ep.m.addresses[addrCol.ai][modelData[0]] = text
                        }
                    }
                }
            }

            Repeater {                    // the Other fields shown
                model: (ep.rev, ep.others)
                delegate: Column {
                    id: otherCol
                    width: form.width
                    readonly property string f: modelData
                    readonly property string k: ep.otherKeys[modelData]
                    readonly property bool isDate: f === "Birthday" || f === "Anniversary"
                    FieldLabel { text: otherCol.f }
                    Item {
                        width: parent.width
                        height: otherCol.f === "Notes" ? notes.height : 40
                        TextField {
                            width: parent.width - 44
                            visible: !otherCol.isDate && otherCol.f !== "Notes"
                            text: ep.m[otherCol.k] || ""
                            inputMethodHints: otherCol.f === "Website" ? Qt.ImhUrlCharactersOnly : Qt.ImhNone
                            onTextEdited: ep.m[otherCol.k] = text
                        }
                        TextArea {
                            id: notes
                            width: parent.width - 44
                            visible: otherCol.f === "Notes"
                            wrapMode: TextEdit.Wrap
                            text: ep.m.notes || ""
                            onTextChanged: if (visible && activeFocus) ep.m.notes = text
                        }
                        Text {
                            width: parent.width - 44
                            height: 40
                            visible: otherCol.isDate
                            verticalAlignment: Text.AlignVCenter
                            text: ep.m[otherCol.k] ? people.dateText(ep.m[otherCol.k]) : "Choose a date"
                            color: ep.m[otherCol.k] ? Universal.foreground : Universal.baseMediumColor
                            font.pixelSize: 17
                            TapArea { anchors.fill: parent; onTapped: ep.openDate(otherCol.k) }
                        }
                        RemoveButton { onTapped: ep.removeOther(otherCol.f) }
                    }
                }
            }

            Column {                      // Add more
                width: parent.width
                FieldLabel { text: "Add more" }
                Repeater {
                    model: ["Phone", "Email", "Address", "Other"]
                    delegate: Item {
                        width: form.width
                        height: 44
                        Rectangle {
                            id: plus
                            anchors.verticalCenter: parent.verticalCenter
                            width: 28
                            height: 28
                            radius: 14
                            color: "transparent"
                            border.color: Universal.foreground
                            border.width: 1.5
                            Glyph { anchors.centerIn: parent; size: 14; name: "list-add" }
                        }
                        Text {
                            anchors.left: plus.right
                            anchors.leftMargin: 12
                            anchors.verticalCenter: parent.verticalCenter
                            text: modelData
                            color: Universal.foreground
                            font.pixelSize: 17
                        }
                        TapArea {
                            anchors.fill: parent
                            onTapped: {
                                if (modelData === "Other") {
                                    var left = people.labels("other").filter(function (x) {
                                        return ep.others.indexOf(x) < 0 })
                                    if (left.length)
                                        picker.ask("Add a field", left, function (f) { ep.addOther(f) })
                                } else {
                                    ep.addItem(modelData.toLowerCase())
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    AppBar {
        id: bar
        anchors.bottom: parent.bottom
        width: parent.width
        AppBarButton {
            icon: "document-save"
            text: "Save"
            onClicked: ep.save()
        }
        AppBarButton {
            icon: "dialog-cancel,window-close"
            text: "Cancel"
            onClicked: {
                ep.start = JSON.stringify(ep.m)
                stack.pop()
            }
        }
    }

    Dialog {                              // a list to choose from: Change label, Add a field
        id: picker
        property var options: []
        property var pickFn: null
        function ask(t, opts, fn) {
            picker.title = t
            picker.options = opts
            picker.pickFn = fn
            picker.open()
        }
        anchors.centerIn: parent
        width: parent.width - 24
        modal: true
        Column {
            width: picker.availableWidth
            Repeater {
                model: picker.options
                delegate: Item {
                    width: parent.width
                    height: 44
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        text: modelData
                        color: Universal.foreground
                        font.pixelSize: 17
                    }
                    TapArea {
                        anchors.fill: parent
                        onTapped: {
                            var fn = picker.pickFn
                            picker.close()
                            fn(modelData)
                        }
                    }
                }
            }
        }
        footer: DialogButtonBox {
            Button { text: "Cancel"; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
        }
    }

    Dialog {                              // Edit name
        id: nameDialog
        readonly property var fields: [["first", "First name"], ["middle", "Middle name"], ["last", "Last name"],
                                       ["prefix", "Title"], ["suffix", "Suffix"], ["nickname", "Nickname"]]
        anchors.centerIn: parent
        width: parent.width - 24
        modal: true
        title: "Edit name"
        onAboutToShow: {
            for (var i = 0; i < fields.length; i++) {
                var f = fields[i][0]
                nameRep.itemAt(i).value = (f === "nickname" ? ep.m.nickname : ep.m.name[f]) || ""
            }
        }
        onAccepted: {
            for (var i = 0; i < fields.length; i++) {
                var f = fields[i][0]
                var v = nameRep.itemAt(i).value.trim()
                if (f === "nickname")
                    ep.m.nickname = v
                else
                    ep.m.name[f] = v
            }
            ep.rev++
        }
        Column {
            width: nameDialog.availableWidth
            spacing: 2
            Repeater {
                id: nameRep
                model: nameDialog.fields
                delegate: Column {
                    property alias value: tf.text
                    width: parent.width
                    Text {
                        text: modelData[1]
                        color: Universal.baseMediumColor
                        font.pixelSize: 12
                    }
                    TextField {
                        id: tf
                        width: parent.width
                    }
                }
            }
        }
        footer: DialogButtonBox {
            Button { text: "Done"; DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole }
            Button { text: "Cancel"; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
        }
    }

    Dialog {                              // a date: month, day and (optional) year tumblers
        id: dateDialog
        property string field: "birthday"
        readonly property var months: ["January", "February", "March", "April", "May", "June", "July", "August",
                                       "September", "October", "November", "December"]
        readonly property var days: {
            var out = []
            for (var d = 1; d <= 31; d++)
                out.push(String(d))
            return out
        }
        function openFor(f) {
            field = f
            var p = people.dateParts(ep.m[f] || "")
            tMonth.currentIndex = p.month - 1
            tDay.currentIndex = p.day - 1
            tYear.currentIndex = p.year ? Math.max(0, ep.years.indexOf(String(p.year))) : 0
            open()
        }
        onOpened: {
            tMonth.positionViewAtIndex(tMonth.currentIndex, Tumbler.Center)
            tDay.positionViewAtIndex(tDay.currentIndex, Tumbler.Center)
            tYear.positionViewAtIndex(tYear.currentIndex, Tumbler.Center)
        }
        anchors.centerIn: parent
        width: parent.width - 24
        modal: true
        title: field === "anniversary" ? "Edit Anniversary" : "Edit Birthday"
        onAccepted: {
            var y = tYear.currentIndex === 0 ? 0 : parseInt(ep.years[tYear.currentIndex])
            var mo = tMonth.currentIndex + 1
            var last = new Date(y || 2000, mo, 0).getDate()      // February 30 becomes February 29 (or 28)
            ep.m[field] = people.makeDate(y, mo, Math.min(tDay.currentIndex + 1, last))
            ep.rev++
        }
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 4
            Tumbler {
                id: tMonth
                width: 132
                height: 200
                visibleItemCount: 5
                model: dateDialog.months
            }
            Tumbler {
                id: tDay
                width: 56
                height: 200
                visibleItemCount: 5
                model: dateDialog.days
            }
            Tumbler {
                id: tYear
                width: 84
                height: 200
                visibleItemCount: 5
                model: ep.years
            }
        }
        footer: DialogButtonBox {
            Button { text: "Done"; DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole }
            Button { text: "Cancel"; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
        }
    }

    Dialog {
        id: askSave
        anchors.centerIn: parent
        width: parent.width - 24
        modal: true
        title: ep.key ? "Save changes?" : "Save contact?"
        Label {
            width: askSave.availableWidth
            wrapMode: Text.Wrap
            text: ep.key ? "You can save your changes now or discard them."
                         : "You can save this contact now or delete it."
        }
        footer: DialogButtonBox {
            Button { text: "Save"; DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole }
            Button { text: ep.key ? "Discard" : "Delete"; DialogButtonBox.buttonRole: DialogButtonBox.DestructiveRole }
        }
        onAccepted: ep.save()
        onDiscarded: {
            ep.start = JSON.stringify(ep.m)
            askSave.close()
            stack.pop()
        }
    }
}
