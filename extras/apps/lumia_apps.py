#!/usr/bin/env python3
"""Shared code of the Lumia apps (extras/apps): lumia-browser, lumia-phone and lumia-messaging.

They are our own Qt Quick apps laid out like the Windows 10 Mobile apps of the same names (Microsoft Edge, Phone,
Messaging), whose page structure, command bars and labels were read from the phone's FFU (extras/README.md). PyQt5
runs them with Qt Quick Controls 2's Universal style, which is Qt's own take on the same design language.

What this module gives each app:
- prepare(): the environment before Qt starts: scale 4 (1440x2560 is 360x640 logical pixels, the effective size the
  Windows 10 Mobile layouts were drawn for, where the session uses 2), the Universal style, and for the browser
  Qt WebEngine's shared OpenGL context;
- Lumia: the object QML sees as `lumia`: dark or light and the accent colour (from the desktop's colour scheme, as
  the keyboard does), settings, clipboard, opening files, logging;
- IconProvider: `image://icon/NAME[,NAME...]/COLOR`, a Breeze icon recoloured to one colour;
- Contacts: the desktop's contacts as vCards in ~/.local/share/kpeoplevcard (what KDE's People uses), read and added;
- single_instance(): a second start hands its arguments to the running app and quits;
- TestRun: on a test boot (D:\\linux\\apps.flag) each app opens its pages one by one, saves a screenshot of each and
  logs every QML warning, then quits (lumia-apps-test runs them and lumia-apps-log copies the results to
  D:\\linux\\logs).

Nothing here touches hardware. Data lives in ~/.local/share/lumia-APP and ~/.config/lumia-apps.conf.
"""

import configparser
import ctypes
import json
import os
import re
import sys
import time
import traceback

LIB_DIR = os.path.dirname(os.path.abspath(__file__))
QML_DIR = os.path.join(LIB_DIR, 'qml')
RUN_DIR = '/run/lumia-apps'
TEST_DIR = RUN_DIR + '/test'
CONF = os.path.expanduser('~/.config/lumia-apps.conf')
VCARD_DIR = os.path.expanduser('~/.local/share/kpeoplevcard')


def data_dir(app):
    d = os.path.expanduser('~/.local/share/' + app)
    os.makedirs(d, exist_ok=True)
    return d


def config(app):
    """[common] then [APP] of ~/.config/lumia-apps.conf, as one dict (APP wins)."""
    cp = configparser.ConfigParser()
    try:
        cp.read(CONF)
    except configparser.Error:
        pass
    out = {}
    for sec in ('common', app):
        if cp.has_section(sec):
            out.update(cp.items(sec))
    return out


def mode():
    """'test' on a test boot (lumia-apps-boot writes it), else 'normal'."""
    try:
        with open(RUN_DIR + '/mode') as f:
            return f.read().strip() or 'normal'
    except OSError:
        return 'normal'


class Log:
    """Lines to stderr (the journal), and in a test run also to TEST_DIR/APP.log."""

    def __init__(self, app, to_file=False):
        self.app = app
        self.f = None
        self.t0 = time.monotonic()
        if to_file:
            try:
                os.makedirs(TEST_DIR, exist_ok=True)
                self.f = open(os.path.join(TEST_DIR, app + '.log'), 'a', buffering=1)
            except OSError:
                self.f = None

    def __call__(self, msg):
        line = '%s: %7.2f %s' % (self.app, time.monotonic() - self.t0, msg)
        print(line, file=sys.stderr, flush=True)
        if self.f:
            self.f.write(line + '\n')


