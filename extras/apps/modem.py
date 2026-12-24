#!/usr/bin/env python3
"""The phone line for lumia-phone and lumia-messaging: ModemManager over D-Bus (Gio), or a demo line.

ModemManager (org.freedesktop.ModemManager1, the image's 1.20) owns the modem; these apps only ask it:
  Modem            State, SignalQuality, OwnNumbers, Model; Enable()
  Modem.Modem3gpp  OperatorName
  Modem.Voice      CreateCall({number}) -> a Call; CallAdded/CallDeleted
  Call             Start(), Accept(), Hangup(), SendDtmf(); State, Direction, Number; StateChanged
  Modem.Messaging  Create({number, text}) -> an Sms; List(), Delete(); Added(path, received)
  Sms              Send(); State, PduType, Number, Text, Timestamp

The Lumia 950's modem does not work under Linux yet (HARDWARE-STATUS.md), and ModemManager is not enabled in the
image, so on the phone today Line.status says why there is no line and nothing can be sent. GLib runs inside Qt's
event loop (Qt on Linux uses GLib's main context), so the Gio callbacks arrive like Qt events.

Line is the interface the apps use; ModemLine (ModemManager) and DemoLine (--demo and the test run: a fake line
that "calls" and "texts" with no radio) implement it. Callbacks, all optional:
  on_status()                     status, ready, operator or signal changed
  on_call(call)                   a call appeared or changed state (call: dict, see Line.call_info)
  on_sms(number, text, when, received, ref)   a message arrived (received=True) or one we sent changed state
  on_sms_state(ref, state)        'sending', 'sent', 'failed' for a message we sent
"""

import time

CALL_STATES = {0: 'unknown', 1: 'dialing', 2: 'ringing-out', 3: 'ringing-in', 4: 'active', 5: 'held',
               6: 'waiting', 7: 'terminated'}
SMS_STATES = {0: 'unknown', 1: 'stored', 2: 'receiving', 3: 'received', 4: 'sending', 5: 'sent'}
MODEM_STATES = {-1: 'failed', 0: 'unknown', 1: 'initializing', 2: 'locked', 3: 'disabled', 4: 'disabling',
                5: 'enabling', 6: 'enabled', 7: 'searching', 8: 'registered', 9: 'disconnecting',
                10: 'connecting', 11: 'connected'}


class Line:
    def __init__(self, log):
        self.log = log
        self.status = 'Looking for a modem...'
        self.ready = False              # registered on a network: calls and texts can go
        self.operator = ''
        self.signal = 0                 # 0-100
        self.own_number = ''
        self.calls = {}                 # path -> call dict
        self.on_status = self.on_call = self.on_sms = self.on_sms_state = None

    def _emit(self, cb, *a):
        if cb:
            try:
                cb(*a)
            except Exception as e:      # a UI error must not stop the line
                self.log('modem callback error: %r' % e)

    # the app calls these
    def dial(self, number):
        raise NotImplementedError

    def answer(self, path):
        raise NotImplementedError

    def hangup(self, path):
        raise NotImplementedError

    def dtmf(self, path, tones):
        raise NotImplementedError

    def send_sms(self, number, text, ref):
        raise NotImplementedError


