#!/usr/bin/env python3
"""mail_lib: lumia-mail's logic without Qt (extras/apps/mail; our own code).

- PROVIDERS and guess_servers(): the server settings of the common providers (Add an account);
- Secrets: passwords in the desktop's Secret Service when it is open (no prompt), else in a 0600 file;
- Store: the local copy of folders and messages (SQLite);
- Imap / send_smtp(): the network, stdlib imaplib and smtplib only; FakeImap / FakeSmtp stand in for them in test
  runs and self-tests (no network);
- sync_folder(): what changed in a folder since the last sync (new messages, flags, removed ones);
- summarize() / parse_body() / view_html() / text_html(): reading messages (MIME, HTML made safe to show);
- build_message() / reply_fields(): writing them;
- list_time(), group_name(), full_time(): the times and groups the message list and reading pane show.
"""

import base64
import calendar
import email
import email.policy
import email.utils
import html
import imaplib
import json
import os
import re
import smtplib
import socket
import sqlite3
import ssl
import subprocess
import time
from email.header import decode_header, make_header
from email.message import EmailMessage

MAX_FULL = 300 * 1024           # messages up to this size are downloaded whole while syncing; bigger ones on open
FIRST_SYNC_LIMIT = 200          # the newest this many messages of a folder (within the window) are kept

PROVIDERS = [
    {'id': 'outlook', 'name': 'Outlook.com', 'detail': 'Outlook.com, Live.com, Hotmail, MSN', 'short': 'Outlook',
     'imap': ('outlook.office365.com', 993, 'ssl'), 'smtp': ('smtp-mail.outlook.com', 587, 'starttls'),
     'domains': ['outlook.com', 'hotmail.com', 'live.com', 'msn.com', 'passport.com'], 'save_sent': False,
     'hint': 'Microsoft accounts may refuse a password here: they want a sign-in this app doesn\'t have (OAuth).'},
    {'id': 'google', 'name': 'Google', 'detail': 'Gmail', 'short': 'Gmail',
     'imap': ('imap.gmail.com', 993, 'ssl'), 'smtp': ('smtp.gmail.com', 465, 'ssl'),
     'domains': ['gmail.com', 'googlemail.com'], 'save_sent': False,
     'hint': 'Use an app password: Google Account > Security > 2-Step Verification > App passwords.'},
    {'id': 'yahoo', 'name': 'Yahoo! Mail', 'detail': 'Yahoo! Mail', 'short': 'Yahoo!',
     'imap': ('imap.mail.yahoo.com', 993, 'ssl'), 'smtp': ('smtp.mail.yahoo.com', 465, 'ssl'),
     'domains': ['yahoo.com', 'ymail.com', 'rocketmail.com'], 'save_sent': False,
     'hint': 'Use an app password: Yahoo Account Security > Generate app password.'},
    {'id': 'icloud', 'name': 'iCloud', 'detail': 'iCloud Mail', 'short': 'iCloud',
     'imap': ('imap.mail.me.com', 993, 'ssl'), 'smtp': ('smtp.mail.me.com', 587, 'starttls'),
     'domains': ['icloud.com', 'me.com', 'mac.com'], 'save_sent': True,
     'hint': 'Use an app-specific password from appleid.apple.com.'},
    {'id': 'other', 'name': 'Other account', 'detail': 'IMAP', 'short': '', 'imap': None, 'smtp': None,
     'domains': [], 'save_sent': True, 'hint': ''},
    {'id': 'advanced', 'name': 'Advanced setup', 'detail': 'Internet email with your own server settings',
     'short': '', 'imap': None, 'smtp': None, 'domains': [], 'save_sent': True, 'hint': ''},
]
PROVIDER = {p['id']: p for p in PROVIDERS}

SYNC_EVERY = [(15, 'every 15 minutes'), (30, 'every 30 minutes'), (60, 'hourly'), (120, 'every 2 hours'),
              (0, 'manually')]
SYNC_DAYS = [(3, 'the last 3 days'), (7, 'the last 7 days'), (14, 'the last 2 weeks'), (30, 'the last month'),
             (90, 'the last 3 months'), (0, 'any time')]

ROLE_NAMES = {'inbox': 'Inbox', 'drafts': 'Drafts', 'sent': 'Sent Items', 'archive': 'Archive', 'junk': 'Junk Email',
              'trash': 'Deleted Items'}
ROLE_ORDER = ['inbox', 'drafts', 'sent', 'archive', 'junk', 'trash']
ROLE_FLAGS = {'\\inbox': 'inbox', '\\drafts': 'drafts', '\\sent': 'sent', '\\junk': 'junk', '\\spam': 'junk',
              '\\trash': 'trash', '\\archive': 'archive', '\\all': 'all', '\\flagged': 'starred'}
ROLE_GUESS = {'drafts': 'drafts', 'draft': 'drafts', 'sent': 'sent', 'sent items': 'sent', 'sent mail': 'sent',
              'sent messages': 'sent', 'junk': 'junk', 'junk email': 'junk', 'junk e-mail': 'junk', 'spam': 'junk',
              'bulk mail': 'junk', 'trash': 'trash', 'deleted': 'trash', 'deleted items': 'trash',
              'deleted messages': 'trash', 'bin': 'trash', 'archive': 'archive', 'archives': 'archive'}

MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


class MailError(Exception):
    """A failure to show the user as it is."""


# ---------------------------------------------------------------- accounts and servers

def domain_of(address):
    return address.rsplit('@', 1)[-1].strip().lower() if '@' in address else ''


def provider_for(address):
    d = domain_of(address)
    for p in PROVIDERS:
        if d in p['domains']:
            return p
    return None


def guess_servers(address, provider_id=''):
    """{'imap_host', 'imap_port', 'imap_ssl', 'smtp_host', 'smtp_port', 'smtp_ssl', 'provider', 'save_sent'}."""
    p = PROVIDER.get(provider_id) if provider_id in ('outlook', 'google', 'yahoo', 'icloud') else None
    p = p or provider_for(address)
    if p and p['imap']:
        return {'imap_host': p['imap'][0], 'imap_port': p['imap'][1], 'imap_ssl': p['imap'][2],
                'smtp_host': p['smtp'][0], 'smtp_port': p['smtp'][1], 'smtp_ssl': p['smtp'][2],
                'provider': p['id'], 'save_sent': p['save_sent']}
    d = domain_of(address)
    return {'imap_host': 'imap.' + d if d else '', 'imap_port': 993, 'imap_ssl': 'ssl',
            'smtp_host': 'smtp.' + d if d else '', 'smtp_port': 587, 'smtp_ssl': 'starttls',
            'provider': 'other', 'save_sent': True}


def new_account(address, display, provider_id='', **over):
    """A complete account dict (what accounts.json keeps; no password)."""
    a = {'id': '', 'address': address.strip(), 'display': display.strip(), 'user': address.strip(),
         'smtp_auth': True, 'smtp_same': True, 'smtp_user': '', 'sync_every': 15, 'sync_days': 30,
         'secret': '', 'notify': True}
    a.update(guess_servers(address, provider_id))
    p = PROVIDER.get(a['provider'])
    a['name'] = (p['short'] if p and p['short'] else domain_of(address)) or address
    for k, v in over.items():
        if v is not None and v != '':
            a[k] = v
    for k in ('imap_port', 'smtp_port', 'sync_every', 'sync_days'):
        a[k] = int(a[k])
    a['id'] = a['id'] or re.sub(r'[^a-z0-9]+', '-', a['address'].lower()).strip('-')
    return a


def check_account(a):
    """'' or what is missing, in the words of the sign-in page."""
    if not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', a.get('address', '')):
        return 'Enter a valid email address.'
    if not a.get('imap_host'):
        return 'Enter the incoming email server.'
    if not a.get('smtp_host'):
        return 'Enter the outgoing (SMTP) email server.'
    return ''


# ---------------------------------------------------------------- passwords

