#!/usr/bin/env python3
"""cal_lib: lumia-calendar's logic, without Qt (extras/apps/calendar; our own code).

- iCalendar (RFC 5545) text: unfolding and folding lines, properties and parameters, TEXT escapes;
- events (VEVENT): DTSTART, DTEND or DURATION, all-day dates, UTC, floating and TZID times (zoneinfo; common
  Windows zone names mapped), RRULE (FREQ DAILY/WEEKLY/MONTHLY/YEARLY with INTERVAL, COUNT, UNTIL, BYDAY with
  ordinals, BYMONTHDAY, BYMONTH, BYSETPOS, WKST), EXDATE, RECURRENCE-ID overrides, VALARM reminders;
- the store: local calendars (one .ics file each, written by us) and subscribed calendars (a copy of an https
  iCal address, read-only), calendars.json for names, colours and check boxes;
- occurrences in a time range, day layouts for the time grid, the agenda, the month grid, search;
- upcoming.json for Start's Calendar tile, and the reminders (notify-send) that `lumia-calendar --remind` fires.

Times handed to the QML are Unix seconds; all-day events start and end at local midnights (the end exclusive).
"""

import calendar as pycal
import datetime as dt
import json
import os
import re
import shutil
import time
import uuid

try:
    import zoneinfo
except ImportError:                     # Python < 3.9
    zoneinfo = None

DAY = dt.timedelta(days=1)
WEEKDAYS = ['MO', 'TU', 'WE', 'TH', 'FR', 'SA', 'SU']          # Python's weekday() order
DAY_NAMES = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
MONTH_NAMES = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
               'November', 'December']
ORDINALS = {1: 'first', 2: 'second', 3: 'third', 4: 'fourth', -1: 'last'}

# Our own palette (the Windows accent colours); the phone's calendar colours are computed in its code.
COLORS = ['#0078D7', '#E81123', '#FF8C00', '#FFB900', '#107C10', '#00B7C3', '#8764B8', '#E3008C', '#0099BC',
          '#567C73', '#847545', '#69797E']
REMINDERS = [-1, 0, 5, 15, 30, 60, 120, 720, 1080, 1440, 10080]   # minutes before; -1 none

PRODID = '-//lumia//lumia-calendar 1.0//EN'
MAX_STEPS = 20000                       # periods walked for one rule (a safety stop)

# Windows time zone names some Outlook/Exchange ICS files use, to IANA names (the common ones).
WINDOWS_ZONES = {
    'UTC': 'UTC', 'GMT Standard Time': 'Europe/London', 'Greenwich Standard Time': 'Atlantic/Reykjavik',
    'W. Europe Standard Time': 'Europe/Berlin', 'Central Europe Standard Time': 'Europe/Budapest',
    'Romance Standard Time': 'Europe/Paris', 'Central European Standard Time': 'Europe/Warsaw',
    'E. Europe Standard Time': 'Europe/Chisinau', 'FLE Standard Time': 'Europe/Kiev',
    'GTB Standard Time': 'Europe/Bucharest', 'Russian Standard Time': 'Europe/Moscow',
    'South Africa Standard Time': 'Africa/Johannesburg', 'E. Africa Standard Time': 'Africa/Nairobi',
    'W. Central Africa Standard Time': 'Africa/Lagos', 'Egypt Standard Time': 'Africa/Cairo',
    'Israel Standard Time': 'Asia/Jerusalem', 'Arabian Standard Time': 'Asia/Dubai',
    'Arab Standard Time': 'Asia/Riyadh', 'India Standard Time': 'Asia/Kolkata', 'China Standard Time': 'Asia/Shanghai',
    'Tokyo Standard Time': 'Asia/Tokyo', 'Korea Standard Time': 'Asia/Seoul', 'Singapore Standard Time': 'Asia/Singapore',
    'SE Asia Standard Time': 'Asia/Bangkok', 'AUS Eastern Standard Time': 'Australia/Sydney',
    'E. Australia Standard Time': 'Australia/Brisbane', 'W. Australia Standard Time': 'Australia/Perth',
    'New Zealand Standard Time': 'Pacific/Auckland', 'Eastern Standard Time': 'America/New_York',
    'Central Standard Time': 'America/Chicago', 'Mountain Standard Time': 'America/Denver',
    'US Mountain Standard Time': 'America/Phoenix', 'Pacific Standard Time': 'America/Los_Angeles',
    'Alaskan Standard Time': 'America/Anchorage', 'Hawaiian Standard Time': 'Pacific/Honolulu',
    'Atlantic Standard Time': 'America/Halifax', 'Canada Central Standard Time': 'America/Regina',
    'SA Pacific Standard Time': 'America/Bogota', 'E. South America Standard Time': 'America/Sao_Paulo',
    'Argentina Standard Time': 'America/Argentina/Buenos_Aires', 'Mexico Standard Time': 'America/Mexico_City',
    'Central America Standard Time': 'America/Guatemala', 'Turkey Standard Time': 'Europe/Istanbul',
    'Pakistan Standard Time': 'Asia/Karachi', 'Bangladesh Standard Time': 'Asia/Dhaka',
    'Taipei Standard Time': 'Asia/Taipei', 'W. Asia Standard Time': 'Asia/Tashkent',
}


# ---------------------------------------------------------------- time helpers

def local_zone_name():
    """The system's IANA zone name ('Africa/Lusaka'), or '' (then local times are written floating)."""
    tz = os.environ.get('TZ', '').lstrip(':')
    if tz and '/' in tz and not tz.startswith('/'):
        return tz
    try:
        link = os.readlink('/etc/localtime')
        m = re.search(r'zoneinfo/(.+)$', link)
        if m:
            return m.group(1)
    except OSError:
        pass
    try:
        with open('/etc/timezone') as f:
            return f.read().strip()
    except OSError:
        return ''


_ZONES = {}


def get_zone(name):
    """A tzinfo for TZID NAME (IANA, a Windows name, or a /-prefixed IANA path), or None (unknown: local)."""
    if not name:
        return None
    if name in _ZONES:
        return _ZONES[name]
    z = None
    key = name.strip().strip('"')
    key = WINDOWS_ZONES.get(key, key)
    m = re.search(r'([A-Za-z]+/[A-Za-z_+\-]+(?:/[A-Za-z_+\-]+)?)$', key)   # "/mozilla.org/.../Europe/Berlin"
    if key.upper() in ('UTC', 'GMT', 'Z', 'ETC/UTC'):
        z = dt.timezone.utc
    elif zoneinfo is not None:
        for k in (key, m.group(1) if m else None):
            if not k:
                continue
            try:
                z = zoneinfo.ZoneInfo(k)
                break
            except (zoneinfo.ZoneInfoNotFoundError, ValueError, OSError):
                continue
    _ZONES[name] = z
    return z


def aware(naive, tz):
    """A wall-clock time in TZ (None: the system's local time) as an aware datetime."""
    if tz is None:
        return naive.astimezone()       # naive is read as local time (mktime; DST included)
    return naive.replace(tzinfo=tz)


def epoch(x):
    """Unix seconds of a date (its local midnight) or a datetime (naive = local)."""
    if isinstance(x, dt.datetime):
        return int(x.timestamp())
    return int(dt.datetime.combine(x, dt.time()).timestamp())


def local_date(t):
    """The local date of Unix seconds T."""
    return dt.datetime.fromtimestamp(t).date()


def midnight(d):
    return epoch(d)


# ---------------------------------------------------------------- iCalendar text

def unfold(text):
    """The logical content lines (CRLF + space/tab continuations joined)."""
    out = []
    for raw in re.split(r'\r\n|\n|\r', text):
        if raw[:1] in (' ', '\t') and out:
            out[-1] += raw[1:]
        elif raw.strip():
            out.append(raw)
    return out


def fold(line):
    """LINE folded at 75 octets (UTF-8, not splitting a character), CRLF-terminated."""
    b = line.encode('utf-8')
    if len(b) <= 75:
        return line + '\r\n'
    parts, cur, size = [], '', 0
    limit = 75
    for ch in line:
        n = len(ch.encode('utf-8'))
        if size + n > limit:
            parts.append(cur)
            cur, size, limit = '', 0, 74      # continuation lines start with a space
        cur += ch
        size += n
    parts.append(cur)
    return '\r\n '.join(parts) + '\r\n'


def parse_line(line):
    """'DTSTART;TZID="Europe/Berlin":2027...' -> ('DTSTART', {'TZID': 'Europe/Berlin'}, '2027...')"""
    i, inq, n = 0, False, len(line)
    while i < n:
        c = line[i]
        if c == '"':
            inq = not inq
        elif c == ':' and not inq:
            break
        i += 1
    head, value = line[:i], line[i + 1:]
    parts = re.findall(r'(?:[^;"]|"[^"]*")+', head)
    name = parts[0].strip().upper() if parts else ''
    params = {}
    for p in parts[1:]:
        k, _, v = p.partition('=')
        params[k.strip().upper()] = v.strip().strip('"')
    return name, params, value


def unescape(v):
    out, i = [], 0
    while i < len(v):
        c = v[i]
        if c == '\\' and i + 1 < len(v):
            nx = v[i + 1]
            out.append('\n' if nx in 'nN' else nx)
            i += 2
            continue
        out.append(c)
        i += 1
    return ''.join(out)


def escape(v):
    return (v or '').replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,').replace('\r\n', '\n') \
        .replace('\n', '\\n')


def parse_dt(value, params, default_tz=None):
    """A DATE (dt.date) or DATE-TIME (aware datetime; floating ones in DEFAULT_TZ or local), or None."""
    value = value.strip()
    try:
        if params.get('VALUE', '').upper() == 'DATE' or re.fullmatch(r'\d{8}', value):
            return dt.date(int(value[:4]), int(value[4:6]), int(value[6:8]))
        m = re.fullmatch(r'(\d{4})(\d\d)(\d\d)T(\d\d)(\d\d)(\d\d)?(Z?)', value)
        if not m:
            return None
        naive = dt.datetime(*(int(g) for g in m.groups()[:5]), int(m.group(6) or 0))
        if m.group(7):
            return naive.replace(tzinfo=dt.timezone.utc)
        tz = get_zone(params.get('TZID')) if params.get('TZID') else default_tz
        return aware(naive, tz)
    except ValueError:
        return None


def parse_duration(v):
    """'-P1DT2H30M' -> timedelta (negative allowed), None when it isn't one."""
    m = re.fullmatch(r'([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?', v.strip())
    if not m or v.strip() in ('P', '-P', '+P'):
        return None
    w, d, h, mi, s = (int(g or 0) for g in m.groups()[1:])
    td = dt.timedelta(weeks=w, days=d, hours=h, minutes=mi, seconds=s)
    return -td if m.group(1) == '-' else td