def prepare(app, webengine=False):
    """Set up the environment; call before anything creates a QGuiApplication."""
    cfg = config(app)
    os.environ['QT_SCALE_FACTOR'] = cfg.get('scale', '4')
    for v in ('QT_SCREEN_SCALE_FACTORS', 'QT_AUTO_SCREEN_SCALE_FACTOR', 'QT_ENABLE_HIGHDPI_SCALING',
              'QT_SCALE_FACTOR_ROUNDING_POLICY', 'QT_QUICK_CONTROLS_STYLE_PATH'):
        os.environ.pop(v, None)
    os.environ['QT_QUICK_CONTROLS_STYLE'] = 'Universal'
    if webengine:
        os.environ.setdefault('QTWEBENGINE_DIALOG_SET', 'QtQuickControls2')
        from PyQt5.QtCore import QCoreApplication, Qt
        QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
        try:        # QtWebEngine::initialize(), as a C++ app calls it before its QGuiApplication
            lib = ctypes.CDLL('libQt5WebEngine.so.5', mode=ctypes.RTLD_GLOBAL)
            getattr(lib, '_ZN11QtWebEngine10initializeEv')()
        except (OSError, AttributeError) as e:
            print('%s: QtWebEngine::initialize() not called: %s' % (app, e), file=sys.stderr)
    return cfg


def log_errors(log):
    """Python errors in slots and QML callbacks: logged (once in full, then counted), never fatal."""
    seen = {}

    def hook(t, v, tb):
        key = (t.__name__, str(v))
        seen[key] = seen.get(key, 0) + 1
        if seen[key] == 1:
            log('error: ' + ''.join(traceback.format_exception(t, v, tb)).rstrip().replace('\n', '\n    '))
        elif seen[key] in (10, 100, 1000):
            log('error: %s: %s (%d times)' % (key[0], key[1], seen[key]))
    sys.excepthook = hook


# ---------------------------------------------------------------- contacts (vCards, no Qt)

def _vunescape(s):
    return s.replace('\\n', ' ').replace('\\,', ',').replace('\\;', ';').replace('\\\\', '\\')


def parse_vcards(text):
    """[{'name', 'numbers': [(kind, number)], 'uid'}] from vCard text (FN, N, TEL, UID; folded lines)."""
    text = re.sub(r'\r?\n[ \t]', '', text)
    out = []
    cur = None
    for line in text.splitlines():
        if ':' not in line:
            continue
        key, val = line.split(':', 1)
        name = key.split(';')[0].upper()
        if '.' in name:                     # item1.TEL
            name = name.split('.', 1)[1]
        if name == 'BEGIN' and val.strip().upper() == 'VCARD':
            cur = {'name': '', 'n': '', 'numbers': [], 'uid': ''}
        elif cur is None:
            continue
        elif name == 'FN':
            cur['name'] = _vunescape(val.strip())
        elif name == 'N':
            parts = [_vunescape(p) for p in val.split(';')]
            cur['n'] = ' '.join(p for p in (parts[1:2] + parts[0:1]) if p).strip()
        elif name == 'UID':
            cur['uid'] = val.strip()
        elif name == 'TEL':
            params = key.upper()
            kind = 'Mobile' if 'CELL' in params else 'Work' if 'WORK' in params else \
                'Home' if 'HOME' in params else 'Phone'
            num = val.strip()
            if num.lower().startswith('tel:'):
                num = num[4:]
            if num:
                cur['numbers'].append((kind, num))
        elif name == 'END' and val.strip().upper() == 'VCARD':
            cur['name'] = cur['name'] or cur['n'] or (cur['numbers'][0][1] if cur['numbers'] else '')
            del cur['n']
            if cur['name']:
                out.append(cur)
            cur = None
    return out


def digits(number):
    """The digits of a phone number, with a leading + kept: for matching numbers written differently."""
    number = number or ''
    d = re.sub(r'[^0-9]', '', number)
    return ('+' + d) if number.strip().startswith('+') else d


def number_from_uri(arg):
    """The number of a tel:, sms: or smsto: link (URL-decoded, without ?body=...), or ARG itself."""
    from urllib.parse import unquote
    m = re.match(r'^(tel|sms|smsto|callto):(?://)?([^?;]*)', arg or '', re.I)
    return unquote(m.group(2)).strip() if m else (arg or '').strip()


def same_number(a, b):
    """True if two numbers are the same line: equal digits, or equal last 9 digits (country code or trunk 0)."""
    da, db = re.sub(r'\D', '', a or ''), re.sub(r'\D', '', b or '')
    if not da or not db:
        return False
    if da == db:
        return True
    return len(da) >= 9 and len(db) >= 9 and da[-9:] == db[-9:]