class Secrets:
    """Passwords by account key. MEMORY: kept in memory only (test runs). Otherwise the Secret Service
    (secret-tool, service lumia-mail) when its default collection answers and is unlocked, so nothing asks for a
    wallet password; else PATH, a JSON file only the user can read (0600)."""

    def __init__(self, path, memory=False, run=subprocess.run):
        self.path, self.memory, self.run = path, memory, run
        self.mem = {}

    def service_open(self):
        try:
            r = self.run(['gdbus', 'call', '--session', '--dest', 'org.freedesktop.secrets', '--object-path',
                          '/org/freedesktop/secrets/aliases/default', '--method',
                          'org.freedesktop.DBus.Properties.Get', 'org.freedesktop.Secret.Collection', 'Locked'],
                         capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            return False
        return r.returncode == 0 and 'false' in r.stdout

    def _file(self):
        try:
            with open(self.path, encoding='utf-8') as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _write(self, d):
        tmp = self.path + '.new'
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(d, f)
        os.chmod(tmp, 0o600)
        os.replace(tmp, self.path)

    def set(self, key, password):
        """Keep PASSWORD; returns where it went: 'memory', 'secret' or 'file'."""
        if self.memory:
            self.mem[key] = password
            return 'memory'
        if self.service_open():
            try:
                r = self.run(['secret-tool', 'store', '--label', 'Mail (lumia-mail): ' + key, 'service',
                              'lumia-mail', 'account', key], input=password, capture_output=True, text=True,
                             timeout=10)
                if r.returncode == 0:
                    d = self._file()
                    if d.pop(key, None) is not None:
                        self._write(d)
                    return 'secret'
            except (OSError, subprocess.SubprocessError):
                pass
        d = self._file()
        d[key] = password
        self._write(d)
        return 'file'

    def get(self, key, where):
        if self.memory:
            return self.mem.get(key)
        if where == 'secret':
            if not self.service_open():
                return None
            try:
                r = self.run(['secret-tool', 'lookup', 'service', 'lumia-mail', 'account', key],
                             capture_output=True, text=True, timeout=10)
            except (OSError, subprocess.SubprocessError):
                return None
            return r.stdout.rstrip('\n') if r.returncode == 0 and r.stdout else None
        return self._file().get(key)

    def delete(self, key, where):
        if self.memory:
            self.mem.pop(key, None)
            return
        d = self._file()
        if d.pop(key, None) is not None:
            self._write(d)
        if where == 'secret' and self.service_open():
            try:
                self.run(['secret-tool', 'clear', 'service', 'lumia-mail', 'account', key], capture_output=True,
                         timeout=10)
            except (OSError, subprocess.SubprocessError):
                pass


# ---------------------------------------------------------------- IMAP names

def utf7_decode(s):
    """IMAP's modified UTF-7 (RFC 3501 5.1.3) to text."""
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c != '&':
            out.append(c)
            i += 1
            continue
        j = s.find('-', i)
        if j < 0:
            out.append(s[i:])
            break
        if j == i + 1:
            out.append('&')
        else:
            b = s[i + 1:j].replace(',', '/')
            b += '=' * (-len(b) % 4)
            try:
                out.append(base64.b64decode(b).decode('utf-16-be', 'replace'))
            except (ValueError, UnicodeError):
                out.append(s[i:j + 1])
        i = j + 1
    return ''.join(out)


def utf7_encode(s):
    out, buf = [], []

    def flush():
        if buf:
            b = base64.b64encode(''.join(buf).encode('utf-16-be')).decode().rstrip('=').replace('/', ',')
            out.append('&' + b + '-')
            buf.clear()
    for c in s:
        if 0x20 <= ord(c) <= 0x7e:
            flush()
            out.append('&-' if c == '&' else c)
        else:
            buf.append(c)
    flush()
    return ''.join(out)


def quote_mailbox(path):
    return '"' + utf7_encode(path).replace('\\', '\\\\').replace('"', '\\"') + '"'


def _unquote(s):
    s = s.strip()
    if s.upper() == 'NIL':
        return ''
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        return re.sub(r'\\(.)', r'\1', s[1:-1])
    return s


LIST_RE = re.compile(r'^\((?P<flags>[^)]*)\)\s+(?P<delim>"(?:[^"\\]|\\.)*"|NIL)\s+(?P<name>.*)$', re.I)


def parse_list(data):
    """imaplib's LIST answer -> [{'path', 'delim', 'flags'}] (names decoded)."""
    out = []
    pending = None
    for item in data or []:
        if item is None:
            continue
        if isinstance(item, tuple):         # the name came as a literal: (b'(\\X) "/" {5}', b'na me')
            head = item[0].decode('utf-8', 'replace')
            m = LIST_RE.match(re.sub(r'\{\d+\}$', '""', head))
            if m:
                out.append({'path': utf7_decode(item[1].decode('utf-8', 'replace')),
                            'delim': _unquote(m.group('delim')), 'flags': m.group('flags').lower().split()})
            pending = None
            continue
        line = item.decode('utf-8', 'replace') if isinstance(item, bytes) else str(item)
        m = LIST_RE.match(line)
        if not m:
            continue
        out.append({'path': utf7_decode(_unquote(m.group('name'))), 'delim': _unquote(m.group('delim')),
                    'flags': m.group('flags').lower().split()})
    del pending
    return out


def folder_role(path, flags, delim):
    for f in flags:
        if f in ROLE_FLAGS:
            return ROLE_FLAGS[f]
    if path.upper() == 'INBOX':
        return 'inbox'
    leaf = path.rsplit(delim, 1)[-1] if delim else path
    return ROLE_GUESS.get(leaf.strip().lower(), '')


def arrange_folders(listed):
    """LIST entries -> [{'path', 'name', 'role', 'depth', 'selectable', 'delim'}]: one folder per role (the
    first), named as the phone's Mail names them, roles first in its order, then the rest as a tree."""
    seen_roles = set()
    rows = []
    for f in listed:
        role = folder_role(f['path'], f['flags'], f['delim'])
        if role in seen_roles and role in ROLE_NAMES:
            role = ''
        seen_roles.add(role)
        parts = f['path'].split(f['delim']) if f['delim'] else [f['path']]
        rows.append({'path': f['path'], 'leaf': parts[-1], 'depth': len(parts) - 1, 'role': role,
                     'selectable': '\\noselect' not in f['flags'] and '\\nonexistent' not in f['flags'],
                     'delim': f['delim'] or ''})
    for r in rows:
        r['name'] = ROLE_NAMES.get(r['role'], r['leaf'])
    roles = sorted((r for r in rows if r['role'] in ROLE_NAMES), key=lambda r: ROLE_ORDER.index(r['role']))
    rest = sorted((r for r in rows if r['role'] not in ROLE_NAMES), key=lambda r: r['path'].lower())
    for r in rest:
        del r['leaf']
    for r in roles:
        r['depth'] = 0
        del r['leaf']
    return roles + rest


def uid_set(uids):
    """[1, 2, 3, 7, 9, 10] -> '1:3,7,9:10'."""
    uids = sorted(set(int(u) for u in uids))
    out, start, prev = [], None, None
    for u in uids:
        if start is None:
            start = prev = u
        elif u == prev + 1:
            prev = u
        else:
            out.append(str(start) if start == prev else '%d:%d' % (start, prev))
            start = prev = u
    if start is not None:
        out.append(str(start) if start == prev else '%d:%d' % (start, prev))
    return ','.join(out)


def chunks(seq, n):
    seq = list(seq)
    return [seq[i:i + n] for i in range(0, len(seq), n)]


def imap_date(t):
    g = time.gmtime(t)
    return '%02d-%s-%04d' % (g.tm_mday, MONTHS[g.tm_mon - 1], g.tm_year)


FETCH_START = re.compile(rb'^\d+ \(')


def parse_fetch(data):
    """imaplib's FETCH answer -> [{'uid', 'flags', 'size', 'internaldate', 'body', 'header'}]."""
    msgs = []
    cur = None
    for item in data or []:
        if item is None:
            continue
        if isinstance(item, tuple):
            meta, lit = item[0], item[1]
            if FETCH_START.match(meta) or cur is None:
                cur = {'meta': b'', 'lits': {}}
                msgs.append(cur)
            cur['meta'] += meta
            m = re.search(rb'(BODY\[[A-Z0-9.]*\](?:<\d+>)?|RFC822(?:\.HEADER)?)\s*\{\d+\}$', meta, re.I)
            if m:
                cur['lits'][m.group(1).upper().decode()] = lit
        elif isinstance(item, bytes):
            if FETCH_START.match(item):
                cur = {'meta': item, 'lits': {}}
                msgs.append(cur)
            elif cur is not None:
                cur['meta'] += item
    out = []
    for c in msgs:
        meta = c['meta'].decode('utf-8', 'replace')
        m = re.search(r'UID (\d+)', meta)
        if not m:
            continue
        fl = re.search(r'FLAGS \(([^)]*)\)', meta)
        sz = re.search(r'RFC822\.SIZE (\d+)', meta)
        idate = re.search(r'INTERNALDATE "([^"]+)"', meta)
        when = None
        if idate:
            tt = imaplib.Internaldate2tuple(('INTERNALDATE "%s"' % idate.group(1)).encode())
            when = time.mktime(tt) if tt else None
        body = c['lits'].get('BODY[]') or c['lits'].get('RFC822')
        header = c['lits'].get('BODY[HEADER]') or c['lits'].get('RFC822.HEADER')
        out.append({'uid': int(m.group(1)), 'flags': fl.group(1).split() if fl else [],
                    'size': int(sz.group(1)) if sz else 0, 'internaldate': when, 'body': body, 'header': header})
    return out


# ---------------------------------------------------------------- the network

def friendly(e, host=''):
    """An exception -> words for the banner."""
    if isinstance(e, MailError):
        return str(e)
    if isinstance(e, socket.gaierror):
        return 'We couldn\'t find the server %s. Check its name and your connection.' % host
    if isinstance(e, (socket.timeout, TimeoutError)):
        return '%s didn\'t answer in time.' % (host or 'The server')
    if isinstance(e, ssl.SSLError):
        return 'A secure connection to %s failed (%s).' % (host, getattr(e, 'reason', '') or e)
    if isinstance(e, ConnectionRefusedError):
        return '%s refused the connection. Check the port.' % host
    if isinstance(e, smtplib.SMTPAuthenticationError):
        return 'The outgoing server didn\'t accept your user name and password.'
    if isinstance(e, smtplib.SMTPException):
        return 'The outgoing server said: %s' % e
    if isinstance(e, imaplib.IMAP4.error):
        text = str(e)
        m = re.search(r"b'(.*)'", text)
        text = m.group(1) if m else text
        if re.search(r'auth|login|credential|password|invalid', text, re.I):
            return 'Your email address or password isn\'t right. (%s)' % text
        return 'The server said: %s' % text
    if isinstance(e, OSError):
        return '%s: %s' % (host or 'The connection', e.strerror or e)
    return str(e) or e.__class__.__name__


class Imap:
    """One logged-in IMAP connection for an account (stdlib imaplib)."""

    def __init__(self, acct, password, timeout=40):
        self.a = acct
        self.host = acct['imap_host']
        try:
            ctx = ssl.create_default_context()
            port = int(acct.get('imap_port') or 993)
            if acct.get('imap_ssl', 'ssl') == 'ssl':
                self.M = imaplib.IMAP4_SSL(self.host, port, ssl_context=ctx, timeout=timeout)
            else:
                self.M = imaplib.IMAP4(self.host, port, timeout=timeout)
                if acct.get('imap_ssl') == 'starttls':
                    self.M.starttls(ssl_context=ctx)
            user = acct.get('user') or acct['address']
            try:
                self.M.login(user, password or '')
            except UnicodeEncodeError:
                self.M.authenticate('PLAIN', lambda _c: b'\0' + user.encode() + b'\0' + (password or '').encode())
        except Exception as e:
            raise MailError(friendly(e, self.host))
        self.caps = set(c.upper() for c in self.M.capabilities)
        self.selected = None

    def ok(self, typ, data, what):
        if typ != 'OK':
            raise MailError('%s: %s' % (what, b' '.join(d for d in data if isinstance(d, bytes)).decode('utf-8',
                                                                                                          'replace')))
        return data

    def alive(self):
        try:
            return self.M.noop()[0] == 'OK'
        except Exception:
            return False

    def close(self):
        try:
            self.M.logout()
        except Exception:
            pass

    def list_folders(self):
        return parse_list(self.ok(*self.M.list(), what='Folders'))

    def status(self, path):
        typ, data = self.M.status(quote_mailbox(path), '(MESSAGES UNSEEN)')
        if typ != 'OK' or not data or not isinstance(data[0], bytes):
            return None
        line = data[0].decode('utf-8', 'replace')
        m1, m2 = re.search(r'MESSAGES (\d+)', line), re.search(r'UNSEEN (\d+)', line)
        return {'total': int(m1.group(1)) if m1 else 0, 'unread': int(m2.group(1)) if m2 else 0}

    def select(self, path):
        typ, data = self.M.select(quote_mailbox(path))
        self.ok(typ, data, 'Opening %s' % path)
        self.selected = path
        exists = int(data[0]) if data and data[0] and data[0].isdigit() else 0
        v = self.M.response('UIDVALIDITY')[1]
        uidvalidity = int(v[0]) if v and v[0] else 0
        return exists, uidvalidity

    def search_since(self, since):
        if since:
            typ, data = self.M.uid('SEARCH', 'SINCE', imap_date(since))
        else:
            typ, data = self.M.uid('SEARCH', 'ALL')
        self.ok(typ, data, 'Search')
        return [int(x) for x in b' '.join(d for d in data if d).split()]

    def search_text(self, text):
        typ, data = self.M.uid('SEARCH', 'CHARSET', 'UTF-8', 'TEXT', '"%s"' % text.replace('"', ''))
        if typ != 'OK':
            return []
        return [int(x) for x in b' '.join(d for d in data if d).split()]

    def fetch_flags(self, uids):
        out = {}
        for part in chunks(sorted(uids), 400):
            typ, data = self.M.uid('FETCH', uid_set(part), '(UID FLAGS)')
            self.ok(typ, data, 'Flags')
            for m in parse_fetch(data):
                out[m['uid']] = m['flags']
        return out

    def fetch_messages(self, uids, max_full=MAX_FULL):
        if not uids:
            return []
        info = {}
        for part in chunks(sorted(uids), 200):
            typ, data = self.M.uid('FETCH', uid_set(part), '(UID FLAGS INTERNALDATE RFC822.SIZE)')
            self.ok(typ, data, 'Messages')
            for m in parse_fetch(data):
                info[m['uid']] = m
        small = [u for u, m in info.items() if m['size'] <= max_full]
        big = [u for u, m in info.items() if m['size'] > max_full]
        for part in chunks(sorted(small), 20):
            typ, data = self.M.uid('FETCH', uid_set(part), '(UID BODY.PEEK[])')
            self.ok(typ, data, 'Messages')
            for m in parse_fetch(data):
                if m['uid'] in info:
                    info[m['uid']]['body'] = m['body']
        for part in chunks(sorted(big), 50):
            typ, data = self.M.uid('FETCH', uid_set(part), '(UID BODY.PEEK[HEADER])')
            self.ok(typ, data, 'Messages')
            for m in parse_fetch(data):
                if m['uid'] in info:
                    info[m['uid']]['header'] = m['header']
        return [info[u] for u in sorted(info)]

    def fetch_full(self, path, uid):
        if self.selected != path:
            self.select(path)
        typ, data = self.M.uid('FETCH', str(uid), '(UID BODY.PEEK[])')
        self.ok(typ, data, 'Message')
        got = parse_fetch(data)
        if not got or not got[0]['body']:
            raise MailError('This message isn\'t on the server any more.')
        return got[0]['body']

    def store(self, path, uids, flag, on):
        if self.selected != path:
            self.select(path)
        typ, data = self.M.uid('STORE', uid_set(uids), '+FLAGS.SILENT' if on else '-FLAGS.SILENT', '(%s)' % flag)
        self.ok(typ, data, 'Changing flags')

    def expunge(self, uids):
        if 'UIDPLUS' in self.caps:
            self.ok(*self.M.uid('EXPUNGE', uid_set(uids)), what='Removing')
        else:
            self.ok(*self.M.expunge(), what='Removing')

    def move(self, path, uids, dest):
        if self.selected != path:
            self.select(path)
        if 'MOVE' in self.caps:
            self.ok(*self.M.uid('MOVE', uid_set(uids), quote_mailbox(dest)), what='Moving')
            return
        self.ok(*self.M.uid('COPY', uid_set(uids), quote_mailbox(dest)), what='Moving')
        self.store(path, uids, '\\Deleted', True)
        self.expunge(uids)

    def delete_forever(self, path, uids):
        self.store(path, uids, '\\Deleted', True)
        self.expunge(uids)

    def append(self, path, raw, flags='(\\Seen)'):
        self.ok(*self.M.append(quote_mailbox(path), flags, imaplib.Time2Internaldate(time.time()), raw),
                what='Saving to %s' % path)


def send_smtp(acct, password, msg, timeout=60):
    host, port = acct['smtp_host'], int(acct.get('smtp_port') or 587)
    try:
        ctx = ssl.create_default_context()
        if acct.get('smtp_ssl', 'starttls') == 'ssl':
            s = smtplib.SMTP_SSL(host, port, context=ctx, timeout=timeout)
        else:
            s = smtplib.SMTP(host, port, timeout=timeout)
            if acct.get('smtp_ssl') == 'starttls':
                s.starttls(context=ctx)
        try:
            if acct.get('smtp_auth', True):
                s.login(acct.get('smtp_user') or acct.get('user') or acct['address'], password or '')
            refused = s.send_message(msg)
        finally:
            try:
                s.quit()
            except Exception:
                pass
    except Exception as e:
        raise MailError(friendly(e, host))
    if refused:
        raise MailError('These addresses were refused: ' + ', '.join(refused))


def smtp_check(acct, password, timeout=40):
    """Sign in to the outgoing server and leave (Add an account checks both servers)."""
    host, port = acct['smtp_host'], int(acct.get('smtp_port') or 587)
    try:
        ctx = ssl.create_default_context()
        if acct.get('smtp_ssl', 'starttls') == 'ssl':
            s = smtplib.SMTP_SSL(host, port, context=ctx, timeout=timeout)
        else:
            s = smtplib.SMTP(host, port, timeout=timeout)
            if acct.get('smtp_ssl') == 'starttls':
                s.starttls(context=ctx)
        try:
            if acct.get('smtp_auth', True):
                s.login(acct.get('smtp_user') or acct.get('user') or acct['address'], password or '')
        finally:
            try:
                s.quit()
            except Exception:
                pass
    except Exception as e:
        raise MailError(friendly(e, host))


class FakeImap:
    """An IMAP server in memory with Imap's methods (test runs and self-tests). BOXES: {path: [(raw, flags,
    when)]}."""

    def __init__(self, boxes, delim='/', fail=None):
        self.delim = delim
        self.fail = fail
        self.boxes = {}
        self.next_uid = {}
        self.caps = {'MOVE', 'UIDPLUS'}
        self.selected = None
        for path, msgs in boxes.items():
            self.boxes[path] = []
            self.next_uid[path] = 1
            for raw, flags, when in msgs:
                self._add(path, raw, flags, when)

    def _add(self, path, raw, flags, when=None):
        uid = self.next_uid[path]
        self.next_uid[path] += 1
        self.boxes[path].append({'uid': uid, 'raw': raw, 'flags': list(flags), 'when': when or time.time()})
        return uid

    def alive(self):
        return True

    def close(self):
        pass

    def list_folders(self):
        out = []
        for p in self.boxes:
            flags = []
            low = p.lower()
            for key, flag in (('sent', '\\sent'), ('drafts', '\\drafts'), ('trash', '\\trash'), ('junk', '\\junk'),
                              ('archive', '\\archive')):
                if low == key:
                    flags.append(flag)
            out.append({'path': p, 'delim': self.delim, 'flags': flags})
        return out

    def status(self, path):
        box = self.boxes.get(path, [])
        return {'total': len(box), 'unread': sum(1 for m in box if '\\Seen' not in m['flags'])}

    def select(self, path):
        if path not in self.boxes:
            raise MailError('Opening %s: no such folder' % path)
        self.selected = path
        return len(self.boxes[path]), 1

    def search_since(self, since):
        return [m['uid'] for m in self.boxes[self.selected] if not since or m['when'] >= since - 86400]

    def search_text(self, text):
        t = text.lower().encode()
        return [m['uid'] for m in self.boxes[self.selected] if t in m['raw'].lower()]

    def fetch_flags(self, uids):
        return {m['uid']: list(m['flags']) for m in self.boxes[self.selected] if m['uid'] in set(uids)}

    def fetch_messages(self, uids, max_full=MAX_FULL):
        out = []
        for m in self.boxes[self.selected]:
            if m['uid'] in set(uids):
                full = len(m['raw']) <= max_full
                head = m['raw'].split(b'\r\n\r\n', 1)[0] + b'\r\n\r\n'
                out.append({'uid': m['uid'], 'flags': list(m['flags']), 'size': len(m['raw']),
                            'internaldate': m['when'], 'body': m['raw'] if full else None,
                            'header': None if full else head})
        return out

    def fetch_full(self, path, uid):
        for m in self.boxes.get(path, []):
            if m['uid'] == uid:
                return m['raw']
        raise MailError('This message isn\'t on the server any more.')

    def store(self, path, uids, flag, on):
        for m in self.boxes[path]:
            if m['uid'] in set(uids):
                if on and flag not in m['flags']:
                    m['flags'].append(flag)
                if not on and flag in m['flags']:
                    m['flags'].remove(flag)

    def move(self, path, uids, dest):
        if dest not in self.boxes:
            raise MailError('Moving: no folder %s' % dest)
        keep = []
        for m in self.boxes[path]:
            if m['uid'] in set(uids):
                self._add(dest, m['raw'], m['flags'], m['when'])
            else:
                keep.append(m)
        self.boxes[path] = keep

    def delete_forever(self, path, uids):
        self.boxes[path] = [m for m in self.boxes[path] if m['uid'] not in set(uids)]

    def append(self, path, raw, flags='(\\Seen)'):
        if path not in self.boxes:
            raise MailError('Saving to %s: no such folder' % path)
        self._add(path, raw, flags.strip('()').split())


class FakeSmtp:
    def __init__(self):
        self.sent = []

    def __call__(self, acct, password, msg):
        self.sent.append(msg)


# ---------------------------------------------------------------- reading messages

def _hdr(msg, name):
    """A header as text, decoded; '' when missing or broken."""
    try:
        v = msg.get(name)
    except Exception:
        v = None
    if v is None:
        return ''
    try:
        return str(v)
    except Exception:
        try:
            return str(make_header(decode_header(msg.get_all(name)[0])))
        except Exception:
            return ''


def addresses(text):
    """'Ann <a@x>, b@y' -> [(name, address)]."""
    try:
        return [(n.strip(), a.strip()) for n, a in email.utils.getaddresses([text or '']) if a.strip() or n.strip()]
    except Exception:
        return []


def show_addr(name, addr):
    return name or addr


def strip_html(s):
    s = re.sub(r'(?is)<(script|style|head|title)\b.*?</\1\s*>', ' ', s or '')
    s = re.sub(r'(?i)<br\s*/?>|</p\s*>|</div\s*>|</tr\s*>|</h\d\s*>|</li\s*>', '\n', s)
    s = re.sub(r'(?s)<[^>]*>', '', s)
    s = html.unescape(s)
    s = re.sub(r'[ \t\r\f\v\u00a0]+', ' ', s)
    s = re.sub(r' *\n[ \n]*', '\n', s)
    return s.strip()


def preview_of(text, n=200):
    t = re.sub(r'\s+', ' ', text or '').strip()
    return t[:n]


def _content(part):
    try:
        c = part.get_content()
        if isinstance(c, str):
            return c
    except Exception:
        pass
    raw = part.get_payload(decode=True) or b''
    cs = part.get_content_charset() or 'utf-8'
    try:
        return raw.decode(cs, 'replace')
    except LookupError:
        return raw.decode('utf-8', 'replace')


def parse(raw):
    return email.message_from_bytes(raw, policy=email.policy.default)


def parse_body(raw):
    """{'text', 'html', 'attachments': [{'index', 'name', 'type', 'size', 'cid', 'inline'}], 'inline': {cid: (type,
    bytes)}} of a whole message."""
    msg = parse(raw)
    text = html_text = None
    chosen = set()
    try:
        b = msg.get_body(preferencelist=('html',))
        if b is not None:
            html_text = _content(b)
            chosen.add(id(b))
        b = msg.get_body(preferencelist=('plain',))
        if b is not None:
            text = _content(b)
            chosen.add(id(b))
    except Exception:
        pass
    atts, inline = [], {}
    for i, part in enumerate(msg.walk()):
        if part.is_multipart() or id(part) in chosen:
            continue
        ctype = part.get_content_type()
        try:
            disp = (part.get_content_disposition() or '').lower()
        except Exception:
            disp = ''
        try:
            name = part.get_filename() or ''
        except Exception:
            name = ''
        cid = (_hdr(part, 'Content-ID') or '').strip().strip('<>')
        if ctype in ('text/plain', 'text/html') and not name and disp != 'attachment':
            if text is None and ctype == 'text/plain':
                text = _content(part)
            continue
        data = part.get_payload(decode=True) or b''
        if cid and ctype.startswith('image/') and disp != 'attachment':
            inline[cid] = (ctype, data)
            if html_text and ('cid:' + cid) in html_text:
                continue
        if ctype == 'message/rfc822' and not name:
            name = 'Attached message.eml'
        atts.append({'index': i, 'name': name or 'Attachment %d' % (len(atts) + 1), 'type': ctype,
                     'size': len(data), 'cid': cid})
    if text is None and html_text is not None:
        text = strip_html(html_text)
    return {'text': text or '', 'html': html_text, 'attachments': atts, 'inline': inline}


def attachment_data(raw, index):
    msg = parse(raw)
    for i, part in enumerate(msg.walk()):
        if i == index:
            if part.get_content_type() == 'message/rfc822':
                p = part.get_payload()
                if isinstance(p, list) and p:
                    return p[0].as_bytes()
            return part.get_payload(decode=True) or b''
    return None


def summarize(fetched):
    """A fetched message ({'uid', 'flags', 'size', 'internaldate', 'body' or 'header'}) -> a row for Store."""
    raw = fetched.get('body') or fetched.get('header') or b''
    full = bool(fetched.get('body'))
    msg = parse(raw)
    frm = addresses(_hdr(msg, 'From'))
    name, addr = frm[0] if frm else ('', '')
    when = None
    d = _hdr(msg, 'Date')
    if d:
        try:
            dt = email.utils.parsedate_to_datetime(d)
            when = dt.timestamp()
        except (TypeError, ValueError, IndexError, OverflowError):
            when = None
    when = fetched.get('internaldate') or when or time.time()
    has_att = False
    preview = ''
    if full:
        try:
            body = parse_body(raw)
            preview = preview_of(body['text'])
            has_att = bool(body['attachments'])
        except Exception:
            preview = ''
    else:
        has_att = msg.get_content_type() == 'multipart/mixed'
    flags = [f.lower() for f in fetched.get('flags') or []]
    return {'uid': fetched['uid'], 'msgid': _hdr(msg, 'Message-ID').strip(), 'subject': _hdr(msg, 'Subject').strip(),
            'sender': name, 'sender_addr': addr, 'to': _hdr(msg, 'To'), 'cc': _hdr(msg, 'Cc'), 'date': when,
            'preview': preview, 'unread': '\\seen' not in flags, 'flagged': '\\flagged' in flags,
            'answered': '\\answered' in flags, 'draft': '\\draft' in flags, 'has_att': has_att,
            'size': fetched.get('size') or len(raw), 'full': full, 'raw': raw if full else None}


REMOTE_RE = re.compile(r'''(?i)(?:\b(?:src|background|poster)\s*=\s*["']?\s*https?:|url\(\s*["']?\s*https?:|
                           <link\b[^>]*\bhref\s*=\s*["']?\s*https?:)''', re.X)


def has_remote(html_text):
    return bool(REMOTE_RE.search(html_text or ''))


def view_html(html_text, inline=None, remote=False):
    """The message's HTML made safe to show: a content security policy (no scripts, no frames, nothing from the
    internet unless REMOTE), cid: pictures as data: URLs, and a fit for a phone's width."""
    s = re.sub(r'(?is)<script\b.*?</script\s*>', '', html_text or '')
    s = re.sub(r'(?is)<meta[^>]+http-equiv\s*=\s*["\']?refresh[^>]*>', '', s)
    for cid, (ctype, data) in (inline or {}).items():
        url = 'data:%s;base64,%s' % (ctype, base64.b64encode(data).decode())
        s = s.replace('cid:' + cid, url)
    net = ' http: https:' if remote else ''
    csp = ("default-src 'none'; img-src data:%s; style-src 'unsafe-inline'%s; font-src data:%s; "
           "media-src data:%s; form-action 'none'" % (net, net, net, net))
    head = ('<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="%s">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<style>html{background:#ffffff}body{margin:12px 16px;font-family:"Noto Sans",sans-serif;'
            'font-size:15px;color:#000;overflow-wrap:break-word;word-wrap:break-word}'
            'img{max-width:100%%!important;height:auto}table{max-width:100%%}pre{white-space:pre-wrap}</style>'
            % csp)
    return head + s


def text_html(text):
    """Plain text -> Qt's StyledText with links: escaped, line breaks kept, web and mail addresses linked."""
    out = []
    for piece in re.split(r'((?:https?://|www\.)[^\s<>"]+|[\w.+-]+@[\w-]+(?:\.[\w-]+)+)', text or ''):
        if not piece:
            continue
        if re.match(r'(?:https?://|www\.)', piece):
            trail = re.search(r'[.,;:!?)\]]+$', piece)
            tail = trail.group(0) if trail else ''
            url = piece[:len(piece) - len(tail)]
            href = url if url.startswith('http') else 'http://' + url
            out.append('<a href="%s">%s</a>%s' % (html.escape(href), html.escape(url), html.escape(tail)))
        elif '@' in piece and re.match(r'^[\w.+-]+@[\w-]+(?:\.[\w-]+)+$', piece):
            out.append('<a href="mailto:%s">%s</a>' % (html.escape(piece), html.escape(piece)))
        else:
            out.append(html.escape(piece))
    s = ''.join(out).replace('\r\n', '\n').replace('\n', '<br>')
    return re.sub(r'  ', ' &nbsp;', s)


# ---------------------------------------------------------------- writing messages

def split_addresses(text):
    """What was typed in To/Cc/Bcc -> (['Name <a@x>' or 'a@x'], [bad parts])."""
    good, bad = [], []
    for part in re.split(r'[;,]\s*(?=(?:[^"]*"[^"]*")*[^"]*$)', text or ''):
        part = part.strip()
        if not part:
            continue
        got = addresses(part)
        if len(got) == 1 and re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', got[0][1]):
            n, a = got[0]
            good.append(email.utils.formataddr((n, a)) if n else a)
        else:
            bad.append(part)
    return good, bad


def build_message(acct, to, cc, bcc, subject, body, attachments=(), in_reply_to='', references='', now=None):
    """An EmailMessage from the compose page. ATTACHMENTS: [(name, mime type, bytes)]."""
    m = EmailMessage()
    m['From'] = email.utils.formataddr((acct.get('display') or '', acct['address']))
    if to:
        m['To'] = ', '.join(to)
    if cc:
        m['Cc'] = ', '.join(cc)
    if bcc:
        m['Bcc'] = ', '.join(bcc)
    m['Subject'] = subject or ''
    m['Date'] = email.utils.formatdate(now, localtime=True)
    m['Message-ID'] = email.utils.make_msgid(domain=domain_of(acct['address']) or None)
    if in_reply_to:
        m['In-Reply-To'] = in_reply_to
    if references:
        m['References'] = references
    m['X-Mailer'] = 'lumia-mail'
    m.set_content(body or '')
    for name, ctype, data in attachments:
        main, _, sub = (ctype or 'application/octet-stream').partition('/')
        m.add_attachment(data, maintype=main, subtype=sub or 'octet-stream', filename=name)
    return m


def _prefixed(subject, prefix):
    s = (subject or '').strip()
    if re.match(r'(?i)^(re|fw|fwd|aw|wg|sv|vs)\s*:', s) and prefix == 'RE: ' and re.match(r'(?i)^re\s*:', s):
        return s
    if prefix == 'FW: ' and re.match(r'(?i)^(fw|fwd)\s*:', s):
        return s
    return prefix + s


def reply_fields(row, raw, mode, me, now=None):
    """Compose fields for MODE 'reply', 'replyall' or 'forward' of a message (ROW from Store, RAW its bytes)."""
    msg = parse(raw) if raw else None
    to_list = addresses(row.get('to', ''))
    cc_list = addresses(row.get('cc', ''))
    sender = (row.get('sender', ''), row.get('sender_addr', ''))
    reply_to = addresses(_hdr(msg, 'Reply-To')) if msg is not None else []
    me = (me or '').lower()

    def fmt(pairs):
        seen, out = set(), []
        for n, a in pairs:
            if not a or a.lower() == me or a.lower() in seen:
                continue
            seen.add(a.lower())
            out.append(email.utils.formataddr((n, a)) if n else a)
        return ', '.join(out)
    to = cc = ''
    if mode == 'reply':
        to = fmt(reply_to or [sender])
    elif mode == 'replyall':
        to = fmt((reply_to or [sender]) + to_list)
        cc = fmt(cc_list)
        if not to:
            to = fmt(reply_to or [sender]) or sender[1]
    body_text = ''
    if raw:
        try:
            body_text = parse_body(raw)['text']
        except Exception:
            body_text = row.get('preview', '')
    head = ['', '', '_' * 32,
            'From: ' + (email.utils.formataddr(sender) if sender[0] else sender[1]),
            'Sent: ' + long_time(row.get('date') or time.time()),
            'To: ' + (row.get('to') or '')]
    if row.get('cc'):
        head.append('Cc: ' + row['cc'])
    head.append('Subject: ' + (row.get('subject') or ''))
    head.append('')
    refs = ''
    if msg is not None:
        refs = (_hdr(msg, 'References') + ' ' + (row.get('msgid') or '')).strip()
    return {'to': to, 'cc': cc, 'subject': _prefixed(row.get('subject', ''), 'FW: ' if mode == 'forward' else 'RE: '),
            'quote': '\n'.join(head) + '\n' + body_text.rstrip() + '\n',
            'inReplyTo': '' if mode == 'forward' else (row.get('msgid') or ''),
            'references': '' if mode == 'forward' else refs}


# ---------------------------------------------------------------- times

WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']


def _clock(lt):
    return '%d:%02d %s' % (lt.tm_hour % 12 or 12, lt.tm_min, 'AM' if lt.tm_hour < 12 else 'PM')


def _day_start(t):
    lt = time.localtime(t)
    return time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))