class DemoLine(Line):
    """A pretend line: calls ring out, connect after 3 s and end when hung up; texts are 'sent' after 1 s."""

    def __init__(self, log, timer):
        super().__init__(log)
        self.timer = timer              # timer(ms, fn): Qt's single-shot timer, given by the app
        self.n = 0
        self.status, self.ready, self.operator, self.signal = 'Demo line (no modem)', True, 'Demo', 60
        timer(0, lambda: self._emit(self.on_status))

    def dial(self, number):
        self.n += 1
        path = '/demo/call/%d' % self.n
        c = {'path': path, 'number': number, 'state': 'dialing', 'incoming': False, 'start': time.time()}
        self.calls[path] = c
        self._emit(self.on_call, dict(c))
        self.timer(1000, lambda: self._set(path, 'ringing-out'))
        self.timer(3000, lambda: self._set(path, 'active'))
        return path

    def _set(self, path, state):
        c = self.calls.get(path)
        if not c or c['state'] == 'terminated':
            return
        c['state'] = state
        if state == 'active':
            c['answered'] = time.time()
        self._emit(self.on_call, dict(c))
        if state == 'terminated':
            del self.calls[path]

    def ring_in(self, number):
        self.n += 1
        path = '/demo/call/%d' % self.n
        self.calls[path] = {'path': path, 'number': number, 'state': 'ringing-in', 'incoming': True,
                            'start': time.time()}
        self._emit(self.on_call, dict(self.calls[path]))
        return path

    def answer(self, path):
        self._set(path, 'active')

    def hangup(self, path):
        self._set(path, 'terminated')

    def dtmf(self, path, tones):
        self.log('demo dtmf %s' % tones)

    def send_sms(self, number, text, ref):
        self._emit(self.on_sms_state, ref, 'sending')
        self.timer(1000, lambda: self._emit(self.on_sms_state, ref, 'sent'))

    def receive(self, number, text):
        self._emit(self.on_sms, number, text, time.time(), True, '')