def format_dt(x, tzname=''):
    """(params, value) for writing a date or an aware datetime: TZNAME given -> local wall time with TZID; else
    UTC with Z; a date -> VALUE=DATE."""
    if not isinstance(x, dt.datetime):
        return ';VALUE=DATE', x.strftime('%Y%m%d')
    if tzname and get_zone(tzname) is not None:
        loc = x.astimezone(get_zone(tzname))
        return ';TZID=' + tzname, loc.strftime('%Y%m%dT%H%M%S')
    if tzname == 'floating':
        return '', x.astimezone().strftime('%Y%m%dT%H%M%S')
    return '', x.astimezone(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')


def parse_rrule(value):
    """'FREQ=WEEKLY;BYDAY=MO,WE' -> dict with lists for BY* parts; None when FREQ is missing."""
    rule = {}
    for part in value.split(';'):
        k, _, v = part.partition('=')
        k = k.strip().upper()
        v = v.strip()
        if not k:
            continue
        if k in ('BYDAY',):
            days = []
            for d in v.split(','):
                m = re.fullmatch(r'([+-]?\d{1,2})?(MO|TU|WE|TH|FR|SA|SU)', d.strip().upper())
                if m:
                    days.append((int(m.group(1)) if m.group(1) else 0, WEEKDAYS.index(m.group(2))))
            rule[k] = days
        elif k in ('BYMONTHDAY', 'BYMONTH', 'BYSETPOS', 'BYYEARDAY', 'BYWEEKNO', 'BYHOUR', 'BYMINUTE'):
            try:
                rule[k] = [int(x) for x in v.split(',') if x.strip()]
            except ValueError:
                rule[k] = []
        elif k in ('INTERVAL', 'COUNT'):
            try:
                rule[k] = max(1, int(v))
            except ValueError:
                pass
        else:
            rule[k] = v.upper() if k in ('FREQ', 'WKST') else v
    if rule.get('FREQ') not in ('DAILY', 'WEEKLY', 'MONTHLY', 'YEARLY', 'HOURLY', 'MINUTELY', 'SECONDLY'):
        return None
    return rule


def format_rrule(rule):
    out = ['FREQ=' + rule['FREQ']]
    if rule.get('INTERVAL', 1) > 1:
        out.append('INTERVAL=%d' % rule['INTERVAL'])
    if rule.get('COUNT'):
        out.append('COUNT=%d' % rule['COUNT'])
    if rule.get('UNTIL'):
        out.append('UNTIL=' + rule['UNTIL'])
    if rule.get('BYMONTH'):
        out.append('BYMONTH=' + ','.join(str(x) for x in rule['BYMONTH']))
    if rule.get('BYDAY'):
        out.append('BYDAY=' + ','.join(('%d' % n if n else '') + WEEKDAYS[d] for n, d in rule['BYDAY']))
    for k in ('BYMONTHDAY', 'BYSETPOS'):
        if rule.get(k):
            out.append(k + '=' + ','.join(str(x) for x in rule[k]))
    if rule.get('WKST'):
        out.append('WKST=' + rule['WKST'])
    return ';'.join(out)


# ---------------------------------------------------------------- calendars and events

def new_event():
    return {'uid': '', 'summary': '', 'location': '', 'description': '', 'start': None, 'end': None,
            'allDay': False, 'rrule': None, 'exdates': [], 'recurrenceId': None, 'alarm': -1, 'tzname': '',
            'organizer': '', 'status': '', 'extra': [], 'sequence': 0}


def parse_ics(text):
    """{'name', 'color', 'events': [event dicts], 'other': [raw lines of other components]}"""
    lines = unfold(text)
    cal = {'name': '', 'color': '', 'events': [], 'other': [], 'tz': None}
    stack = []
    ev = None
    sub = []                    # lines of a component nested in the event (VALARM etc.)
    for line in lines:
        name, params, value = parse_line(line)
        if name == 'BEGIN':
            comp = value.strip().upper()
            stack.append(comp)
            if comp == 'VEVENT' and len(stack) >= 1 and ev is None:
                ev = new_event()
                ev['_raw'] = []
            elif ev is not None:
                sub = [line]
            elif comp not in ('VCALENDAR',):
                cal['other'].append(line)
            continue
        if name == 'END':
            comp = value.strip().upper()
            if stack:
                stack.pop()
            if comp == 'VEVENT' and ev is not None:
                finish_event(ev, cal['tz'])
                if ev['start'] is not None:
                    cal['events'].append(ev)
                ev = None
            elif ev is not None:
                sub.append(line)
                if comp == 'VALARM':
                    alarm_from(ev, sub)
                else:
                    ev['extra'].extend(sub)
                sub = []
            elif comp not in ('VCALENDAR',):
                cal['other'].append(line)
            continue
        if ev is not None:
            if len(stack) > 1 and stack[-1] != 'VEVENT':
                sub.append(line)
                continue
            ev['_raw'].append((name, params, value, line))
        elif stack and stack[-1] == 'VCALENDAR':
            if name == 'X-WR-CALNAME':
                cal['name'] = unescape(value)
            elif name in ('X-APPLE-CALENDAR-COLOR', 'COLOR') and re.fullmatch(r'#[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?',
                                                                              value.strip()):
                cal['color'] = value.strip()[:7].upper()
            elif name == 'X-WR-TIMEZONE':
                cal['tz'] = get_zone(value.strip())
        elif stack:
            cal['other'].append(line)
    return cal


def alarm_from(ev, lines):
    """Take a VALARM's TRIGGER (relative to the start) as the event's reminder, in minutes before."""
    for line in lines:
        name, params, value = parse_line(line)
        if name == 'TRIGGER' and params.get('VALUE', '').upper() != 'DATE-TIME' and \
                params.get('RELATED', 'START').upper() == 'START':
            d = parse_duration(value)
            if d is not None and ev['alarm'] < 0:
                ev['alarm'] = max(0, int(-d.total_seconds() // 60))
            return
    ev['extra'].extend(lines)           # an absolute trigger: kept as it was, not used


def finish_event(ev, cal_tz):
    raw = ev.pop('_raw')
    dur = None
    for name, params, value, line in raw:
        if name == 'UID':
            ev['uid'] = value.strip()
        elif name == 'SUMMARY':
            ev['summary'] = unescape(value)
        elif name == 'LOCATION':
            ev['location'] = unescape(value)
        elif name == 'DESCRIPTION':
            ev['description'] = unescape(value)
        elif name == 'DTSTART':
            ev['start'] = parse_dt(value, params, cal_tz)
            if params.get('TZID'):
                ev['tzname'] = params['TZID']
        elif name == 'DTEND':
            ev['end'] = parse_dt(value, params, cal_tz)
        elif name == 'DURATION':
            dur = parse_duration(value)
        elif name == 'RRULE':
            ev['rrule'] = parse_rrule(value)
            if ev['rrule'] is None:
                ev['extra'].append(line)
        elif name == 'EXDATE':
            for v in value.split(','):
                x = parse_dt(v, params, cal_tz)
                if x is not None:
                    ev['exdates'].append(x)
        elif name == 'RECURRENCE-ID':
            ev['recurrenceId'] = parse_dt(value, params, cal_tz)
        elif name == 'ORGANIZER':
            ev['organizer'] = params.get('CN', '') or re.sub(r'^mailto:', '', value, flags=re.I)
            ev['extra'].append(line)
        elif name == 'STATUS':
            ev['status'] = value.strip().upper()
            ev['extra'].append(line)
        elif name == 'SEQUENCE':
            try:
                ev['sequence'] = int(value)
            except ValueError:
                pass
        elif name in ('DTSTAMP', 'CREATED', 'LAST-MODIFIED'):
            pass
        else:
            ev['extra'].append(line)
    s = ev['start']
    if s is None:
        return
    ev['allDay'] = not isinstance(s, dt.datetime)
    e = ev['end']
    if e is not None and isinstance(e, dt.datetime) != isinstance(s, dt.datetime):
        e = None
    if e is None and dur is not None:
        e = s + dur
    if e is None:
        e = s + DAY if ev['allDay'] else s
    if e < s:
        e = s
    ev['end'] = e
    if not ev['uid']:
        ev['uid'] = 'nouid-%s-%s' % (epoch(s), abs(hash(ev['summary'])) % 10 ** 8)


def event_lines(ev, stamp):
    """The VEVENT's content lines, for a calendar we write."""
    tzname = ev.get('tzname') or ''
    out = ['BEGIN:VEVENT', 'UID:' + ev['uid'], 'DTSTAMP:' + stamp]
    if ev.get('recurrenceId') is not None:
        p, v = format_dt(ev['recurrenceId'], tzname)
        out.append('RECURRENCE-ID' + p + ':' + v)
    p, v = format_dt(ev['start'], tzname)
    out.append('DTSTART' + p + ':' + v)
    p, v = format_dt(ev['end'], tzname)
    out.append('DTEND' + p + ':' + v)
    if ev.get('sequence'):
        out.append('SEQUENCE:%d' % ev['sequence'])
    out.append('SUMMARY:' + escape(ev['summary']))
    if ev.get('location'):
        out.append('LOCATION:' + escape(ev['location']))
    if ev.get('description'):
        out.append('DESCRIPTION:' + escape(ev['description']))
    if ev.get('rrule'):
        out.append('RRULE:' + format_rrule(ev['rrule']))
    for x in ev.get('exdates') or []:
        p, v = format_dt(x, tzname)
        out.append('EXDATE' + p + ':' + v)
    out.extend(ev.get('extra') or [])
    if ev.get('alarm', -1) >= 0:
        out += ['BEGIN:VALARM', 'ACTION:DISPLAY', 'DESCRIPTION:' + escape(ev['summary'] or 'Reminder'),
                'TRIGGER:-PT%dM' % ev['alarm'], 'END:VALARM']
    out.append('END:VEVENT')
    return out


def write_ics(events, name, now=None):
    stamp = (now or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:' + PRODID, 'CALSCALE:GREGORIAN',
             'X-WR-CALNAME:' + escape(name)]
    for ev in events:
        lines.extend(event_lines(ev, stamp))
    lines.append('END:VCALENDAR')
    return ''.join(fold(ln) for ln in lines)


# ---------------------------------------------------------------- recurrence

def _wall(x):
    """(naive wall-clock datetime or date, tz) of an event start: tz None = local/floating; dates stay dates."""
    if isinstance(x, dt.datetime):
        return x.replace(tzinfo=None), x.tzinfo
    return x, None


def _month_days(year, month, rule, start_day):
    """Candidate days of one month for a MONTHLY rule (or a YEARLY one with BYMONTH)."""
    ndays = pycal.monthrange(year, month)[1]
    mdays = None
    if rule.get('BYMONTHDAY'):
        mdays = set()
        for d in rule['BYMONTHDAY']:
            dd = d if d > 0 else ndays + d + 1
            if 1 <= dd <= ndays:
                mdays.add(dd)
    wdays = None
    if rule.get('BYDAY'):
        wdays = set()
        for n, wd in rule['BYDAY']:
            days = [d for d in range(1, ndays + 1) if dt.date(year, month, d).weekday() == wd]
            if n == 0:
                wdays.update(days)
            elif -len(days) <= n <= len(days) and n != 0:
                wdays.add(days[n - 1] if n > 0 else days[n])
    if mdays is None and wdays is None:
        return [start_day] if start_day <= ndays else []
    if mdays is None:
        return sorted(wdays)
    if wdays is None:
        return sorted(mdays)
    return sorted(mdays & wdays)


def _setpos(days, rule):
    if not rule.get('BYSETPOS') or not days:
        return days
    out = set()
    for p in rule['BYSETPOS']:
        if 0 < p <= len(days):
            out.add(days[p - 1])
        elif -len(days) <= p < 0:
            out.add(days[p])
    return sorted(out)


def rule_dates(start, rule, until_date, skip_to=None):
    """Yield the dates a rule makes, in order, from START's date (a date) on, through UNTIL_DATE. SKIP_TO: a date the
    caller needs nothing before (periods before it are jumped over when COUNT doesn't need them counted)."""
    freq = rule['FREQ']
    iv = rule.get('INTERVAL', 1)
    bymonth = set(rule.get('BYMONTH') or [])
    count_needed = bool(rule.get('COUNT'))
    if freq == 'DAILY':
        k = 0
        if skip_to and not count_needed and skip_to > start:
            k = max(0, ((skip_to - start).days // iv) - 1)
        for _ in range(MAX_STEPS):
            d = start + dt.timedelta(days=k * iv)
            k += 1
            if d > until_date:
                return
            if bymonth and d.month not in bymonth:
                continue
            if rule.get('BYMONTHDAY'):
                nd = pycal.monthrange(d.year, d.month)[1]
                if not any(d.day == (x if x > 0 else nd + x + 1) for x in rule['BYMONTHDAY']):
                    continue
            if rule.get('BYDAY') and d.weekday() not in [wd for _, wd in rule['BYDAY']]:
                continue
            yield d
        return
    if freq == 'WEEKLY':
        wkst = WEEKDAYS.index(rule['WKST']) if rule.get('WKST') in WEEKDAYS else 0
        week0 = start - dt.timedelta(days=(start.weekday() - wkst) % 7)
        days = sorted({wd for _, wd in rule.get('BYDAY') or []} or {start.weekday()},
                      key=lambda wd: (wd - wkst) % 7)
        k = 0
        if skip_to and not count_needed and skip_to > start:
            k = max(0, ((skip_to - week0).days // (7 * iv)) - 1)
        for _ in range(MAX_STEPS):
            w = week0 + dt.timedelta(days=7 * iv * k)
            k += 1
            if w > until_date:
                return
            cands = [w + dt.timedelta(days=(wd - wkst) % 7) for wd in days]
            cands = [d for d in cands if not bymonth or d.month in bymonth]
            for d in _setpos(cands, rule):
                if d >= start:
                    if d > until_date:
                        return
                    yield d
        return
    if freq == 'MONTHLY':
        k = 0
        if skip_to and not count_needed and skip_to > start:
            k = max(0, ((skip_to.year - start.year) * 12 + skip_to.month - start.month) // iv - 1)
        for _ in range(MAX_STEPS):
            mi = start.month - 1 + k * iv
            y, m = start.year + mi // 12, mi % 12 + 1
            k += 1
            if dt.date(y, m, 1) > until_date:
                return
            if bymonth and m not in bymonth:
                continue
            for dd in _setpos(_month_days(y, m, rule, start.day), rule):
                d = dt.date(y, m, dd)
                if d >= start:
                    if d > until_date:
                        return
                    yield d
        return
    if freq == 'YEARLY':
        k = 0
        if skip_to and not count_needed and skip_to > start:
            k = max(0, (skip_to.year - start.year) // iv - 1)
        months = sorted(bymonth) if bymonth else [start.month]
        for _ in range(MAX_STEPS):
            y = start.year + k * iv
            k += 1
            if dt.date(y, 1, 1) > until_date:
                return
            if rule.get('BYDAY') and not bymonth and not rule.get('BYMONTHDAY'):
                # nth weekday of the year (BYDAY=20MO) or every such weekday
                cands = set()
                ylen = 366 if pycal.isleap(y) else 365
                for n, wd in rule['BYDAY']:
                    alld = [dt.date(y, 1, 1) + dt.timedelta(days=i) for i in range(ylen)]
                    alld = [d for d in alld if d.weekday() == wd]
                    if n == 0:
                        cands.update(alld)
                    elif -len(alld) <= n <= len(alld):
                        cands.add(alld[n - 1] if n > 0 else alld[n])
                cands = sorted(cands)
            else:
                cands = []
                for m in months:
                    sub = dict(rule)
                    if not rule.get('BYDAY') and not rule.get('BYMONTHDAY'):
                        cands += [dt.date(y, m, dd) for dd in _month_days(y, m, {}, start.day)]
                    else:
                        cands += [dt.date(y, m, dd) for dd in _month_days(y, m, sub, start.day)]
            for d in _setpos(sorted(cands), rule):
                if d >= start:
                    if d > until_date:
                        return
                    yield d
        return
    yield start                         # HOURLY and finer: only the first (not supported)


def expand(ev, t0, t1):
    """The (start, end) pairs of EV's occurrences that overlap [T0, T1) (aware datetimes; for all-day events,
    dates), its own start first (RFC 5545: DTSTART is the first occurrence). Overrides are not applied here."""
    s, e = ev['start'], ev['end']
    length = e - s
    all_day = ev['allDay']
    lo = t0.date() if all_day else t0
    hi = (t1.date() if t1.time() == dt.time() else t1.date() + DAY) if all_day else t1
    rule = ev.get('rrule')
    if not rule:
        return [(s, e)] if (s < hi and (e > lo or (e == s and s >= lo))) else []
    wall, tz = _wall(s)
    if not (tz is dt.timezone.utc or (zoneinfo is not None and isinstance(tz, zoneinfo.ZoneInfo))):
        tz = None       # floating or local (a fixed offset from astimezone()): walk in local wall time
    start_date = wall if all_day else wall.date()
    until_date = (t1 + DAY).date() if not all_day else t1.date() + DAY
    until = None
    if rule.get('UNTIL'):
        u = parse_dt(rule['UNTIL'], {}, tz)
        if u is not None:
            until = u
            ud = u if not isinstance(u, dt.datetime) else (u.astimezone(tz) if tz else u.astimezone()).date()
            until_date = min(until_date, ud)
    count = rule.get('COUNT')
    exd = set()
    for x in ev.get('exdates') or []:
        exd.add(x if not isinstance(x, dt.datetime) else int(x.timestamp()))
        if isinstance(x, dt.datetime) and all_day:
            exd.add(x.date())
    out = []
    skip = None if count else (lo if all_day else lo.date()) - length - DAY
    if isinstance(skip, dt.datetime):
        skip = skip.date()
    seen_first = False
    n = 0
    for d in rule_dates(start_date, rule, until_date, skip):
        occ = d if all_day else aware(dt.datetime.combine(d, wall.time()), tz)
        if not seen_first:
            seen_first = True
            if occ != s:            # DTSTART that doesn't match the rule still counts first
                n += 1
                if s < hi and s + length > lo and _key(s, all_day) not in exd:
                    out.append((s, s + length))
        if until is not None and not all_day and isinstance(until, dt.datetime) and occ > until:
            break
        n += 1
        if count and n > count:
            break
        if occ >= hi:
            break
        if occ + length > lo or (length == dt.timedelta(0) and occ >= lo):
            if _key(occ, all_day) not in exd:
                out.append((occ, occ + length))
    return out


def _key(x, all_day):
    return x if all_day or not isinstance(x, dt.datetime) else int(x.timestamp())


# ---------------------------------------------------------------- descriptions

def rule_text(rule, start):
    """'Every Monday', 'Every 2 weeks on Monday, Wednesday', 'Monthly on the first Monday', 'Every day'..."""
    if not rule:
        return ''
    f, iv = rule['FREQ'], rule.get('INTERVAL', 1)
    days = rule.get('BYDAY') or []
    if f == 'DAILY':
        if sorted(wd for _, wd in days) == [0, 1, 2, 3, 4]:
            text = 'Every weekday'
        else:
            text = 'Every day' if iv == 1 else 'Every %d days' % iv
    elif f == 'WEEKLY':
        names = ', '.join(DAY_NAMES[wd] for wd in sorted({wd for _, wd in days} or {start.weekday()}))
        if sorted(wd for _, wd in days) == [0, 1, 2, 3, 4] and iv == 1:
            text = 'Every weekday'
        else:
            text = ('Every %s' % names) if iv == 1 else 'Every %d weeks on %s' % (iv, names)
    elif f == 'MONTHLY':
        what = _month_what(rule, start)
        text = ('Monthly on %s' % what) if iv == 1 else 'Every %d months on %s' % (iv, what)
    elif f == 'YEARLY':
        m = (rule.get('BYMONTH') or [start.month])[0]
        if days and days[0][0]:
            what = 'the %s %s of %s' % (ORDINALS.get(days[0][0], '%dth' % days[0][0]), DAY_NAMES[days[0][1]],
                                         MONTH_NAMES[m - 1])
        else:
            md = (rule.get('BYMONTHDAY') or [start.day])[0]
            what = '%s %d' % (MONTH_NAMES[m - 1], md)
        text = ('Every year on %s' % what) if iv == 1 else 'Every %d years on %s' % (iv, what)
    else:
        text = 'Repeats'
    if rule.get('COUNT'):
        text += ', %d times' % rule['COUNT']
    elif rule.get('UNTIL'):
        u = parse_dt(rule['UNTIL'], {})
        if u is not None:
            ud = u if not isinstance(u, dt.datetime) else u.astimezone().date()
            text += ', until %s %d, %d' % (MONTH_NAMES[ud.month - 1], ud.day, ud.year)
    return text


def _month_what(rule, start):
    days = rule.get('BYDAY') or []
    if days and days[0][0]:
        return 'the %s %s' % (ORDINALS.get(days[0][0], '%dth' % days[0][0]), DAY_NAMES[days[0][1]])
    if days and rule.get('BYSETPOS'):
        p = rule['BYSETPOS'][0]
        return 'the %s %s' % (ORDINALS.get(p, '%dth' % p),
                              'weekday' if sorted(d for _, d in days) == [0, 1, 2, 3, 4] else 'day')
    md = (rule.get('BYMONTHDAY') or [start.day])[0]
    return 'day %d' % md if md > 0 else 'the last day'


def reminder_text(minutes):
    if minutes is None or minutes < 0:
        return 'None'
    if minutes == 0:
        return 'At start time'
    if minutes % 10080 == 0:
        n = minutes // 10080
        return '%d week%s before' % (n, 's' if n > 1 else '')
    if minutes % 1440 == 0:
        n = minutes // 1440
        return '%d day%s before' % (n, 's' if n > 1 else '')
    if minutes % 60 == 0:
        n = minutes // 60
        return '%d hour%s before' % (n, 's' if n > 1 else '')
    return '%d minute%s before' % (minutes, 's' if minutes > 1 else '')


def nth_of_month(d):
    """(n, weekday) of date D: 1..4, or -1 for the last such weekday."""
    n = (d.day - 1) // 7 + 1
    if d.day + 7 > pycal.monthrange(d.year, d.month)[1]:
        return (-1 if n >= 4 else n), d.weekday()
    return n, d.weekday()


# ---------------------------------------------------------------- the store

class Store:
    """Calendars and their events. ROOT: the data folder (None: memory only, for test runs)."""

    def __init__(self, root=None, log=None):
        self.root = root
        self.log = log or (lambda m: None)
        self.calendars = []             # dicts: id, name, color, kind ('local'/'subscribed'), url, checked, ...
        self.events = {}                # calendar id -> [event dicts]
        self.mtimes = {}
        self.tzname = local_zone_name() or 'floating'
        if root:
            os.makedirs(os.path.join(root, 'calendars'), exist_ok=True)
            os.makedirs(os.path.join(root, 'subscriptions'), exist_ok=True)
        self.load()

    # files
    def _cal_path(self, c):
        if not self.root:
            return None
        sub = 'calendars' if c['kind'] == 'local' else 'subscriptions'
        return os.path.join(self.root, sub, c['id'] + '.ics')

    def _meta_path(self):
        return os.path.join(self.root, 'calendars.json') if self.root else None

    def load(self):
        meta = None
        if self.root:
            try:
                with open(self._meta_path(), encoding='utf-8') as f:
                    meta = json.load(f)
            except (OSError, ValueError):
                meta = None
        if not isinstance(meta, list) or not meta:
            if not self.calendars:
                self.calendars = [{'id': 'calendar', 'name': 'Calendar', 'color': COLORS[0], 'kind': 'local',
                                   'url': '', 'checked': True}]
                self.save_meta()
        else:
            self.calendars = [c for c in meta if isinstance(c, dict) and c.get('id')]
        self.events = {}
        for c in self.calendars:
            self.read_calendar(c)
        if self.root:
            try:
                self.mtimes['.meta'] = os.path.getmtime(self._meta_path())
            except OSError:
                pass

    def read_calendar(self, c):
        path = self._cal_path(c)
        self.events[c['id']] = []
        if not path:
            return
        try:
            with open(path, encoding='utf-8', errors='replace') as f:
                text = f.read()
            self.mtimes[c['id']] = os.path.getmtime(path)
        except OSError:
            return
        cal = parse_ics(text)
        self.events[c['id']] = cal['events']

    def changed_on_disk(self):
        """True when calendars.json or a calendar file changed since we read them (another process wrote)."""
        if not self.root:
            return False
        try:
            if os.path.getmtime(self._meta_path()) != self.mtimes.get('.meta'):
                return True
        except OSError:
            pass
        for c in self.calendars:
            try:
                if os.path.getmtime(self._cal_path(c)) != self.mtimes.get(c['id']):
                    return True
            except OSError:
                if c['id'] in self.mtimes:
                    return True
        return False

    def reload_if_changed(self):
        if self.changed_on_disk():
            self.load()
            try:
                self.mtimes['.meta'] = os.path.getmtime(self._meta_path())
            except OSError:
                pass
            return True
        return False

    def _write(self, path, text):
        tmp = path + '.new'
        with open(tmp, 'w', encoding='utf-8', newline='') as f:
            f.write(text)
        os.replace(tmp, path)

    def save_meta(self):
        if not self.root:
            return
        self._write(self._meta_path(), json.dumps(self.calendars, ensure_ascii=False, indent=1))
        try:
            self.mtimes['.meta'] = os.path.getmtime(self._meta_path())
        except OSError:
            pass

    def save_calendar(self, cid):
        c = self.calendar(cid)
        if not c or c['kind'] != 'local' or not self.root:
            return
        path = self._cal_path(c)
        self._write(path, write_ics(self.events.get(cid, []), c['name']))
        self.mtimes[cid] = os.path.getmtime(path)

    # calendars
    def calendar(self, cid):
        for c in self.calendars:
            if c['id'] == cid:
                return c
        return None

    def add_calendar(self, name, color='', kind='local', url=''):
        cid = re.sub(r'[^a-z0-9]+', '-', (name or 'calendar').lower()).strip('-')[:24] or 'calendar'
        base, i = cid, 2
        while self.calendar(cid):
            cid = '%s-%d' % (base, i)
            i += 1
        used = {c['color'] for c in self.calendars}
        color = color or next((x for x in COLORS if x not in used), COLORS[len(self.calendars) % len(COLORS)])
        c = {'id': cid, 'name': name or 'Calendar', 'color': color, 'kind': kind, 'url': url, 'checked': True}
        if kind == 'subscribed':
            c.update({'refreshed': 0, 'error': ''})
        self.calendars.append(c)
        self.events[cid] = []
        self.save_meta()
        if kind == 'local':
            self.save_calendar(cid)
        return c

    def update_calendar(self, cid, **kw):
        c = self.calendar(cid)
        if not c:
            return False
        for k, v in kw.items():
            if k in ('name', 'color', 'checked', 'url', 'refreshed', 'error'):
                c[k] = v
        self.save_meta()
        if 'name' in kw and c['kind'] == 'local':
            self.save_calendar(cid)
        return True

    def remove_calendar(self, cid):
        c = self.calendar(cid)
        if not c or len([x for x in self.calendars if x['kind'] == 'local']) <= 1 and c['kind'] == 'local':
            return False                    # the last calendar on the phone stays
        path = self._cal_path(c)
        if path and os.path.exists(path):
            if c['kind'] == 'local':      # kept, not erased
                d = os.path.join(self.root, 'deleted')
                os.makedirs(d, exist_ok=True)
                shutil.move(path, os.path.join(d, '%s-%d.ics' % (cid, int(time.time()))))
            else:
                os.remove(path)
        self.calendars.remove(c)
        self.events.pop(cid, None)
        self.save_meta()
        return True

    def set_subscription_text(self, cid, text):
        """Store a downloaded iCal text for subscription CID; returns the number of events or raises ValueError."""
        if 'BEGIN:VCALENDAR' not in text.upper():
            raise ValueError("That address didn't give a calendar.")
        cal = parse_ics(text)
        c = self.calendar(cid)
        if c is None:
            raise ValueError('No such calendar')
        self.events[cid] = cal['events']
        path = self._cal_path(c)
        if path:
            self._write(path, text)
            self.mtimes[cid] = os.path.getmtime(path)
        if cal['name'] and c.get('name') in ('', 'Subscribed calendar'):
            c['name'] = cal['name']
        c['refreshed'] = int(time.time())
        c['error'] = ''
        self.save_meta()
        return len(cal['events'])

    # events
    def find(self, cid, uid, rid=None):
        for ev in self.events.get(cid, []):
            if ev['uid'] == uid and ((rid is None and ev.get('recurrenceId') is None) or
                                     (rid is not None and ev.get('recurrenceId') is not None and
                                      _same(ev['recurrenceId'], rid))):
                return ev
        return None

    def occurrences(self, t0, t1, only_checked=True, cids=None):
        """Occurrence dicts overlapping [T0, T1) (Unix seconds), sorted by start (all-day first)."""
        a = dt.datetime.fromtimestamp(t0).astimezone()
        b = dt.datetime.fromtimestamp(t1).astimezone()
        out = []
        for c in self.calendars:
            if (only_checked and not c.get('checked', True)) or (cids is not None and c['id'] not in cids):
                continue
            evs = self.events.get(c['id'], [])
            overrides = {}
            for ev in evs:
                if ev.get('recurrenceId') is not None:
                    overrides.setdefault(ev['uid'], []).append(ev)
            for ev in evs:
                if ev.get('recurrenceId') is not None:
                    if not any(m['uid'] == ev['uid'] and m.get('recurrenceId') is None for m in evs):
                        for s, e in expand(ev, a, b):     # an override without its series
                            out.append(self._occ(c, ev, s, e, None))
                    continue
                ovs = overrides.get(ev['uid'], [])
                ov_keys = {_key(o['recurrenceId'], ev['allDay']) for o in ovs}
                for s, e in expand(ev, a, b):
                    if ev.get('rrule') and _key(s, ev['allDay']) in ov_keys:
                        continue
                    out.append(self._occ(c, ev, s, e, s if ev.get('rrule') else None))
                for o in ovs:
                    if o.get('status') == 'CANCELLED':
                        continue
                    for s, e in expand(o, a, b):
                        out.append(self._occ(c, o, s, e, o['recurrenceId'], series=ev))
        out.sort(key=lambda o: (o['start'] - (0 if not o['allDay'] else 1), not o['allDay'], o['end'], o['title']))
        return out

    def _occ(self, c, ev, s, e, rid, series=None):
        rid_txt = ''
        if rid is not None:
            rid_txt = rid.isoformat() if not isinstance(rid, dt.datetime) else str(int(rid.timestamp()))
        rule_src = series or ev
        first = rule_src['start']
        if isinstance(first, dt.datetime):
            first = first.astimezone().date()
        return {'key': '%s|%s|%s' % (c['id'], ev['uid'], rid_txt), 'calendar': c['id'], 'calendarName': c['name'],
                'color': c['color'], 'title': ev['summary'] or '(No title)', 'location': ev['location'],
                'notes': ev['description'], 'start': epoch(s), 'end': epoch(e), 'allDay': ev['allDay'],
                'recurring': bool(rule_src.get('rrule')), 'repeat': rule_text(rule_src.get('rrule'), first),
                'reminder': ev.get('alarm', -1), 'readOnly': c['kind'] != 'local',
                'organizer': ev.get('organizer', ''), 'cancelled': ev.get('status') == 'CANCELLED'}

    def parse_key(self, key):
        cid, uid, rid = (key.split('|', 2) + ['', ''])[:3]
        return cid, uid, rid

    def series_of(self, key):
        cid, uid, _ = self.parse_key(key)
        return self.find(cid, uid)

    def event_fields(self, key, scope='one'):
        """The fields the edit page shows, for an occurrence KEY (scope 'one') or its series ('all')."""
        cid, uid, rid = self.parse_key(key)
        series = self.find(cid, uid)
        ev = series
        occ_start = None
        if rid:
            occ_start = _rid_value(rid, series['allDay'] if series else False)
            if scope == 'one':
                ov = self.find(cid, uid, occ_start)
                if ov is not None:
                    ev = ov
        if ev is None:
            for e in self.events.get(cid, []):
                if e['uid'] == uid:
                    ev = e
                    break
        if ev is None:
            return {}
        s, e = ev['start'], ev['end']
        if scope == 'one' and occ_start is not None and ev is series:
            s, e = occ_start, occ_start + (series['end'] - series['start'])
        rule = series.get('rrule') if (series and scope == 'all') else (ev.get('rrule') if not rid else None)
        return {'key': key, 'calendar': cid, 'title': ev['summary'], 'location': ev['location'],
                'notes': ev['description'], 'start': epoch(s), 'end': epoch(e), 'allDay': ev['allDay'],
                'reminder': ev.get('alarm', -1), 'rule': rule_to_fields(rule, s), 'scope': scope,
                'recurring': bool(series and series.get('rrule'))}

    def save_event(self, f):
        """Create or change an event from the edit page's fields F; returns the occurrence key (or raises
        ValueError with a message)."""
        cid = f.get('calendar') or self.calendars[0]['id']
        c = self.calendar(cid)
        if not c or c['kind'] != 'local':
            raise ValueError("Events can't be added to that calendar.")
        all_day = bool(f.get('allDay'))
        if all_day:
            s = local_date(f['start'])
            e = local_date(f['end'])
            if e <= s:
                e = s + DAY
        else:
            s = dt.datetime.fromtimestamp(f['start']).astimezone()
            e = dt.datetime.fromtimestamp(f['end']).astimezone()
            if e < s:
                raise ValueError('The end is before the start.')
        rule = fields_to_rule(f.get('rule') or {}, s if all_day else s.date())
        if all_day and rule and rule.get('UNTIL'):     # RFC 5545: a DATE start takes a DATE UNTIL
            rule['UNTIL'] = local_date(int(f['rule']['until'])).strftime('%Y%m%d')
        key = f.get('key') or ''
        scope = f.get('scope', 'all')
        old_cid, uid, rid = self.parse_key(key) if key else (cid, '', '')
        series = self.find(old_cid, uid) if uid else None
        if (f.get('rule') or {}).get('keep') and series is not None:
            rule = series.get('rrule')          # a rule the edit page can't show, left as it was
        if series is not None and rid and scope == 'one' and series.get('rrule'):
            # one occurrence: an override (RECURRENCE-ID), in the series' calendar
            occ = _rid_value(rid, series['allDay'])
            ov = self.find(old_cid, uid, occ)
            if ov is None:
                ov = new_event()
                ov.update({'uid': uid, 'recurrenceId': occ, 'tzname': series.get('tzname', '')})
                self.events[old_cid].append(ov)
            ov.update({'summary': f.get('title', ''), 'location': f.get('location', ''),
                       'description': f.get('notes', ''), 'start': s, 'end': e, 'allDay': all_day,
                       'alarm': int(f.get('reminder', -1)), 'sequence': ov.get('sequence', 0) + 1})
            if not all_day:
                ov['tzname'] = series.get('tzname') or self.tzname
            self.save_calendar(old_cid)
            return '%s|%s|%s' % (old_cid, uid, rid)
        if series is None:
            series = new_event()
            series['uid'] = '%s@lumia-calendar' % uuid.uuid4()
            self.events.setdefault(cid, []).append(series)
            old_cid = cid
        elif old_cid != cid:                # moved to another calendar: the series and its overrides go
            moving = [x for x in self.events.get(old_cid, []) if x['uid'] == uid]
            self.events[old_cid] = [x for x in self.events.get(old_cid, []) if x['uid'] != uid]
            self.events.setdefault(cid, []).extend(moving)
            self.save_calendar(old_cid)
        was_rule = series.get('rrule')        # (the series' edit page shows its first occurrence's times)
        series.update({'summary': f.get('title', ''), 'location': f.get('location', ''),
                       'description': f.get('notes', ''), 'start': s, 'end': e, 'allDay': all_day,
                       'rrule': rule, 'alarm': int(f.get('reminder', -1)),
                       'sequence': series.get('sequence', 0) + (1 if key else 0)})
        series['tzname'] = '' if all_day else (series.get('tzname') or self.tzname)
        if was_rule != rule:
            series['exdates'] = [x for x in series.get('exdates', []) if rule]
        self.save_calendar(cid)
        if rule:
            return '%s|%s|%s' % (cid, series['uid'], s.isoformat() if all_day else str(epoch(s)))
        return '%s|%s|' % (cid, series['uid'])

    def delete_event(self, key, scope='all'):
        cid, uid, rid = self.parse_key(key)
        c = self.calendar(cid)
        if not c or c['kind'] != 'local':
            return False
        series = self.find(cid, uid)
        if scope == 'one' and rid and series is not None and series.get('rrule'):
            occ = _rid_value(rid, series['allDay'])
            series.setdefault('exdates', []).append(occ)
            self.events[cid] = [x for x in self.events[cid] if not (x['uid'] == uid and
                                                                       x.get('recurrenceId') is not None and
                                                                       _same(x['recurrenceId'], occ))]
        else:
            self.events[cid] = [x for x in self.events.get(cid, []) if x['uid'] != uid]
        self.save_calendar(cid)
        return True

    def import_events(self, text, cid):
        """Add the events of iCal TEXT to local calendar CID (same UID: replaced); returns how many."""
        c = self.calendar(cid)
        if not c or c['kind'] != 'local':
            raise ValueError("Events can't be added to that calendar.")
        cal = parse_ics(text)
        uids = {e['uid'] for e in cal['events']}
        self.events[cid] = [x for x in self.events.get(cid, []) if x['uid'] not in uids] + cal['events']
        for e in cal['events']:
            if isinstance(e['start'], dt.datetime) and not e.get('tzname'):
                e['tzname'] = ''        # UTC or floating times are written as UTC
        self.save_calendar(cid)
        return len(cal['events'])

    # views
    def agenda(self, t0, days, today):
        """[{day, items}] for DAYS days from local midnight T0: days with events, and TODAY (Unix seconds of its
        midnight) even when empty."""
        d0 = local_date(t0)
        t1 = midnight(d0 + dt.timedelta(days=days))
        occs = self.occurrences(t0, t1)
        buckets = {}
        for o in occs:
            for d in days_of(o, d0, d0 + dt.timedelta(days=days)):
                buckets.setdefault(d, []).append(o)
        tday = local_date(today)
        if d0 <= tday < d0 + dt.timedelta(days=days):
            buckets.setdefault(tday, [])
        return [{'day': midnight(d), 'items': buckets[d]} for d in sorted(buckets)]

    def day_columns(self, t0, ndays):
        """[{day, allDay: [...], timed: [{...occurrence, top, bottom, col, cols}]}] for the time grid; top and
        bottom are minutes from the day's midnight (clipped to the day)."""
        d0 = local_date(t0)
        out = []
        occs = self.occurrences(t0, midnight(d0 + dt.timedelta(days=ndays)))
        for i in range(ndays):
            d = d0 + dt.timedelta(days=i)
            a, b = midnight(d), midnight(d + DAY)
            allday, timed = [], []
            for o in occs:
                if o['end'] <= a and not (o['end'] == o['start'] == a) or o['start'] >= b:
                    continue
                if o['allDay'] or (o['end'] - o['start'] >= 86400 and o['start'] <= a and o['end'] >= b):
                    allday.append(o)
                    continue
                top = max(0, (o['start'] - a) // 60)
                bottom = min((b - a) // 60, (o['end'] - a) // 60)
                bottom = max(bottom, top + 15)          # short events still get a line
                timed.append(dict(o, top=top, bottom=bottom))
            layout_columns(timed)
            out.append({'day': a, 'allDay': allday, 'timed': timed})
        return out

    def month_cells(self, year, month, first_day):
        """42 cells from the week holding the 1st: {day, num, inMonth, items (up to 3), more}. FIRST_DAY: 0 Sunday
        ... 6 Saturday (JavaScript's numbering)."""
        first = dt.date(year, month, 1)
        js = (first.weekday() + 1) % 7
        start = first - dt.timedelta(days=(js - first_day) % 7)
        end = start + dt.timedelta(days=42)
        occs = self.occurrences(midnight(start), midnight(end))
        buckets = {}
        for o in occs:
            for d in days_of(o, start, end):
                buckets.setdefault(d, []).append(o)
        cells = []
        for i in range(42):
            d = start + dt.timedelta(days=i)
            items = buckets.get(d, [])
            cells.append({'day': midnight(d), 'num': d.day, 'inMonth': d.month == month,
                          'items': items[:3], 'count': len(items)})
        return cells

    def busy_days(self, t0, t1):
        """Local midnights of the days in [T0, T1) that have events."""
        d0, d1 = local_date(t0), local_date(t1 - 1) + DAY
        s = set()
        for o in self.occurrences(t0, t1):
            for d in days_of(o, d0, d1):
                s.add(midnight(d))
        return sorted(s)

    def search(self, text, now):
        """Events whose title, location or notes hold TEXT: the next occurrence (or the last past one) of each,
        upcoming first."""
        q = (text or '').strip().lower()
        if not q:
            return []
        occs = self.occurrences(now - 365 * 86400, now + 730 * 86400)
        nxt, last = {}, {}
        for o in occs:
            if q not in (o['title'] + '\n' + o['location'] + '\n' + o['notes']).lower():
                continue
            k = o['key'].rsplit('|', 1)[0]
            if o['end'] >= now:
                if k not in nxt or o['start'] < nxt[k]['start']:
                    nxt[k] = o
            elif k not in last or o['start'] > last[k]['start']:
                last[k] = o
        res = list(nxt.values()) + [o for k, o in last.items() if k not in nxt]
        res.sort(key=lambda o: (o['end'] < now, o['start'] if o['end'] >= now else -o['start']))
        return res[:60]

    def upcoming(self, now, days=7, limit=8):
        """Start's Calendar tile: occurrences that end after NOW and start within DAYS days, at most LIMIT."""
        occs = self.occurrences(now, now + days * 86400)
        evs = [{'title': o['title'], 'location': o['location'], 'start': o['start'], 'end': o['end'],
                'allDay': o['allDay'], 'color': o['color'].lower()} for o in occs if o['end'] > now]
        evs.sort(key=lambda e: (e['start'], not e['allDay']))
        return {'updated': int(now), 'events': evs[:limit]}

    def write_upcoming(self, now=None, force=False):
        """Write upcoming.json (atomically) when FORCE or when the events in it changed; True when written."""
        if not self.root:
            return False
        now = int(now or time.time())
        up = self.upcoming(now)
        path = os.path.join(self.root, 'upcoming.json')
        try:
            if force:
                raise ValueError('forced')
            with open(path, encoding='utf-8') as f:
                old = json.load(f)
            if old.get('events') == up['events'] and now - int(old.get('updated', 0)) < 6 * 3600:
                return False
        except (OSError, ValueError, AttributeError):
            pass
        self._write(path, json.dumps(up, ensure_ascii=False))
        return True

    # reminders
    def due_reminders(self, now, fired):
        """Occurrences whose reminder time has come (and that haven't ended), not in FIRED (keys with their
        reminder time); returns [(fire_key, occurrence)]."""
        out = []
        for o in self.occurrences(now - 86400, now + 8 * 86400):
            if o['reminder'] is None or o['reminder'] < 0 or o['cancelled']:
                continue
            at = o['start'] - o['reminder'] * 60
            fk = '%s@%d' % (o['key'], at)
            if at <= now < max(o['end'], o['start'] + 600) and fk not in fired:
                out.append((fk, o))
        return out

    def next_reminder(self, now):
        """Unix seconds of the next reminder after NOW (within 8 days), or None."""
        best = None
        for o in self.occurrences(now, now + 9 * 86400):
            if o['reminder'] is None or o['reminder'] < 0:
                continue
            at = o['start'] - o['reminder'] * 60
            if at > now and (best is None or at < best):
                best = at
        return best


def _same(a, b):
    if isinstance(a, dt.datetime) and isinstance(b, dt.datetime):
        return int(a.timestamp()) == int(b.timestamp())
    if isinstance(a, dt.datetime) or isinstance(b, dt.datetime):
        da = a.date() if isinstance(a, dt.datetime) else a
        db = b.date() if isinstance(b, dt.datetime) else b
        return da == db
    return a == b


def _rid_value(rid, all_day):
    """The recurrence id in an occurrence key: an ISO date for all-day events, else Unix seconds."""
    if re.fullmatch(r'\d{4}-\d\d-\d\d', rid):
        return dt.date.fromisoformat(rid)
    t = dt.datetime.fromtimestamp(int(rid)).astimezone()
    return t.date() if all_day else t


def days_of(o, d0, d1):
    """The local dates in [D0, D1) occurrence O covers (an event ending at midnight doesn't cover the next day)."""
    s = local_date(o['start'])
    last = local_date(o['end'] - 1) if o['end'] > o['start'] else s
    out = []
    d = max(s, d0)
    while d <= last and d < d1:
        out.append(d)
        d += DAY
    return out


def layout_columns(items):
    """Side-by-side columns for overlapping timed items (top/bottom in minutes): sets col and cols."""
    items.sort(key=lambda o: (o['top'], -o['bottom']))
    group, group_end = [], -1
    cols_end = []

    def close(group):
        n = max((g['col'] for g in group), default=-1) + 1
        for g in group:
            g['cols'] = n
    for it in items:
        if group and it['top'] >= group_end:
            close(group)
            group, cols_end = [], []
        for ci, end in enumerate(cols_end):
            if end <= it['top']:
                it['col'] = ci
                cols_end[ci] = it['bottom']
                break
        else:
            it['col'] = len(cols_end)
            cols_end.append(it['bottom'])
        group.append(it)
        group_end = max(group_end, it['bottom'])
    if group:
        close(group)


# ---------------------------------------------------------------- the edit page's repeat fields

def rule_to_fields(rule, start):
    """{'freq': 'none'|'daily'|'weekdays'|'weekly'|'monthly'|'yearly', 'interval', 'days': [0-6 Mon..Sun],
    'monthly': 'day'|'nth', 'until': Unix seconds or 0, 'count', 'other': rule text we can't show}"""
    sd = start if not isinstance(start, dt.datetime) else start.astimezone().date()
    f = {'freq': 'none', 'interval': 1, 'days': [sd.weekday()], 'monthly': 'day', 'until': 0, 'count': 0,
         'other': ''}
    if not rule:
        return f
    fr = rule['FREQ']
    f['interval'] = rule.get('INTERVAL', 1)
    days = sorted({wd for _, wd in rule.get('BYDAY') or []})
    if fr == 'DAILY':
        f['freq'] = 'weekdays' if days == [0, 1, 2, 3, 4] else 'daily'
    elif fr == 'WEEKLY':
        f['freq'] = 'weekdays' if days == [0, 1, 2, 3, 4] and f['interval'] == 1 else 'weekly'
        f['days'] = days or [sd.weekday()]
    elif fr == 'MONTHLY':
        f['freq'] = 'monthly'
        f['monthly'] = 'nth' if any(n for n, _ in rule.get('BYDAY') or []) else 'day'
    elif fr == 'YEARLY':
        f['freq'] = 'yearly'
        f['monthly'] = 'nth' if any(n for n, _ in rule.get('BYDAY') or []) else 'day'
    if rule.get('UNTIL'):
        u = parse_dt(rule['UNTIL'], {})
        if u is not None:
            f['until'] = epoch(u if not isinstance(u, dt.datetime) else u.astimezone().date())
    f['count'] = rule.get('COUNT', 0)
    simple = {'FREQ', 'INTERVAL', 'BYDAY', 'UNTIL', 'COUNT', 'BYMONTHDAY', 'BYMONTH', 'WKST'}
    if set(rule) - simple or (rule.get('BYSETPOS')):
        f['other'] = rule_text(rule, sd)
    return f


def fields_to_rule(f, start_date):
    """The RRULE dict for the edit page's repeat fields F (None for 'none'); START_DATE: the event's first date."""
    fr = f.get('freq', 'none')
    if fr == 'none' or not fr:
        return None
    iv = max(1, int(f.get('interval') or 1))
    rule = {}
    if fr == 'daily':
        rule = {'FREQ': 'DAILY'}
    elif fr == 'weekdays':
        rule = {'FREQ': 'WEEKLY', 'BYDAY': [(0, d) for d in range(5)]}
        iv = 1
    elif fr == 'weekly':
        days = sorted({int(d) for d in (f.get('days') or [start_date.weekday()]) if 0 <= int(d) <= 6})
        rule = {'FREQ': 'WEEKLY', 'BYDAY': [(0, d) for d in days or [start_date.weekday()]]}
    elif fr == 'monthly':
        if f.get('monthly') == 'nth':
            rule = {'FREQ': 'MONTHLY', 'BYDAY': [nth_of_month(start_date)]}
        else:
            rule = {'FREQ': 'MONTHLY', 'BYMONTHDAY': [start_date.day]}
    elif fr == 'yearly':
        if f.get('monthly') == 'nth':
            rule = {'FREQ': 'YEARLY', 'BYMONTH': [start_date.month], 'BYDAY': [nth_of_month(start_date)]}
        else:
            rule = {'FREQ': 'YEARLY', 'BYMONTH': [start_date.month], 'BYMONTHDAY': [start_date.day]}
    else:
        return None
    if iv > 1:
        rule['INTERVAL'] = iv
    if f.get('until'):
        ud = local_date(int(f['until']))
        if ud >= start_date:
            # through the end of that day, in UTC (RFC 5545: UTC when DTSTART has a zone)
            end = dt.datetime.combine(ud, dt.time(23, 59, 59)).astimezone(dt.timezone.utc)
            rule['UNTIL'] = end.strftime('%Y%m%dT%H%M%SZ')
    elif f.get('count'):
        rule['COUNT'] = int(f['count'])
    return rule


# ---------------------------------------------------------------- sample data (test runs, --demo)

def sample_store(now=None, log=None):
    """A memory-only store with made-up events around NOW (test runs never touch real data)."""
    st = Store(None, log)
    now = now or time.time()
    today = local_date(now)

    def at(days, h, m=0):
        return dt.datetime.combine(today + dt.timedelta(days=days), dt.time(h, m)).astimezone()

    def ev(cid, title, s, e, **kw):
        x = new_event()
        x.update({'uid': '%s@sample' % uuid.uuid4(), 'summary': title, 'start': s, 'end': e,
                  'allDay': not isinstance(s, dt.datetime), 'tzname': ''})
        x.update(kw)
        st.events.setdefault(cid, []).append(x)
        return x
    st.calendars[0]['name'] = 'Calendar'
    work = st.add_calendar('Work', COLORS[4])
    hol = st.add_calendar('Holidays', COLORS[1], kind='subscribed', url='https://example.org/holidays.ics')
    ev('calendar', 'Dentist', at(0, 9), at(0, 10), location='Cairo Road clinic', alarm=30,
       description='Bring the insurance card.')
    ev('calendar', 'Lunch with Ann', at(0, 13), at(0, 14), location='Arcades')
    ev(work['id'], 'Project review', at(0, 13, 30), at(0, 15), location='Room 2', alarm=15)
    ev('calendar', 'Day off', today + DAY, today + 2 * DAY)
    ev(work['id'], 'Football practice', at(-14, 18), at(-14, 19, 30), location='Club field',
       rrule={'FREQ': 'WEEKLY', 'BYDAY': [(0, today.weekday())]}, alarm=60)
    ev(work['id'], 'Team stand-up', at(-30, 8, 30), at(-30, 8, 45),
       rrule={'FREQ': 'WEEKLY', 'BYDAY': [(0, d) for d in range(5)]}, alarm=5)
    ev('calendar', 'Trip to Livingstone', today + 4 * DAY, today + 7 * DAY, location='Livingstone')
    ev('calendar', 'Pay rent', today.replace(day=1),
       today.replace(day=1) + DAY, rrule={'FREQ': 'MONTHLY', 'BYMONTHDAY': [1]})
    ev(hol['id'], "New Year's Day", dt.date(today.year + (1 if today.month == 12 else 0), 1, 1),
       dt.date(today.year + (1 if today.month == 12 else 0), 1, 2), rrule={'FREQ': 'YEARLY'})
    ev(hol['id'], 'Holiday', today + 9 * DAY, today + 10 * DAY)
    return st


# ---------------------------------------------------------------- self-test

def selftest(check):
    tz_ok = get_zone('Europe/Berlin') is not None
    check('zoneinfo has Europe/Berlin', tz_ok)

    # text
    lines = unfold('BEGIN:VEVENT\r\nSUMMARY:A long\r\n  line\r\nEND:VEVENT\r\n')
    check('unfold joins continuation lines', lines == ['BEGIN:VEVENT', 'SUMMARY:A long line', 'END:VEVENT'],
          lines)
    long = 'DESCRIPTION:' + 'é' * 80
    folded = fold(long)
    check('fold keeps lines within 75 octets', all(len(x.encode()) <= 75 for x in folded.split('\r\n') if x),
          folded)
    check('fold then unfold is the line', unfold(folded) == [long])
    check('escape/unescape', unescape(escape('a,b;c\\d\ne')) == 'a,b;c\\d\ne')
    n, p, v = parse_line('DTSTART;TZID="America/New_York":20270102T090000')
    check('parse_line with quoted param', (n, p, v) == ('DTSTART', {'TZID': 'America/New_York'}, '20270102T090000'))
    n, p, v = parse_line('LOCATION;ALTREP="http://x:y":Room 1: east')
    check('parse_line colon in quoted param and value', (p['ALTREP'], v) == ('http://x:y', 'Room 1: east'))
    check('duration', parse_duration('-P1DT2H30M') == -dt.timedelta(days=1, hours=2, minutes=30) and
          parse_duration('PT15M') == dt.timedelta(minutes=15) and parse_duration('P2W') == dt.timedelta(weeks=2))

    # parse a calendar
    ics = '\r\n'.join([
        'BEGIN:VCALENDAR', 'VERSION:2.0', 'X-WR-CALNAME:Test', 'X-WR-TIMEZONE:Europe/Berlin',
        'BEGIN:VTIMEZONE', 'TZID:Europe/Berlin', 'END:VTIMEZONE',
        'BEGIN:VEVENT', 'UID:a1', 'SUMMARY:Meeting\\, important', 'DTSTART;TZID=Europe/Berlin:20270104T100000',
        'DTEND;TZID=Europe/Berlin:20270104T110000', 'LOCATION:Room 5', 'X-CUSTOM:keep me',
        'BEGIN:VALARM', 'ACTION:DISPLAY', 'TRIGGER:-PT15M', 'END:VALARM', 'END:VEVENT',
        'BEGIN:VEVENT', 'UID:a2', 'SUMMARY:Holiday', 'DTSTART;VALUE=DATE:20270105', 'END:VEVENT',
        'BEGIN:VEVENT', 'UID:a3', 'SUMMARY:UTC', 'DTSTART:20270106T120000Z', 'DURATION:PT90M', 'END:VEVENT',
        'BEGIN:VEVENT', 'UID:a4', 'SUMMARY:Floating', 'DTSTART:20270107T080000', 'END:VEVENT',
        'END:VCALENDAR', ''])
    cal = parse_ics(ics)
    check('calendar name', cal['name'] == 'Test')
    check('four events', len(cal['events']) == 4, len(cal['events']))
    a1, a2, a3, a4 = cal['events']
    check('summary unescaped', a1['summary'] == 'Meeting, important')
    if tz_ok:
        check('TZID time', a1['start'] == dt.datetime(2027, 1, 4, 9, 0, tzinfo=dt.timezone.utc), a1['start'])
    check('alarm 15 minutes', a1['alarm'] == 15)
    check('unknown property kept', 'X-CUSTOM:keep me' in a1['extra'])
    check('all-day defaults to one day', a2['allDay'] and a2['end'] == dt.date(2027, 1, 6))
    check('DURATION', a3['end'] - a3['start'] == dt.timedelta(minutes=90))
    check('floating time read as local', a4['start'].tzinfo is not None and
          a4['start'].replace(tzinfo=None) == dt.datetime(2027, 1, 7, 8, 0) or a4['start'].hour == 8)
    # write and read back
    text = write_ics([a1, a2, a3], 'Back')
    again = parse_ics(text)
    check('write/read keeps events', [e['summary'] for e in again['events']] == ['Meeting, important', 'Holiday',
                                                                                  'UTC'])
    check('write/read keeps time', again['events'][0]['start'] == a1['start'] and again['events'][0]['end'] == a1['end'])
    check('write/read keeps alarm and extra', again['events'][0]['alarm'] == 15 and
          'X-CUSTOM:keep me' in again['events'][0]['extra'])
    check('write/read keeps all-day', again['events'][1]['allDay'] and again['events'][1]['start'] == dt.date(2027, 1, 5))

    # recurrence: helper over UTC so the test doesn't depend on the machine's zone
    U = dt.timezone.utc

    def occ(rule, start, a, b, **kw):
        e = new_event()
        e.update({'uid': 'x', 'start': start, 'end': start + (dt.timedelta(hours=1) if isinstance(start, dt.datetime)
                                                              else DAY),
                  'allDay': not isinstance(start, dt.datetime), 'rrule': parse_rrule(rule) if rule else None})
        e.update(kw)
        aa = dt.datetime(*a, tzinfo=U)
        bb = dt.datetime(*b, tzinfo=U)
        return [s for s, _ in expand(e, aa, bb)]
    s0 = dt.datetime(2027, 1, 4, 9, tzinfo=U)      # a Monday
    r = occ('FREQ=DAILY;COUNT=3', s0, (2027, 1, 1), (2027, 2, 1))
    check('daily count 3', [x.day for x in r] == [4, 5, 6], r)
    r = occ('FREQ=DAILY;INTERVAL=2;UNTIL=20270111T090000Z', s0, (2027, 1, 1), (2027, 2, 1))
    check('daily interval 2 until (inclusive)', [x.day for x in r] == [4, 6, 8, 10], r)
    r = occ('FREQ=WEEKLY;BYDAY=MO,WE,FR;COUNT=5', s0, (2027, 1, 1), (2027, 2, 1))
    check('weekly MO,WE,FR count 5', [x.day for x in r] == [4, 6, 8, 11, 13], r)
    r = occ('FREQ=WEEKLY;INTERVAL=2;BYDAY=TU', s0, (2027, 1, 1), (2027, 2, 15))
    check('weekly every 2 weeks on Tuesday (DTSTART Monday counts first)', [x.day for x in r] == [4, 5, 19, 2],
          [x.date() for x in r])
    r = occ('FREQ=MONTHLY;BYDAY=2TU', s0, (2027, 1, 1), (2027, 5, 1))
    check('monthly second Tuesday', [(x.month, x.day) for x in r] == [(1, 4), (1, 12), (2, 9), (3, 9), (4, 13)],
          [x.date() for x in r])
    r = occ('FREQ=MONTHLY;BYDAY=-1FR', dt.datetime(2027, 1, 29, 9, tzinfo=U), (2027, 1, 1), (2027, 5, 1))
    check('monthly last Friday', [(x.month, x.day) for x in r] == [(1, 29), (2, 26), (3, 26), (4, 30)],
          [x.date() for x in r])
    r = occ('FREQ=MONTHLY', dt.datetime(2027, 1, 31, 9, tzinfo=U), (2027, 1, 1), (2027, 6, 1))
    check('monthly on the 31st skips short months', [(x.month, x.day) for x in r] == [(1, 31), (3, 31), (5, 31)],
          [x.date() for x in r])
    r = occ('FREQ=MONTHLY;BYMONTHDAY=-1', dt.datetime(2027, 1, 31, 9, tzinfo=U), (2027, 1, 1), (2027, 4, 1))
    check('monthly last day', [(x.month, x.day) for x in r] == [(1, 31), (2, 28), (3, 31)], [x.date() for x in r])
    r = occ('FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1', dt.datetime(2027, 1, 29, 9, tzinfo=U), (2027, 1, 1),
            (2027, 5, 1))
    check('monthly last weekday (BYSETPOS)', [(x.month, x.day) for x in r] == [(1, 29), (2, 26), (3, 31), (4, 30)],
          [x.date() for x in r])
    r = occ('FREQ=YEARLY', dt.date(2024, 2, 29), (2024, 1, 1), (2029, 1, 1))
    check('yearly on 29 February only in leap years', [x.year for x in r] == [2024, 2028], r)
    r = occ('FREQ=YEARLY;BYMONTH=11;BYDAY=4TH', dt.datetime(2026, 11, 26, 12, tzinfo=U), (2026, 1, 1), (2029, 1, 1))
    check('yearly fourth Thursday of November', [(x.year, x.day) for x in r] == [(2026, 26), (2027, 25), (2028, 23)],
          [x.date() for x in r])
    r = occ('FREQ=WEEKLY;BYDAY=MO', s0, (2027, 3, 1), (2027, 3, 16), exdates=[dt.datetime(2027, 3, 8, 9, tzinfo=U)])
    check('EXDATE removes an occurrence; skipping ahead finds March', [x.day for x in r] == [1, 15], r)
    r = occ('FREQ=DAILY', s0, (2030, 6, 1), (2030, 6, 3))
    check('a long-running daily rule jumps ahead', [x.day for x in r] == [1, 2], r)
    r = occ('FREQ=WEEKLY', dt.date(2027, 1, 4), (2027, 1, 10), (2027, 1, 20))
    check('weekly all-day', r == [dt.date(2027, 1, 11), dt.date(2027, 1, 18)], r)
    r = occ('FREQ=WEEKLY;UNTIL=20270118', dt.date(2027, 1, 4), (2027, 1, 1), (2027, 3, 1))
    check('all-day until a date (inclusive)', r == [dt.date(2027, 1, 4), dt.date(2027, 1, 11), dt.date(2027, 1, 18)], r)
    r = occ('', s0, (2027, 1, 4, 9, 30), (2027, 1, 5))
    check('a single event overlapping the range start is found', len(r) == 1)
    if tz_ok:
        b = get_zone('America/New_York')
        e = new_event()
        e.update({'uid': 'd', 'start': dt.datetime(2027, 3, 8, 9, tzinfo=b), 'end': dt.datetime(2027, 3, 8, 10, tzinfo=b),
                  'allDay': False, 'rrule': parse_rrule('FREQ=DAILY;COUNT=10')})
        got = [s for s, _ in expand(e, dt.datetime(2027, 3, 1, tzinfo=U), dt.datetime(2027, 4, 1, tzinfo=U))]
        check('daily across a DST change keeps 9:00 wall time', all(x.astimezone(b).hour == 9 for x in got) and
              len({x.astimezone(U).hour for x in got}) == 2, [x.astimezone(U).hour for x in got])

    # rule text and the edit fields
    check('rule text weekly', rule_text(parse_rrule('FREQ=WEEKLY;BYDAY=MO'), dt.date(2027, 1, 4)) == 'Every Monday')
    check('rule text weekdays', rule_text(parse_rrule('FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR'), dt.date(2027, 1, 4)) ==
          'Every weekday')
    check('rule text monthly nth', rule_text(parse_rrule('FREQ=MONTHLY;BYDAY=1MO'), dt.date(2027, 1, 4)) ==
          'Monthly on the first Monday')
    check('rule text count', rule_text(parse_rrule('FREQ=DAILY;COUNT=3'), dt.date(2027, 1, 4)) == 'Every day, 3 times')
    d = dt.date(2027, 1, 25)
    check('nth_of_month last Monday', nth_of_month(d) == (-1, 0))
    check('nth_of_month second Tuesday', nth_of_month(dt.date(2027, 1, 12)) == (2, 1))
    for fields, want in (({'freq': 'weekly', 'days': [0, 2]}, 'FREQ=WEEKLY;BYDAY=MO,WE'),
                         ({'freq': 'weekdays'}, 'FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR'),
                         ({'freq': 'monthly', 'monthly': 'nth'}, 'FREQ=MONTHLY;BYDAY=-1MO'),
                         ({'freq': 'yearly'}, 'FREQ=YEARLY;BYMONTH=1;BYMONTHDAY=25'),
                         ({'freq': 'daily', 'interval': 3, 'count': 4}, 'FREQ=DAILY;INTERVAL=3;COUNT=4')):
        got = format_rrule(fields_to_rule(fields, d))
        check('fields to rule %s' % want, got == want, got)
        back = rule_to_fields(parse_rrule(want), d)
        check('rule to fields %s' % want, back['freq'] == fields['freq'] and not back['other'], back)
    check('reminder texts', reminder_text(15) == '15 minutes before' and reminder_text(1080) == '18 hours before'
          and reminder_text(-1) == 'None' and reminder_text(10080) == '1 week before')

    # columns
    items = [{'top': 60, 'bottom': 120}, {'top': 90, 'bottom': 180}, {'top': 120, 'bottom': 150},
             {'top': 200, 'bottom': 230}]
    layout_columns(items)
    check('overlapping items get columns', [(i['col'], i['cols']) for i in items] == [(0, 2), (1, 2), (0, 2), (0, 1)],
          [(i['col'], i['cols']) for i in items])

    # the store (memory) and the store on disk
    now = time.time()
    st = sample_store(now)
    today = local_date(now)
    t0 = midnight(today)
    occs = st.occurrences(t0, t0 + 86400)
    titles = [o['title'] for o in occs]
    check('sample: today has the dentist and the overlapping pair', {'Dentist', 'Lunch with Ann', 'Project review'}
          <= set(titles), titles)
    check('sample: weekly football today', 'Football practice' in titles, titles)
    cols = st.day_columns(t0, 1)[0]
    pair = [o for o in cols['timed'] if o['title'] in ('Lunch with Ann', 'Project review')]
    check('sample: the pair side by side', sorted((o['col'], o['cols']) for o in pair) == [(0, 2), (1, 2)], pair)
    ag = st.agenda(t0, 14, t0)
    check('agenda starts today', ag and ag[0]['day'] == t0)
    check('agenda: the trip covers 3 days', sum(1 for d in ag for o in d['items'] if o['title'].startswith('Trip')) == 3,
          [(local_date(d['day']), [o['title'] for o in d['items']]) for d in ag])
    cells = st.month_cells(today.year, today.month, 1)
    check('month grid has 42 cells starting on Monday', len(cells) == 42 and local_date(cells[0]['day']).weekday() == 0)
    check('month grid marks today with events', any(c['day'] == t0 and c['count'] >= 3 for c in cells))
    up = st.upcoming(now)
    check('upcoming: sorted, at most 8, ends after now', len(up['events']) <= 8 and
          all(e['end'] > now for e in up['events']) and
          [e['start'] for e in up['events']] == sorted(e['start'] for e in up['events']), up)
    check('upcoming shape', set(up) == {'updated', 'events'} and all(
        set(e) == {'title', 'location', 'start', 'end', 'allDay', 'color'} for e in up['events']))
    res = st.search('foot', now)
    check('search finds one football row (the next one)', len(res) == 1 and res[0]['end'] >= now, res)
    # save, edit one occurrence, delete one, delete all
    f = {'calendar': 'calendar', 'title': 'Yoga', 'location': 'Gym', 'notes': '', 'allDay': False,
         'start': t0 + 7 * 3600, 'end': t0 + 8 * 3600, 'reminder': 15, 'rule': {'freq': 'daily'}}
    key = st.save_event(f)
    yoga = [o for o in st.occurrences(t0, t0 + 3 * 86400) if o['title'] == 'Yoga']
    check('new daily event: 3 occurrences in 3 days', len(yoga) == 3, yoga)
    second = yoga[1]['key']
    fields = st.event_fields(second, 'one')
    fields.update({'title': 'Yoga (late)', 'start': fields['start'] + 3600, 'end': fields['end'] + 3600})
    st.save_event(fields)
    after = [o for o in st.occurrences(t0, t0 + 3 * 86400) if o['title'].startswith('Yoga')]
    check('edit one occurrence: an override', [o['title'] for o in after] == ['Yoga', 'Yoga (late)', 'Yoga'] and
          after[1]['start'] == yoga[1]['start'] + 3600, [(o['title'], o['start']) for o in after])
    st.delete_event(after[2]['key'], 'one')
    after = [o for o in st.occurrences(t0, t0 + 3 * 86400) if o['title'].startswith('Yoga')]
    check('delete one occurrence: EXDATE', len(after) == 2, after)
    fs = st.event_fields(after[0]['key'], 'all')
    check('series fields: daily', fs['rule']['freq'] == 'daily' and fs['recurring'])
    st.delete_event(key, 'all')
    check('delete the series', not [o for o in st.occurrences(t0, t0 + 3 * 86400) if o['title'].startswith('Yoga')])
    # all-day event saved
    k2 = st.save_event({'calendar': 'calendar', 'title': 'Fair', 'allDay': True, 'start': t0, 'end': t0 + 86400,
                        'reminder': -1})
    o2 = [o for o in st.occurrences(t0, t0 + 86400) if o['title'] == 'Fair']
    check('all-day event saved', len(o2) == 1 and o2[0]['allDay'] and o2[0]['start'] == t0 and o2[0]['end'] == t0 + 86400,
          o2)
    del k2
    k3 = st.save_event({'calendar': 'calendar', 'title': 'Camp', 'allDay': True, 'start': t0, 'end': t0 + 86400,
                        'reminder': -1, 'rule': {'freq': 'daily', 'until': t0 + 2 * 86400}})
    camp = st.series_of(k3)
    o3 = [o for o in st.occurrences(t0, t0 + 10 * 86400) if o['title'] == 'Camp']
    check('all-day series: a DATE UNTIL, through that day', camp['rrule']['UNTIL'] ==
          local_date(t0 + 2 * 86400).strftime('%Y%m%d') and len(o3) == 3, (camp['rrule'], len(o3)))
    st.delete_event(k3, 'all')
    # reminders
    due = st.due_reminders(midnight(today) + 9 * 3600 - 20 * 60, set())
    check('dentist reminder due 30 minutes before', any(o['title'] == 'Dentist' for _, o in due), due)
    fired = {fk for fk, _ in due}
    check('a fired reminder is not due again', not [x for x in st.due_reminders(midnight(today) + 9 * 3600 - 19 * 60,
                                                                                fired) if x[1]['title'] == 'Dentist'])
    check('subscribed calendars are read-only',
          any(o['readOnly'] for o in st.occurrences(t0, t0 + 400 * 86400) if o['calendar'] == 'holidays'))
    # on disk
    import tempfile
    tmp = tempfile.mkdtemp(prefix='lumia-calendar-test-')
    try:
        ds = Store(tmp)
        k = ds.save_event({'calendar': 'calendar', 'title': 'Disk, test', 'allDay': False, 'start': t0 + 3600,
                           'end': t0 + 7200, 'reminder': 5, 'rule': {'freq': 'weekly', 'days': [today.weekday()]}})
        ds2 = Store(tmp)
        o = [x for x in ds2.occurrences(t0, t0 + 86400) if x['title'] == 'Disk, test']
        check('saved to .ics and read back', len(o) == 1 and o[0]['reminder'] == 5 and o[0]['repeat'].startswith('Every'),
              o)
        sub = ds2.add_calendar('Subscribed calendar', kind='subscribed', url='https://example.org/x.ics')
        n = ds2.set_subscription_text(sub['id'], ics)
        check('subscription stored', n == 4 and ds2.calendar(sub['id'])['name'] == 'Test')
        ds3 = Store(tmp)
        check('subscription read back', len(ds3.events[sub['id']]) == 4)
        check('changed_on_disk is quiet', not ds3.changed_on_disk())
        time.sleep(0.05)
        ds2.update_calendar('calendar', color=COLORS[3])
        os.utime(os.path.join(tmp, 'calendars.json'), (time.time() + 2, time.time() + 2))
        check('changed_on_disk sees another writer', ds3.reload_if_changed() and ds3.calendar('calendar')['color'] ==
              COLORS[3])
        check('write_upcoming writes', ds3.write_upcoming(t0 + 1800))
        with open(os.path.join(tmp, 'upcoming.json')) as fh:
            up = json.load(fh)
        check('upcoming.json shape', up['updated'] == t0 + 1800 and up['events'] and
              up['events'][0]['title'] == 'Disk, test', up)
        check('write_upcoming quiet when nothing changed', not ds3.write_upcoming(t0 + 1900))
        n = ds3.import_events(ics, 'calendar')
        check('import .ics into a local calendar', n == 4 and any(
            e['summary'] == 'Holiday' for e in Store(tmp).events['calendar']))
        check('the last local calendar stays', not ds3.remove_calendar('calendar'))
        check('a subscription can be removed', ds3.remove_calendar(sub['id']) and
              not os.path.exists(os.path.join(tmp, 'subscriptions', sub['id'] + '.ics')))
        del k
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