def days_ago(t, now):
    return int(round((_day_start(now) - _day_start(t)) / 86400.0))


def list_time(t, now=None):
    """The list's time: 3:42 PM today, Mon within a week, 12/20 this year, 12/20/2025 before."""
    now = now or time.time()
    lt, ln = time.localtime(t), time.localtime(now)
    d = days_ago(t, now)
    if d <= 0:
        return _clock(lt)
    if d < 7:
        return WEEKDAYS[lt.tm_wday][:3]
    if lt.tm_year == ln.tm_year:
        return '%d/%d' % (lt.tm_mon, lt.tm_mday)
    return '%d/%d/%d' % (lt.tm_mon, lt.tm_mday, lt.tm_year)


def group_name(t, now=None):
    """The list's group headers: Today, Yesterday, the weekday, Last week, Two/Three weeks ago, Last month, Older."""
    now = now or time.time()
    d = days_ago(t, now)
    if d <= 0:
        return 'Today'
    if d == 1:
        return 'Yesterday'
    if d < 7:
        return WEEKDAYS[time.localtime(t).tm_wday]
    if d < 14:
        return 'Last week'
    if d < 21:
        return 'Two weeks ago'
    if d < 28:
        return 'Three weeks ago'
    if d < 60:
        return 'Last month'
    return 'Older'