class ModemLine(Line):
    """ModemManager on the system bus. Uses the first modem it lists."""

    MM = 'org.freedesktop.ModemManager1'
    PATH = '/org/freedesktop/ModemManager1'

    def __init__(self, log):
        super().__init__(log)
        from gi.repository import Gio, GLib
        self.Gio, self.GLib = Gio, GLib
        self.modem = None
        self.props = {}                 # interface -> {property: value} of the modem
        self.sms_refs = {}              # Sms path -> our ref, for messages we send
        self.seen_sms = set()
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        except GLib.Error as e:
            self.bus = None
            self._status('No system bus: %s' % e.message)
            return
        sub = self.bus.signal_subscribe
        none = Gio.DBusSignalFlags.NONE
        sub('org.freedesktop.DBus', 'org.freedesktop.DBus', 'NameOwnerChanged', '/org/freedesktop/DBus', self.MM,
            none, self._owner_changed)
        sub(self.MM, 'org.freedesktop.DBus.ObjectManager', None, self.PATH, None, none, self._objects_changed)
        sub(self.MM, 'org.freedesktop.DBus.Properties', 'PropertiesChanged', None, None, none, self._props_changed)
        sub(self.MM, self.MM + '.Modem.Voice', None, None, None, none, self._voice_signal)
        sub(self.MM, self.MM + '.Call', 'StateChanged', None, None, none, self._call_state)
        sub(self.MM, self.MM + '.Modem.Messaging', 'Added', None, None, none, self._sms_added)
        self.refresh()

    # ---- helpers
    def _status(self, text):
        if text != self.status:
            self.status = text
            self.log('line: ' + text)
        self._emit(self.on_status)

    def _call(self, path, iface, method, args, cb=None, timeout=10000):
        """Asynchronous method call; cb(result tuple or None, error text or None)."""
        def done(bus, res):
            try:
                out = bus.call_finish(res).unpack()
                err = None
            except self.GLib.Error as e:
                out, err = None, e.message
                self.log('%s.%s failed: %s' % (iface.rsplit('.', 1)[-1], method, err))
            if cb:
                cb(out, err)
        self.bus.call(self.MM, path, iface, method, args, None, self.Gio.DBusCallFlags.NONE, timeout, None, done)

    def _get_all(self, path, iface):
        try:
            v = self.bus.call_sync(self.MM, path, 'org.freedesktop.DBus.Properties', 'GetAll',
                                   self.GLib.Variant('(s)', (iface,)), None, self.Gio.DBusCallFlags.NONE, 3000,
                                   None)
            return v.unpack()[0]
        except self.GLib.Error as e:
            self.log('GetAll %s: %s' % (iface, e.message))
            return {}

    # ---- modem discovery and state
    def refresh(self):
        if self.bus is None:
            return
        try:
            owner = self.bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                                       'NameHasOwner', self.GLib.Variant('(s)', (self.MM,)), None,
                                       self.Gio.DBusCallFlags.NONE, 2000, None).unpack()[0]
        except self.GLib.Error:
            owner = False
        if not owner:
            self.modem, self.props, self.ready = None, {}, False
            self._status("No modem: ModemManager isn't running")
            return
        try:
            objs = self.bus.call_sync(self.MM, self.PATH, 'org.freedesktop.DBus.ObjectManager', 'GetManagedObjects',
                                      None, None, self.Gio.DBusCallFlags.NONE, 5000, None).unpack()[0]
        except self.GLib.Error as e:
            self._status('No modem: ModemManager did not answer (%s)' % e.message)
            return
        modems = sorted(p for p, ifs in objs.items() if self.MM + '.Modem' in ifs)
        if not modems:
            self.modem, self.props, self.ready = None, {}, False
            self._status('No modem found')
            return
        self.modem = modems[0]
        self.props = dict(objs[self.modem])
        self._update()
        if self.MM + '.Modem.Voice' in self.props:
            self._call(self.modem, self.MM + '.Modem.Voice', 'ListCalls', None,
                       lambda out, err: [self._track_call(p) for p in (out[0] if out else [])])

    def _update(self):
        m = self.props.get(self.MM + '.Modem', {})
        state = m.get('State', 0)
        sq = m.get('SignalQuality', (0, False))
        self.signal = sq[0] if isinstance(sq, (tuple, list)) else 0
        nums = m.get('OwnNumbers', [])
        self.own_number = nums[0] if nums else ''
        self.operator = self.props.get(self.MM + '.Modem.Modem3gpp', {}).get('OperatorName', '')
        self.ready = state >= 8
        name = MODEM_STATES.get(state, str(state))
        if state == 2:
            text = 'SIM locked'
        elif state == 3:
            text = 'Modem off'
        elif state == -1:
            text = 'Modem failed (no SIM?)'
        elif self.ready:
            text = self.operator or 'Connected'
        else:
            text = 'Modem ' + name
        self._status(text)

    def _owner_changed(self, *a):
        self.refresh()

    def _objects_changed(self, conn, sender, path, iface, signal, params):
        self.refresh()

    def _props_changed(self, conn, sender, path, iface, signal, params):
        changed_iface, changed, _ = params.unpack()
        if path == self.modem:
            self.props.setdefault(changed_iface, {}).update(changed)
            self._update()
        elif path in self.calls and changed_iface == self.MM + '.Call':
            c = self.calls[path]
            if 'State' in changed:
                self._set_call_state(path, changed['State'])
            if 'Number' in changed:
                c['number'] = changed['Number']
        elif path in self.sms_refs and changed_iface == self.MM + '.Sms' and 'State' in changed:
            st = SMS_STATES.get(changed['State'], 'unknown')
            if st == 'sent':
                self._emit(self.on_sms_state, self.sms_refs.pop(path), 'sent')
                self._call(self.modem, self.MM + '.Modem.Messaging', 'Delete', self.GLib.Variant('(o)', (path,)))
        elif changed_iface == self.MM + '.Sms' and changed.get('State') == 3:
            self._read_sms(path)

    # ---- calls
    def _track_call(self, path):
        p = self._get_all(path, self.MM + '.Call')
        c = {'path': path, 'number': p.get('Number', ''), 'incoming': p.get('Direction', 0) == 1,
             'state': CALL_STATES.get(p.get('State', 0), 'unknown'), 'start': time.time()}
        self.calls[path] = c
        self._emit(self.on_call, dict(c))

    def _voice_signal(self, conn, sender, path, iface, signal, params):
        if path != self.modem:
            return
        (p,) = params.unpack()
        if signal == 'CallAdded':
            self._track_call(p)
        elif signal == 'CallDeleted' and p in self.calls:
            c = self.calls.pop(p)
            if c['state'] != 'terminated':
                c['state'] = 'terminated'
                self._emit(self.on_call, dict(c))

    def _call_state(self, conn, sender, path, iface, signal, params):
        if path in self.calls:
            old, new, reason = params.unpack()
            self._set_call_state(path, new)

    def _set_call_state(self, path, state):
        c = self.calls.get(path)
        if not c:
            return
        s = CALL_STATES.get(state, 'unknown')
        if s == c['state']:
            return
        c['state'] = s
        if s == 'active' and 'answered' not in c:
            c['answered'] = time.time()
        self._emit(self.on_call, dict(c))

    def dial(self, number):
        if not self.modem or self.MM + '.Modem.Voice' not in self.props:
            self.log('dial: no modem with voice')
            return ''
        v = self.GLib.Variant('(a{sv})', ({'number': self.GLib.Variant('s', number)},))

        def created(out, err):
            if out:
                path = out[0]
                self._track_call(path)
                self._call(path, self.MM + '.Call', 'Start', None)
        self._call(self.modem, self.MM + '.Modem.Voice', 'CreateCall', v, created)
        return 'pending'

    def answer(self, path):
        self._call(path, self.MM + '.Call', 'Accept', None)

    def hangup(self, path):
        self._call(path, self.MM + '.Call', 'Hangup', None)

    def dtmf(self, path, tones):
        self._call(path, self.MM + '.Call', 'SendDtmf', self.GLib.Variant('(s)', (tones,)))

    # ---- texts
    def send_sms(self, number, text, ref):
        if not self.modem or self.MM + '.Modem.Messaging' not in self.props:
            self._emit(self.on_sms_state, ref, 'failed')
            return
        v = self.GLib.Variant('(a{sv})', ({'number': self.GLib.Variant('s', number),
                                           'text': self.GLib.Variant('s', text)},))

        def created(out, err):
            if not out:
                self._emit(self.on_sms_state, ref, 'failed')
                return
            path = out[0]
            self.sms_refs[path] = ref
            self._emit(self.on_sms_state, ref, 'sending')

            def sent(o, e):
                if e:
                    self.sms_refs.pop(path, None)
                    self._emit(self.on_sms_state, ref, 'failed')
            self._call(path, self.MM + '.Sms', 'Send', None, sent, timeout=60000)
        self._call(self.modem, self.MM + '.Modem.Messaging', 'Create', v, created)

    def _sms_added(self, conn, sender, path, iface, signal, params):
        if path != self.modem:
            return
        sms, received = params.unpack()
        if received:
            self._read_sms(sms)

    def _read_sms(self, path):
        if path in self.seen_sms:
            return
        p = self._get_all(path, self.MM + '.Sms')
        if p.get('State') != 3:         # still arriving (multipart): PropertiesChanged brings it back
            return
        self.seen_sms.add(path)
        when = parse_mm_time(p.get('Timestamp', ''))
        self._emit(self.on_sms, p.get('Number', ''), p.get('Text', ''), when, True, '')
        # kept in our own store now; free the modem's memory
        self._call(self.modem, self.MM + '.Modem.Messaging', 'Delete', self.GLib.Variant('(o)', (path,)))


def parse_mm_time(ts):
    """ModemManager's timestamps look like 2026-12-24T10:15:30+01 (ISO 8601, short zone); seconds since 1970."""
    import datetime
    if not ts:
        return time.time()
    s = ts.strip()
    if len(s) >= 3 and s[-3] in '+-' and s[-2:].isdigit():
        s += ':00'
    try:
        return datetime.datetime.fromisoformat(s).timestamp()
    except ValueError:
        return time.time()