def search_contacts(contacts, text):
    """Contacts whose name has a word starting with TEXT, or whose number contains TEXT's digits."""
    t = (text or '').strip().lower()
    if not t:
        return list(contacts)
    d = re.sub(r'\D', '', t)
    out = []
    for c in contacts:
        name = c['name'].lower()
        if name.startswith(t) or any(w.startswith(t) for w in name.split()) or \
                (d and any(d in re.sub(r'\D', '', n) for _, n in c['numbers'])):
            out.append(c)
    return out


class ContactBook:
    """The vCards in VCARD_DIR (each .vcf file one or more contacts)."""

    def __init__(self, directory=VCARD_DIR):
        self.dir = directory
        self.contacts = []
        self.stamp = None

    def load(self):
        try:
            files = sorted(f for f in os.listdir(self.dir) if f.lower().endswith('.vcf'))
            stamp = [(f, os.stat(os.path.join(self.dir, f)).st_mtime) for f in files]
        except OSError:
            files, stamp = [], []
        if stamp == self.stamp:
            return self.contacts
        out = []
        for f in files:
            try:
                with open(os.path.join(self.dir, f), encoding='utf-8', errors='replace') as fh:
                    out.extend(parse_vcards(fh.read()))
            except OSError:
                pass
        out.sort(key=lambda c: c['name'].lower())
        self.contacts, self.stamp = out, stamp
        return out

    def name_for(self, number):
        for c in self.load():
            for kind, n in c['numbers']:
                if same_number(n, number):
                    return c['name'], kind
        return '', ''

    def search(self, text):
        return search_contacts(self.load(), text)

    def add(self, name, number, kind='CELL'):
        """Write a new contact as its own .vcf file; returns its path."""
        os.makedirs(self.dir, exist_ok=True)
        uid = 'lumia-%d' % int(time.time() * 1000)
        esc = name.replace('\\', '\\\\').replace(',', '\\,').replace(';', '\\;')
        text = 'BEGIN:VCARD\r\nVERSION:3.0\r\nUID:%s\r\nFN:%s\r\nN:;%s;;;\r\nTEL;TYPE=%s:%s\r\nEND:VCARD\r\n' % (
            uid, esc, esc, kind, number)
        path = os.path.join(self.dir, uid + '.vcf')
        with open(path + '.new', 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(path + '.new', path)
        self.stamp = None
        return path


def initials(name):
    """Up to two letters for a person picture; '' for a bare number."""
    words = [w for w in re.split(r'\s+', (name or '').strip()) if w and w[0].isalpha()]
    if not words:
        return ''
    if len(words) == 1:
        return words[0][0].upper()
    return (words[0][0] + words[-1][0]).upper()


class JsonStore:
    """A small JSON file written atomically (settings, lists)."""

    def __init__(self, path, default):
        self.path = path            # None: kept in memory only (test runs)
        self.data = default
        if not path:
            return
        try:
            with open(path, encoding='utf-8') as f:
                loaded = json.load(f)
            if isinstance(loaded, type(default)):
                self.data = loaded
        except (OSError, ValueError):
            pass

    def save(self):
        if not self.path:
            return
        tmp = self.path + '.new'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)


# ---------------------------------------------------------------- Qt side (imported only when Qt runs)