def full_time(t):
    """The reading pane's time: Mon 12/28/2026 3:42 PM."""
    lt = time.localtime(t)
    return '%s %d/%d/%d %s' % (WEEKDAYS[lt.tm_wday][:3], lt.tm_mon, lt.tm_mday, lt.tm_year, _clock(lt))


def long_time(t):
    """In a reply's header: Monday, December 28, 2026 3:42 PM."""
    lt = time.localtime(t)
    return '%s, %s %d, %d %s' % (WEEKDAYS[lt.tm_wday], calendar.month_name[lt.tm_mon], lt.tm_mday, lt.tm_year,
                                 _clock(lt))


def size_text(n):
    if n < 1024:
        return '%d bytes' % n
    if n < 1024 * 1024:
        return '%d KB' % max(1, round(n / 1024.0))
    return '%.1f MB' % (n / 1048576.0)


# ---------------------------------------------------------------- the local copy

SCHEMA = '''
CREATE TABLE IF NOT EXISTS folders (account TEXT, path TEXT, name TEXT, role TEXT, depth INTEGER,
    selectable INTEGER, delim TEXT, uidvalidity INTEGER DEFAULT 0, unread INTEGER DEFAULT 0, total INTEGER DEFAULT 0,
    synced REAL DEFAULT 0, pos INTEGER DEFAULT 0, PRIMARY KEY (account, path));
CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, account TEXT, folder TEXT, uid INTEGER, msgid TEXT,
    subject TEXT, sender TEXT, sender_addr TEXT, to_addrs TEXT, cc_addrs TEXT, date REAL, preview TEXT,
    unread INTEGER, flagged INTEGER, answered INTEGER, draft INTEGER, has_att INTEGER, size INTEGER,
    full INTEGER DEFAULT 0, UNIQUE (account, folder, uid));
CREATE TABLE IF NOT EXISTS bodies (id INTEGER PRIMARY KEY, raw BLOB);
CREATE INDEX IF NOT EXISTS messages_by_folder ON messages (account, folder, date);
'''


