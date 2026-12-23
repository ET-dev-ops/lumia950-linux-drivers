#!/usr/bin/env python3
"""emoji-table.py: the emoji list of the on-screen keyboard (extras/keyboard/lumia-osk), made from Unicode's
emoji-test.txt.

Usage: emoji-table.py EMOJI-TEST.TXT OUT.TXT

OUT.TXT has a line "@Group" per group, then one line per emoji in Unicode's order: the emoji, then its skin-tone forms,
separated by spaces. Only fully-qualified emoji are kept. A skin-tone form is one that has a single tone (one tone for
every person in it). Forms that mix two tones are left out: the strip offers one tone per emoji. The Component group
(tones and hair parts on their own) is left out too.

scripts/build-firstboot.sh runs this on emoji-test.txt from Ubuntu's unicode-data package
(/usr/share/unicode/emoji/emoji-test.txt), which is cached in WSL's /root/lumia-cache/emoji. Unicode's data files are
free to use and redistribute (https://www.unicode.org/license.txt); the notice goes into the output.
"""
import re
import sys

TONE = re.compile(r'(medium-light|medium-dark|medium|light|dark) skin tone')
LINE = re.compile(r'^([0-9A-F]+(?: [0-9A-F]+)*)\s*;\s*fully-qualified\s*#\s*\S+\s+E\d+\.\d+\s+(.*)$')


def build(lines):
    """(version, [(group, [[emoji, tone forms...]]])]) from the lines of emoji-test.txt."""
    version, groups, by_name, group = '?', [], {}, None
    for line in lines:
        line = line.rstrip('\n')
        if line.startswith('# Version:'):
            version = line.split(':', 1)[1].strip()
        elif line.startswith('# group:'):
            group = line.split(':', 1)[1].strip()
            if group != 'Component':
                groups.append((group, []))
        if not line or line.startswith('#') or group in (None, 'Component'):
            continue
        m = LINE.match(line)
        if not m:
            continue
        emoji = ''.join(chr(int(c, 16)) for c in m.group(1).split())   # from the code points, not the comment
        name = m.group(2).strip()
        tones = TONE.findall(name)
        if len(tones) == 1:
            t = TONE.search(name)
            base = (name[:t.start()] + name[t.end():]).replace(': , ', ': ').replace(', , ', ', ').rstrip(' ,:')
            if base in by_name:
                by_name[base].append(emoji)
                continue
        if tones:
            continue
        entry = by_name[name] = [emoji]
        groups[-1][1].append(entry)
    return version, groups


def main(argv):
    if len(argv) != 3:
        sys.stderr.write(__doc__)
        return 2
    with open(argv[1], encoding='utf-8') as f:
        version, groups = build(f)
    n = sum(len(ents) for _, ents in groups)
    forms = sum(len(e) - 1 for _, ents in groups for e in ents)
    if n < 1000:
        sys.stderr.write('emoji-table: only %d emoji read from %s: not an emoji-test.txt?\n' % (n, argv[1]))
        return 1
    with open(argv[2], 'w', encoding='utf-8', newline='\n') as out:
        out.write('# lumia-osk emoji list, made by extras/tools/emoji-table.py from Unicode emoji-test.txt %s\n'
                  '# (https://www.unicode.org/Public/emoji/). Unicode data (c) Unicode, Inc., under the Unicode\n'
                  '# License: https://www.unicode.org/license.txt\n' % version)
        for g, ents in groups:
            out.write('@%s\n' % g)
            for e in ents:
                out.write(' '.join(e) + '\n')
    print('emoji-table: Emoji %s: %d emoji in %d groups, %d skin-tone forms -> %s'
          % (version, n, len(groups), forms, argv[2]))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