def qt_classes():
    """Define the Qt classes; separate so the self-tests of the apps run without Qt."""
    from PyQt5.QtCore import (QObject, QSize, QTimer, QUrl, Qt, pyqtProperty, pyqtSignal, pyqtSlot,
                              QMetaObject, Q_ARG, Q_RETURN_ARG, QVariant)  # noqa: F401
    from PyQt5.QtGui import QColor, QDesktopServices, QGuiApplication, QIcon, QPainter, QPixmap
    from PyQt5.QtQuick import QQuickImageProvider
    from PyQt5.QtNetwork import QLocalServer, QLocalSocket

    class IconProvider(QQuickImageProvider):
        """image://icon/NAME[,NAME...][/COLOR]: the first theme icon that exists, in one colour."""

        # Breeze draws its 16-32 px action icons as one-colour line art and its 48 px and larger ones
        # in full colour; a full-colour drawing painted in one colour is a solid blob (the phone's first
        # run showed a disc for view-history and a blank page for x-office-contact). So a glyph in one
        # colour is drawn from the line-art SVG, scaled up by the SVG engine.
        LINE_ART = [(c, s) for c in ('actions', 'status', 'places', 'devices', 'emblems', 'categories', 'apps')
                    for s in ('24', '22', '32', '16')]

        def __init__(self, log):
            super().__init__(QQuickImageProvider.Pixmap)
            self.log = log
            self.missing = set()
            self.files = {}
            if not QIcon.hasThemeIcon('go-previous'):
                QIcon.setThemeName('breeze')

        def line_art(self, name):
            """The path of NAME's one-colour SVG in the icon theme (or Breeze), or ''."""
            if name not in self.files:
                self.files[name] = ''
                themes = [t for t in dict.fromkeys((QIcon.themeName(), 'breeze')) if t]
                for path in (os.path.join(b, t, c, s, name + '.svg') for b in QIcon.themeSearchPaths()
                             for t in themes for c, s in self.LINE_ART):
                    try:
                        with open(path, encoding='utf-8', errors='replace') as f:
                            svg = f.read(4096)
                    except OSError:
                        continue
                    if 'ColorScheme-' in svg or 'currentColor' in svg:
                        self.files[name] = path
                        break
            return self.files[name]

        def requestPixmap(self, ident, requested):
            names, _, color = ident.partition('/')
            side = max(requested.width(), requested.height(), 16) if requested.isValid() else 64
            pm = QPixmap(side, side)
            pm.fill(Qt.transparent)
            icons = []
            if color:
                icons = [QIcon(f) for f in map(self.line_art, names.split(',')) if f]
            icons += [QIcon.fromTheme(n) for n in names.split(',')]
            for icon in icons:
                if icon.isNull():
                    continue
                got = icon.pixmap(QSize(side, side))
                if got.isNull():
                    continue
                pm = got
                if pm.width() != side:
                    pm = pm.scaled(side, side, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                break
            else:
                if names not in self.missing:
                    self.missing.add(names)
                    self.log('icon missing: ' + names)
            if color:
                c = QColor(color if color.startswith('#') else '#' + color)
                if c.isValid():
                    p = QPainter(pm)
                    p.setCompositionMode(QPainter.CompositionMode_SourceIn)
                    p.fillRect(pm.rect(), c)
                    p.end()
            return pm, pm.size()

    class Lumia(QObject):
        """`lumia` in QML."""
        themeChanged = pyqtSignal()
        message = pyqtSignal(str)               # arguments from a second start (single_instance)

        def __init__(self, app, name, log, cfg, test, demo):
            super().__init__()
            self.app, self.name, self.log, self.cfg = app, name, log, cfg
            self._test, self._demo = test, demo
            self._dark, self._accent = True, QColor('#0078d7')
            self.settings = JsonStore(os.path.join(data_dir(name), 'settings.json'), {})
            self.restyle('start')
            try:
                app.paletteChanged.connect(lambda _p: QTimer.singleShot(0, lambda: self.restyle('colour scheme')))
            except (AttributeError, TypeError):
                pass

        def restyle(self, why):
            pal = QGuiApplication.palette()
            theme = self.cfg.get('theme', 'auto')
            dark = theme == 'dark' if theme in ('dark', 'light') else pal.window().color().lightness() < 128
            acc = QColor(self.cfg['accent']) if self.cfg.get('accent') else pal.highlight().color()
            if not acc.isValid():
                acc = QColor('#0078d7')
            if (dark, acc.name()) != (self._dark, self._accent.name()) or why == 'start':
                self._dark, self._accent = dark, acc
                self.log('theme: %s, accent %s (%s)' % ('dark' if dark else 'light', acc.name(), why))
                self.themeChanged.emit()

        @pyqtProperty(bool, notify=themeChanged)
        def dark(self):
            return self._dark

        @pyqtProperty(QColor, notify=themeChanged)
        def accent(self):
            return self._accent

        @pyqtProperty(str, constant=True)
        def appName(self):
            return self.name

        @pyqtProperty(bool, constant=True)
        def testRun(self):
            return self._test

        @pyqtProperty(bool, constant=True)
        def demo(self):
            return self._demo

        @pyqtSlot(str)
        def note(self, msg):
            self.log('qml: ' + msg)

        @pyqtSlot(str, 'QVariant', result='QVariant')
        def setting(self, key, default):
            return self.settings.data.get(key, default)

        @pyqtSlot(str, 'QVariant')
        def setSetting(self, key, value):
            if self.settings.data.get(key) != value:
                self.settings.data[key] = value
                self.settings.save()

        @pyqtSlot(str)
        def copyText(self, text):
            QGuiApplication.clipboard().setText(text)

        @pyqtSlot(result=str)
        def clipboardText(self):
            return QGuiApplication.clipboard().text()

        @pyqtSlot(str, result=bool)
        def openExternally(self, url):
            u = QUrl(url) if '://' in url or url.startswith(('tel:', 'sms:', 'mailto:')) else QUrl.fromLocalFile(url)
            ok = QDesktopServices.openUrl(u)
            self.log('open %s: %s' % (u.scheme() or 'file', ok))
            return ok

        @pyqtSlot(str, result=str)
        def initials(self, name):
            return initials(name)

        @pyqtSlot(result=str)
        def homeDir(self):
            return os.path.expanduser('~')

    def single_instance(name, args, log):
        """None if another instance took ARGS; else a QLocalServer for later starts."""
        key = '%s-%d' % (name, os.getuid())
        s = QLocalSocket()
        s.connectToServer(key)
        if s.waitForConnected(300):
            s.write(json.dumps(args).encode() + b'\n')
            s.waitForBytesWritten(1000)
            s.disconnectFromServer()
            log('already running: handed over %r' % (args,))
            return None
        QLocalServer.removeServer(key)
        server = QLocalServer()
        server.listen(key)
        return server

    def serve(server, lumia):
        def on_conn():
            c = server.nextPendingConnection()
            if c is None:
                return

            def read():
                while c.canReadLine():
                    try:
                        args = json.loads(bytes(c.readLine()).decode())
                    except ValueError:
                        continue
                    lumia.message.emit(json.dumps(args))
            c.readyRead.connect(read)
        server.newConnection.connect(on_conn)

    class TestRun(QObject):
        """Open each page of the app (the root's testStep(name) function), save a screenshot, log, quit."""

        def __init__(self, app, engine, window, root, name, steps, log):
            super().__init__()
            self.app, self.engine, self.win, self.root = app, engine, window, root
            self.name, self.steps, self.log = name, list(steps), log
            self.i = 0
            self.warnings = 0
            os.makedirs(TEST_DIR, exist_ok=True)
            engine.warnings.connect(self.on_warnings)

        def on_warnings(self, errs):
            for e in errs:
                self.warnings += 1
                self.log('qml warning: ' + e.toString())

        def start(self, delay_ms=2500):
            QTimer.singleShot(delay_ms, self.next)

        def next(self):
            if self.i >= len(self.steps):
                self.log('test run done: %d steps, %d QML warnings' % (len(self.steps), self.warnings))
                with open(os.path.join(TEST_DIR, self.name + '.done'), 'w') as f:
                    f.write('%d %d\n' % (len(self.steps), self.warnings))
                QTimer.singleShot(300, self.app.quit)
                return
            step, wait_ms = self.steps[self.i]
            self.i += 1
            try:
                ok = QMetaObject.invokeMethod(self.root, 'testStep', Q_RETURN_ARG(QVariant), Q_ARG(QVariant, step))
                self.log('step %d %s: %s' % (self.i, step, ok))
            except Exception as e:      # a missing step function is logged, the run goes on
                self.log('step %d %s failed: %s' % (self.i, step, e))
            QTimer.singleShot(wait_ms, lambda: self.shot(step))

        def shot(self, step):
            try:
                img = self.win.grabWindow()
                if img.width() > 800:
                    img = img.scaledToWidth(img.width() // 2, Qt.SmoothTransformation)
                path = os.path.join(TEST_DIR, '%s-%02d-%s.jpg' % (self.name, self.i, re.sub(r'\W', '_', step)))
                ok = img.save(path, 'JPG', 85) or img.save(path[:-4] + '.png')
                self.log('screenshot %s: %s (%dx%d)' % (os.path.basename(path), ok, img.width(), img.height()))
            except Exception as e:
                self.log('screenshot failed: %s' % e)
            QTimer.singleShot(100, self.next)

    return IconProvider, Lumia, single_instance, serve, TestRun


def run(name, qml_file, make_backends, test_steps, argv, webengine=False, icon='', show=True, instance=None,
        exit_now=False, log_name=None):
    """Start app NAME with QML_FILE. make_backends(lumia, log, args) returns {context name: object}. A
    --test-run argument (or LUMIA_APPS_TEST_RUN=1) runs TEST_STEPS [(step, wait ms)] and quits. SHOW False: the
    QML shows its windows itself (a test run still shows the root). INSTANCE: the single-instance name (default
    NAME), for two programs that share NAME's data; LOG_NAME: their log's name (default NAME). EXIT_NOW: when the
    event loop ends (after the aboutToQuit handlers), the process ends at once, without Qt Quick's teardown
    (lumia-glance's test run crashed there on the phone, 2026-12-25: a null call in libQt5Quick after its last
    step)."""
    test = '--test-run' in argv or os.environ.get('LUMIA_APPS_TEST_RUN') == '1'
    demo = test or '--demo' in argv
    args = [a for a in argv[1:] if not a.startswith('--')]
    log = Log(log_name or name, to_file=test or mode() == 'test')
    log_errors(log)
    cfg = prepare(name, webengine)
    from PyQt5.QtCore import QUrl
    from PyQt5.QtGui import QGuiApplication, QIcon
    from PyQt5.QtQml import QQmlApplicationEngine
    IconProvider, Lumia, single_instance, serve, TestRun = qt_classes()

    app = QGuiApplication(argv[:1])
    app.setApplicationName(name)
    app.setOrganizationName('lumia')
    app.setDesktopFileName(name)
    server = None if test else single_instance(instance or name, args, log)
    if server is None and not test:
        return 0
    lumia = Lumia(app, name, log, cfg, test, demo)
    app.setWindowIcon(QIcon.fromTheme(cfg.get('icon', icon)))
    if server is not None:
        serve(server, lumia)
    engine = QQmlApplicationEngine()
    engine.addImportPath(QML_DIR)
    engine.addImageProvider('icon', IconProvider(log))
    backends = make_backends(lumia, log, args)
    ctx = engine.rootContext()
    ctx.setContextProperty('lumia', lumia)
    for k, v in backends.items():
        ctx.setContextProperty(k, v)
    if not test:
        engine.warnings.connect(lambda errs: [log('qml warning: ' + e.toString()) for e in errs])
    load_errs = []                      # the errors of a load that fails (a test run hooks its warnings up later)
    engine.warnings.connect(load_errs.extend)
    t0 = time.monotonic()
    engine.load(QUrl.fromLocalFile(qml_file))
    engine.warnings.disconnect(load_errs.extend)
    roots = engine.rootObjects()
    if not roots:
        for e in load_errs:
            log('qml error: ' + e.toString())
        log('the QML did not load')
        return 1
    win = roots[0]
    log('loaded in %.2f s (%s, scale %s)' % (time.monotonic() - t0, os.path.basename(qml_file),
                                             os.environ.get('QT_SCALE_FACTOR')))
    if show or test:
        win.showMaximized()
    keep = [lumia, backends, server, engine]
    if test:
        tr = TestRun(app, engine, win, win, name, test_steps, log)
        keep.append(tr)
        tr.start()
    rc = app.exec_()
    if exit_now:
        for f in (sys.stdout, sys.stderr):
            try:
                f.flush()
            except (OSError, ValueError):
                pass
        os._exit(rc)
    # The QML goes first, while the backends and the app still exist: Python would otherwise free the backends
    # first and the bindings would read null (the browser's first run on the phone logged 5 such TypeErrors at
    # exit). Deleting the engine also ends the web views before the app, as Qt WebEngine wants.
    from PyQt5 import sip
    sip.delete(engine)
    del keep
    return rc