class Store:
    """Folders and messages of every account, as last synced (one SQLite file; ':memory:' in test runs)."""

    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        if path != ':memory:':
            try:
                self.db.execute('PRAGMA journal_mode=WAL')
            except sqlite3.Error:
                pass
        self.db.executescript(SCHEMA)

    def set_folders(self, account, rows, counts=None):
        old = {r['path']: r for r in self.db.execute('SELECT * FROM folders WHERE account = ?', (account,))}
        paths = set()
        for pos, r in enumerate(rows):
            paths.add(r['path'])
            c = (counts or {}).get(r['path'])
            o = old.get(r['path'])
            unread = c['unread'] if c else (o['unread'] if o else 0)
            total = c['total'] if c else (o['total'] if o else 0)
            self.db.execute('INSERT OR REPLACE INTO folders (account, path, name, role, depth, selectable, delim, '
                            'uidvalidity, unread, total, synced, pos) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                            (account, r['path'], r['name'], r['role'], r['depth'], int(r['selectable']), r['delim'],
                             o['uidvalidity'] if o else 0, unread, total, o['synced'] if o else 0, pos))
        for p in set(old) - paths:
            self.drop_folder(account, p)
        self.db.commit()

    def drop_folder(self, account, path):
        ids = [r[0] for r in self.db.execute('SELECT id FROM messages WHERE account = ? AND folder = ?',
                                             (account, path))]
        self.remove(ids)
        self.db.execute('DELETE FROM folders WHERE account = ? AND path = ?', (account, path))

    def drop_account(self, account):
        for (p,) in self.db.execute('SELECT path FROM folders WHERE account = ?', (account,)).fetchall():
            self.drop_folder(account, p)
        ids = [r[0] for r in self.db.execute('SELECT id FROM messages WHERE account = ?', (account,))]
        self.remove(ids)
        self.db.commit()

    def folders(self, account):
        return [dict(r) for r in self.db.execute('SELECT * FROM folders WHERE account = ? ORDER BY pos', (account,))]

    def folder(self, account, path):
        r = self.db.execute('SELECT * FROM folders WHERE account = ? AND path = ?', (account, path)).fetchone()
        return dict(r) if r else None

    def role_path(self, account, role):
        r = self.db.execute('SELECT path FROM folders WHERE account = ? AND role = ? ORDER BY pos', (account, role))
        r = r.fetchone()
        return r[0] if r else ''

    def state(self, account, path):
        f = self.folder(account, path)
        uids = [r[0] for r in self.db.execute('SELECT uid FROM messages WHERE account = ? AND folder = ?',
                                              (account, path))]
        return {'uidvalidity': f['uidvalidity'] if f else 0, 'uids': uids, 'synced': f['synced'] if f else 0}

    def apply_sync(self, account, res, now=None):
        """Merge sync_folder()'s result; returns the ids of new unread messages."""
        path = res['path']
        if res.get('reset'):
            ids = [r[0] for r in self.db.execute('SELECT id FROM messages WHERE account = ? AND folder = ?',
                                                 (account, path))]
            self.remove(ids)
        for uid, flags in res.get('flags', {}).items():
            fl = [f.lower() for f in flags]
            self.db.execute('UPDATE messages SET unread = ?, flagged = ?, answered = ?, draft = ? WHERE account = ? '
                            'AND folder = ? AND uid = ?', ('\\seen' not in fl, '\\flagged' in fl, '\\answered' in fl,
                                                          '\\draft' in fl, account, path, uid))
        if res.get('gone'):
            ids = [r[0] for r in self.db.execute(
                'SELECT id FROM messages WHERE account = ? AND folder = ? AND uid IN (%s)'
                % ','.join('?' * len(res['gone'])), [account, path] + list(res['gone']))]
            self.remove(ids)
        fresh = []
        for m in res.get('new', []):
            cur = self.db.execute(
                'INSERT OR REPLACE INTO messages (account, folder, uid, msgid, subject, sender, sender_addr, to_addrs, '
                'cc_addrs, date, preview, unread, flagged, answered, draft, has_att, size, full) VALUES '
                '(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (account, path, m['uid'], m['msgid'], m['subject'], m['sender'], m['sender_addr'], m['to'], m['cc'],
                 m['date'], m['preview'], m['unread'], m['flagged'], m['answered'], m['draft'], m['has_att'],
                 m['size'], m['full']))
            if m.get('raw'):
                self.db.execute('INSERT OR REPLACE INTO bodies (id, raw) VALUES (?, ?)', (cur.lastrowid, m['raw']))
            if m['unread']:
                fresh.append(cur.lastrowid)
        f = self.folder(account, path)
        if f is not None:
            self.db.execute('UPDATE folders SET uidvalidity = ?, synced = ? WHERE account = ? AND path = ?',
                            (res.get('uidvalidity', 0), now or time.time(), account, path))
            if res.get('counts'):
                self.db.execute('UPDATE folders SET unread = ?, total = ? WHERE account = ? AND path = ?',
                                (res['counts']['unread'], res['counts']['total'], account, path))
        self.db.commit()
        return fresh

    def remove(self, ids):
        for part in chunks(ids, 500):
            q = ','.join('?' * len(part))
            self.db.execute('DELETE FROM messages WHERE id IN (%s)' % q, part)
            self.db.execute('DELETE FROM bodies WHERE id IN (%s)' % q, part)
        self.db.commit()

    def messages(self, account, path, filt='all', limit=1000):
        where = ''
        if filt == 'unread':
            where = ' AND unread'
        elif filt == 'flagged':
            where = ' AND flagged'
        return [dict(r) for r in self.db.execute(
            'SELECT * FROM messages WHERE account = ? AND folder = ?%s ORDER BY date DESC LIMIT ?' % where,
            (account, path, limit))]

    def search(self, account, path, text, limit=300):
        like = '%' + text.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        q = ('SELECT * FROM messages WHERE account = ?%s AND (subject LIKE ? ESCAPE \'\\\' OR sender LIKE ? '
             'ESCAPE \'\\\' OR sender_addr LIKE ? ESCAPE \'\\\' OR preview LIKE ? ESCAPE \'\\\' OR to_addrs LIKE ? '
             'ESCAPE \'\\\') ORDER BY date DESC LIMIT ?' % (' AND folder = ?' if path else ''))
        args = [account] + ([path] if path else []) + [like] * 5 + [limit]
        return [dict(r) for r in self.db.execute(q, args)]

    def get(self, mid):
        r = self.db.execute('SELECT * FROM messages WHERE id = ?', (mid,)).fetchone()
        return dict(r) if r else None

    def body(self, mid):
        r = self.db.execute('SELECT raw FROM bodies WHERE id = ?', (mid,)).fetchone()
        return bytes(r[0]) if r and r[0] is not None else None

    def set_body(self, mid, raw):
        self.db.execute('INSERT OR REPLACE INTO bodies (id, raw) VALUES (?, ?)', (mid, raw))
        try:
            b = parse_body(raw)
            self.db.execute('UPDATE messages SET full = 1, preview = ?, has_att = ? WHERE id = ?',
                            (preview_of(b['text']), bool(b['attachments']), mid))
        except Exception:
            self.db.execute('UPDATE messages SET full = 1 WHERE id = ?', (mid,))
        self.db.commit()

    def set_flags(self, ids, unread=None, flagged=None):
        """Change the local copy at once (the server follows); folder unread counts move with it."""
        for mid in ids:
            r = self.get(mid)
            if not r:
                continue
            if unread is not None and bool(r['unread']) != bool(unread):
                self.db.execute('UPDATE messages SET unread = ? WHERE id = ?', (int(bool(unread)), mid))
                self.db.execute('UPDATE folders SET unread = MAX(0, unread + ?) WHERE account = ? AND path = ?',
                                (1 if unread else -1, r['account'], r['folder']))
            if flagged is not None:
                self.db.execute('UPDATE messages SET flagged = ? WHERE id = ?', (int(bool(flagged)), mid))
        self.db.commit()

    def take_out(self, ids):
        """Messages leave their folder (moved or deleted): gone from the copy, counts follow."""
        for mid in ids:
            r = self.get(mid)
            if r:
                self.db.execute('UPDATE folders SET total = MAX(0, total - 1), unread = MAX(0, unread - ?) WHERE '
                                'account = ? AND path = ?', (int(bool(r['unread'])), r['account'], r['folder']))
        self.remove(ids)

    def inbox_unread(self, account=None):
        q = 'SELECT COALESCE(SUM(unread), 0) FROM folders WHERE role = \'inbox\''
        args = []
        if account:
            q += ' AND account = ?'
            args.append(account)
        return self.db.execute(q, args).fetchone()[0]

    def newest_unread(self):
        r = self.db.execute('SELECT m.* FROM messages m JOIN folders f ON f.account = m.account AND f.path = m.folder '
                            'WHERE f.role = \'inbox\' AND m.unread ORDER BY m.date DESC LIMIT 1').fetchone()
        return dict(r) if r else None


