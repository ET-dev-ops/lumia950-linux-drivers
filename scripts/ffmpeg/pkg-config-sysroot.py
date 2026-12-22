#!/usr/bin/env python3
"""A small pkg-config for cross-building FFmpeg against the read-only Manjaro image (WSL has no pkg-config, and
installing one would be a download). It reads the image's .pc files and answers the questions FFmpeg's configure
asks: --version, --exists [--print-errors] NAME [OP VERSION]..., --cflags, --libs, --modversion, --variable=NAME.

Search path: PKG_CONFIG_LIBDIR (colon-separated, e.g. /mnt/mnj/usr/lib/pkgconfig:/mnt/mnj/usr/share/pkgconfig).
-I and -L paths get PKG_CONFIG_SYSROOT_DIR in front, as pkg-config does; the system paths -I/usr/include and
-L/usr/lib are left out (the compiler's --sysroot finds them). --cflags follows Requires and Requires.private;
--libs follows Requires only (shared linking; --static adds Libs.private and Requires.private).
"""
import os, re, sys

LIBDIRS = [d for d in os.environ.get('PKG_CONFIG_LIBDIR', '').split(':') if d]
SYSROOT = os.environ.get('PKG_CONFIG_SYSROOT_DIR', '')
SYSTEM_I = {'/usr/include'}
SYSTEM_L = {'/usr/lib', '/lib'}


def find_pc(name):
    for d in LIBDIRS:
        p = os.path.join(d, name + '.pc')
        if os.path.isfile(p):
            return p
    return None


_cache = {}


def load(name):
    if name in _cache:
        return _cache[name]
    p = find_pc(name)
    if not p:
        _cache[name] = None
        return None
    var = {'pcfiledir': os.path.dirname(p)}
    fields = {}

    def subst(s):
        for _ in range(20):
            n = re.sub(r'\$\{(\w+)\}', lambda m: var.get(m.group(1), ''), s)
            if n == s:
                break
            s = n
        return s

    for raw in open(p, encoding='utf-8', errors='replace'):
        line = raw.split('#', 1)[0].strip()
        if not line:
            continue
        m = re.match(r'^([\w.]+)\s*=\s*(.*)$', line)
        if m and ':' not in m.group(1):
            var[m.group(1)] = subst(m.group(2).strip())
            continue
        m = re.match(r'^([\w.]+)\s*:\s*(.*)$', line)
        if m:
            fields[m.group(1).lower()] = subst(m.group(2).strip())
    pc = {'var': var, 'fields': fields}
    _cache[name] = pc
    return pc


def vercmp(a, b):
    """rpm-style version comparison: -1, 0, 1."""
    sa = re.findall(r'\d+|[A-Za-z]+', a)
    sb = re.findall(r'\d+|[A-Za-z]+', b)
    for x, y in zip(sa, sb):
        if x.isdigit() and y.isdigit():
            x, y = int(x), int(y)
        elif x.isdigit() != y.isdigit():
            return 1 if x.isdigit() else -1
        if x != y:
            return 1 if x > y else -1
    return (len(sa) > len(sb)) - (len(sa) < len(sb))


OPS = {'>=': lambda c: c >= 0, '<=': lambda c: c <= 0, '>': lambda c: c > 0, '<': lambda c: c < 0,
       '=': lambda c: c == 0, '==': lambda c: c == 0, '!=': lambda c: c != 0}


def parse_reqs(s):
    """'a >= 1, b c=2' -> [(name, op, ver), ...]"""
    toks = re.findall(r'[<>!=]=?|[^\s,<>!=]+', s or '')
    out, i = [], 0
    while i < len(toks):
        name = toks[i]
        if i + 2 < len(toks) and toks[i + 1] in OPS:
            out.append((name, toks[i + 1], toks[i + 2]))
            i += 3
        else:
            out.append((name, None, None))
            i += 1
    return out


def check(reqs, errors):
    ok = True
    for name, op, ver in reqs:
        pc = load(name)
        if not pc:
            errors.append("Package %s was not found in the pkg-config search path" % name)
            ok = False
            continue
        have = pc['fields'].get('version', '')
        if op and not OPS[op](vercmp(have, ver)):
            errors.append("Requested '%s %s %s' but version of %s is %s" % (name, op, ver, name, have))
            ok = False
    return ok


def collect(names, key, follow, seen, out, errors):
    for name in names:
        if name in seen:
            continue
        seen.add(name)
        pc = load(name)
        if not pc:
            errors.append("Package %s was not found in the pkg-config search path" % name)
            continue
        out.extend(pc['fields'].get(k, '').split() for k in key)
        sub = []
        for f in follow:
            sub += [r[0] for r in parse_reqs(pc['fields'].get(f, ''))]
        collect(sub, key, follow, seen, out, errors)


def fix_paths(flags):
    res = []
    for f in flags:
        if f.startswith('-I'):
            d = f[2:]
            if os.path.normpath(d) in SYSTEM_I:
                continue
            f = '-I' + SYSROOT + d if SYSROOT and d.startswith('/') and not d.startswith(SYSROOT) else f
        elif f.startswith('-L'):
            d = f[2:]
            if os.path.normpath(d) in SYSTEM_L:
                continue
            f = '-L' + SYSROOT + d if SYSROOT and d.startswith('/') and not d.startswith(SYSROOT) else f
        if f not in res or not (f.startswith('-I') or f.startswith('-L')):
            res.append(f)
    return res


def main(argv):
    mode, static, print_errors, variable = None, False, False, None
    want_cflags = want_libs = False
    args = []
    for a in argv:
        if a == '--cflags':
            want_cflags = True
        elif a == '--libs':
            want_libs = True
        elif a in ('--version', '--exists', '--modversion'):
            mode = a
        elif a == '--static':
            static = True
        elif a in ('--print-errors', '--short-errors', '--silence-errors'):
            print_errors = a != '--silence-errors'
        elif a.startswith('--variable='):
            variable = a.split('=', 1)[1]
        elif a.startswith('--'):
            pass
        else:
            args.append(a)
    if mode == '--version':
        print('0.29.2')
        return 0
    reqs = parse_reqs(' '.join(args))
    errors = []
    if not check(reqs, errors):
        if print_errors:
            sys.stderr.write('\n'.join(errors) + '\n')
        return 1
    names = [r[0] for r in reqs]
    if variable:
        print(' '.join(load(n)['var'].get(variable, '') for n in names))
        return 0
    if mode == '--modversion':
        for n in names:
            print(load(n)['fields'].get('version', ''))
        return 0
    if not (want_cflags or want_libs):
        return 0
    flags = []
    if want_cflags:
        out = []
        collect(names, ['cflags'], ['requires', 'requires.private'], set(), out, errors)
        flags += [f for l in out for f in l]
    if want_libs:
        out = []
        keys = ['libs', 'libs.private'] if static else ['libs']
        follow = ['requires', 'requires.private'] if static else ['requires']
        collect(names, keys, follow, set(), out, errors)
        flags += [f for l in out for f in l]
    if errors:
        if print_errors:
            sys.stderr.write('\n'.join(errors) + '\n')
        return 1
    print(' '.join(fix_paths(flags)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