def sync_folder(imap, path, known, days=30, limit=FIRST_SYNC_LIMIT, max_full=MAX_FULL, now=None):
    """What changed in PATH since KNOWN ({'uidvalidity', 'uids'}): {'path', 'uidvalidity', 'reset', 'flags':
    {uid: flags} of the messages we have, 'gone': [uid], 'new': [summarize() rows], 'counts'}."""
    exists, uidvalidity = imap.select(path)
    reset = bool(known.get('uidvalidity')) and known['uidvalidity'] != uidvalidity
    have = set() if reset else set(known.get('uids') or ())
    since = ((now or time.time()) - days * 86400) if days else None
    wanted = sorted(imap.search_since(since)) if exists else []
    wanted = wanted[-limit:]
    flags = imap.fetch_flags(sorted(have)) if have and exists else {}
    gone = sorted(u for u in have if u not in flags)
    new = [u for u in wanted if u not in have]
    rows = []
    for f in imap.fetch_messages(new, max_full):
        try:
            rows.append(summarize(f))
        except Exception:
            continue
    counts = imap.status(path) if hasattr(imap, 'status') else None
    return {'path': path, 'uidvalidity': uidvalidity, 'reset': reset, 'flags': flags, 'gone': gone, 'new': rows,
            'counts': counts}


def write_unread(path, unread, account, newest, now=None):
    """Start's Mail tile reads this: {"unread", "account", "newest": {"from", "subject", "time"} or null,
    "updated"}; written whole (a temp file and a rename)."""
    data = {'unread': int(unread), 'account': account or '', 'newest': newest, 'updated': int(now or time.time())}
    tmp = path + '.new'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, path)
    return data


# ---------------------------------------------------------------- contacts' addresses

def vcard_emails(directory):
    """[(name, address)] from the vCards in DIRECTORY (the desktop's contacts)."""
    out = []
    try:
        names = sorted(os.listdir(directory))
    except OSError:
        return out
    for n in names:
        if not n.lower().endswith('.vcf'):
            continue
        try:
            with open(os.path.join(directory, n), encoding='utf-8', errors='replace') as f:
                text = re.sub(r'\r?\n[ \t]', '', f.read())
        except OSError:
            continue
        name, mails = '', []
        for line in text.splitlines():
            key, _, val = line.partition(':')
            k = key.split(';')[0].upper().split('.')[-1]
            if k == 'FN':
                name = val.strip().replace('\\,', ',')
            elif k == 'EMAIL' and '@' in val:
                mails.append(val.strip())
            elif k == 'END':
                out += [(name, m) for m in mails]
                name, mails = '', []
    return out


def suggest(contacts, text, limit=8):
    t = (text or '').strip().lower()
    if not t:
        return []
    out = [(n, a) for n, a in contacts if t in n.lower() or t in a.lower()]
    out.sort(key=lambda p: (not p[0].lower().startswith(t) and not p[1].lower().startswith(t), p[0].lower()))
    return out[:limit]


# ---------------------------------------------------------------- the test run's mailbox

def demo_message(frm, to, subject, text, when, html_text=None, attachment=None, cc='', msgid=''):
    m = EmailMessage()
    m['From'] = frm
    m['To'] = to
    if cc:
        m['Cc'] = cc
    m['Subject'] = subject
    m['Date'] = email.utils.formatdate(when, localtime=True)
    m['Message-ID'] = msgid or email.utils.make_msgid(domain='example.com')
    m.set_content(text)
    if html_text:
        m.add_alternative(html_text, subtype='html')
    if attachment:
        name, ctype, data = attachment
        main, _, sub = ctype.partition('/')
        m.add_attachment(data, maintype=main, subtype=sub, filename=name)
    return m.as_bytes(policy=email.policy.SMTP)


def demo_boxes(now=None):
    """The fake account's folders for test runs (example.com names, nothing real)."""
    now = now or time.time()
    me = 'Sam Rivera <sam@example.com>'
    h = 3600
    d = 86400
    inbox = [
        (demo_message('Ann Lee <ann@example.com>', me, 'Lunch on Friday?',
                      'Hi Sam,\n\nAre we still on for lunch on Friday? The new place on 5th opens at 11:30.\n\n'
                      'Menu: https://example.com/menu\n\nAnn', now - 0.5 * h), [], now - 0.5 * h),
        (demo_message('Contoso Travel <trips@example.com>', me, 'Your trip to Seattle',
                      'Your booking is confirmed.',
                      now - 3 * h, html_text='<html><body><h2 style="color:#0078d7">Your trip is confirmed</h2>'
                      '<p>Flight <b>EX 123</b>, Friday 8:05 AM.</p><img src="https://example.com/banner.png" '
                      'width="600"><p><a href="https://example.com/trip">Manage your trip</a></p></body></html>'),
         ['\\Seen', '\\Flagged'], now - 3 * h),
        (demo_message('Ben Ortiz <ben@example.com>', me, 'Photos from the weekend',
                      'Here are the photos I promised. More soon!\n\nBen', now - 26 * h,
                      attachment=('beach.txt', 'text/plain', b'(a picture would be here)\n')), [], now - 26 * h),
        (demo_message('Fabrikam Updates <news@example.com>', me, 'What\'s new this month',
                      'Our newsletter: three new features and a tip.', now - 3 * d), ['\\Seen'], now - 3 * d),
        (demo_message('Ann Lee <ann@example.com>', me, 'RE: Book club',
                      'Sounds good, see you at 7.', now - 9 * d, cc='Ben Ortiz <ben@example.com>'),
         ['\\Seen', '\\Answered'], now - 9 * d),
        (demo_message('Northwind Bank <alerts@example.com>', me, 'Your statement is ready',
                      'Your December statement is ready to view online.', now - 20 * d), ['\\Seen'], now - 20 * d),
    ]
    sent = [(demo_message(me, 'Ann Lee <ann@example.com>', 'Book club', 'Shall we meet at 7?', now - 10 * d),
             ['\\Seen'], now - 10 * d)]
    drafts = [(demo_message(me, 'Ben Ortiz <ben@example.com>', 'Weekend plans', 'Thinking of a hike on', now - 2 * d),
               ['\\Seen', '\\Draft'], now - 2 * d)]
    return {'INBOX': inbox, 'Drafts': drafts, 'Sent': sent, 'Archive': [], 'Junk': [], 'Trash': [],
            'Projects': [], 'Projects/2026': []}


def selftest(check):
    now = time.mktime((2026, 12, 28, 15, 0, 0, 0, 0, -1))      # a Monday
    check('utf7', utf7_decode('Entw&APw-rfe'), 'Entwürfe')
    check('utf7 &', utf7_decode('A&-B'), 'A&B')
    check('utf7 back', utf7_encode('Entwürfe & co'), 'Entw&APw-rfe &- co')
    check('utf7 round', utf7_decode(utf7_encode('日本語 / Ünï')), '日本語 / Ünï')
    check('uid set', uid_set([1, 2, 3, 7, 9, 10]), '1:3,7,9:10')
    check('imap date', imap_date(time.mktime((2026, 3, 5, 12, 0, 0, 0, 0, -1))), '05-Mar-2026')
    listed = parse_list([b'(\\HasNoChildren) "/" "INBOX"', b'(\\HasChildren \\Noselect) "/" "[Gmail]"',
                         b'(\\HasNoChildren \\Sent) "/" "[Gmail]/Sent Mail"', b'(\\HasNoChildren) "/" Work',
                         (b'(\\HasNoChildren \\Trash) "/" {10}', b'[Gmail]/Bin'),
                         b'(\\HasNoChildren) "." "Entw&APw-rfe"'])
    check('list', [(f['path'], f['delim']) for f in listed],
          [('INBOX', '/'), ('[Gmail]', '/'), ('[Gmail]/Sent Mail', '/'), ('Work', '/'), ('[Gmail]/Bin', '/'),
           ('Entwürfe', '.')])
    arr = arrange_folders(listed)
    check('arrange', [(f['name'], f['role'], f['depth'], f['selectable']) for f in arr],
          [('Inbox', 'inbox', 0, True), ('Sent Items', 'sent', 0, True), ('Deleted Items', 'trash', 0, True),
           ('[Gmail]', '', 0, False), ('Entwürfe', '', 0, True), ('Work', '', 0, True)])
    check('role guess', folder_role('INBOX.Junk E-mail', [], '.'), 'junk')
    a = new_account('sam@gmail.com', 'Sam')
    check('gmail', (a['imap_host'], a['smtp_port'], a['smtp_ssl'], a['name'], a['save_sent']),
          ('imap.gmail.com', 465, 'ssl', 'Gmail', False))
    b = new_account('sam@contoso.org', 'Sam', 'other')
    check('other', (b['imap_host'], b['smtp_host'], b['smtp_port'], b['name']),
          ('imap.contoso.org', 'smtp.contoso.org', 587, 'contoso.org'))
    check('check', check_account(new_account('nope', '')), 'Enter a valid email address.')
    fetched = parse_fetch([(b'1 (UID 5 FLAGS (\\Seen) RFC822.SIZE 20 BODY[] {5}', b'hello'), b')',
                           (b'2 (UID 6 RFC822.SIZE 3 BODY[] {3}', b'abc'), b' FLAGS (\\Flagged))',
                           b'3 (UID 7 FLAGS ())'])
    check('fetch', [(m['uid'], m['flags'], m['body']) for m in fetched],
          [(5, ['\\Seen'], b'hello'), (6, ['\\Flagged'], b'abc'), (7, [], None)])
    check('list time', list_time(now - 3600, now), '2:00 PM')
    check('list week', list_time(now - 2 * 86400, now), 'Sat')
    check('list year', list_time(now - 40 * 86400, now), '11/18')
    check('groups', [group_name(now - d * 86400, now) for d in (0, 1, 3, 8, 15, 22, 40, 90)],
          ['Today', 'Yesterday', 'Friday', 'Last week', 'Two weeks ago', 'Three weeks ago', 'Last month', 'Older'])
    check('full time', full_time(now), 'Mon 12/28/2026 3:00 PM')
    check('split', split_addresses('Ann Lee <ann@example.com>; ben@example.com, "Lee, Ann" <a@x.org>, bad'),
          (['Ann Lee <ann@example.com>', 'ben@example.com', '"Lee, Ann" <a@x.org>'], ['bad']))
    check('text html', text_html('see https://x.org/a.\nmail a@b.co'),
          'see <a href="https://x.org/a">https://x.org/a</a>.<br>mail <a href="mailto:a@b.co">a@b.co</a>')
    check('strip', strip_html('<style>p{}</style><p>Hi&nbsp;there</p><p>Bye</p>'), 'Hi there\nBye')
    check('remote', (has_remote('<img src="https://x/a.png">'), has_remote('<img src="cid:1">')), (True, False))
    v = view_html('<script>x()</script><img src="cid:p1">', {'p1': ('image/png', b'\x89PNG')})
    check('view', ('<script' in v, 'data:image/png;base64,iVBORw==' in v, "img-src data:;" in v), (False, True, True))
    check('view remote', "img-src data: http: https:;" in view_html('', remote=True), True)
    raw = demo_message('Ann Lee <ann@example.com>', 'Sam <sam@example.com>', 'Hi', 'Body text here', now,
                       html_text='<p>Body <b>html</b></p><img src="cid:pic">', attachment=('a.txt', 'text/plain',
                                                                                           b'data'))
    body = parse_body(raw)
    check('body', (body['text'].strip(), '<b>html</b>' in body['html'], [x['name'] for x in body['attachments']]),
          ('Body text here', True, ['a.txt']))
    check('att data', attachment_data(raw, body['attachments'][0]['index']), b'data')
    s = summarize({'uid': 3, 'flags': ['\\Flagged'], 'size': len(raw), 'internaldate': now, 'body': raw})
    check('summary', (s['sender'], s['sender_addr'], s['subject'], s['unread'], s['flagged'], s['has_att'],
                      s['preview']), ('Ann Lee', 'ann@example.com', 'Hi', True, True, True, 'Body text here'))
    row = dict(s, to=s['to'], cc='Ben <ben@example.com>, Sam <sam@example.com>')
    r = reply_fields(row, raw, 'replyall', 'sam@example.com', now)
    check('reply all', (r['to'], r['cc'], r['subject']), ('Ann Lee <ann@example.com>', 'Ben <ben@example.com>', 'RE: Hi'))
    check('reply quote', ('From: Ann Lee <ann@example.com>' in r['quote'], 'Body text here' in r['quote']),
          (True, True))
    check('forward', reply_fields(dict(row, subject='FW: x'), raw, 'forward', 'sam@example.com')['subject'], 'FW: x')
    check('re once', reply_fields(dict(row, subject='Re: x'), raw, 'reply', 'sam@example.com')['subject'], 'Re: x')
    acct = new_account('sam@example.com', 'Sam Rivera', 'other')
    m = build_message(acct, ['ann@example.com'], [], ['ben@example.com'], 'Test', 'Hello', [('n.txt', 'text/plain',
                                                                                                b'x')])
    check('build', (m['From'], m['Bcc'], m.get_content_type(), [p.get_filename() for p in m.iter_attachments()]),
          ('Sam Rivera <sam@example.com>', 'ben@example.com', 'multipart/mixed', ['n.txt']))
    # a sync against the fake server: first, then a flag change, a removal and a new message
    imap = FakeImap(demo_boxes(now))
    st = Store(':memory:')
    st.set_folders('a', arrange_folders(imap.list_folders()))
    check('fake folders', [f['name'] for f in st.folders('a')][:6],
          ['Inbox', 'Drafts', 'Sent Items', 'Archive', 'Junk Email', 'Deleted Items'])
    res = sync_folder(imap, 'INBOX', st.state('a', 'INBOX'), days=30, now=now)
    fresh = st.apply_sync('a', res, now)
    check('first sync', (len(res['new']), len(fresh), st.inbox_unread()), (6, 2, 2))
    imap.store('INBOX', [1], '\\Seen', True)
    imap.delete_forever('INBOX', [4])
    imap.append('INBOX', demo_message('Zed <z@example.com>', 'sam@example.com', 'New one', 'x', now), '()')
    res = sync_folder(imap, 'INBOX', st.state('a', 'INBOX'), days=30, now=now)
    st.apply_sync('a', res, now)
    rows = st.messages('a', 'INBOX')
    check('resync', (res['gone'], [m['subject'] for m in res['new']], len(rows), st.inbox_unread()),
          ([4], ['New one'], 6, 2))
    check('filter', [m['subject'] for m in st.messages('a', 'INBOX', 'flagged')], ['Your trip to Seattle'])
    check('search', [m['subject'] for m in st.search('a', 'INBOX', 'lunch')], ['Lunch on Friday?'])
    ann = [m for m in rows if m['subject'] == 'Lunch on Friday?'][0]
    st.set_flags([ann['id']], unread=True)
    check('local unread', st.inbox_unread(), 3)
    st.take_out([ann['id']])
    check('take out', (len(st.messages('a', 'INBOX')), st.inbox_unread()), (5, 2))
    check('newest', st.newest_unread()['subject'], 'New one')
    check('vcard', suggest([('Ann Lee', 'ann@example.com'), ('Ben', 'ben@x.org')], 'an'), [('Ann Lee',
                                                                                             'ann@example.com')])
    sec = Secrets('/nonexistent', memory=True)
    check('secret mem', (sec.set('k', 'pw'), sec.get('k', 'memory')), ('memory', 'pw'))
    calls = []

    def fake_run(argv, **kw):
        calls.append(argv[0])

        class R:
            returncode = 1
            stdout = ''
        return R()
    check('no service', Secrets('/nonexistent', run=fake_run).service_open(), False)
