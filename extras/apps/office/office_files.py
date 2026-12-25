"""office_files: read and save Word, Excel and PowerPoint files (Office Open XML, ECMA-376) with Python's standard
library only, for lumia-office (extras/apps/office; our own code). No Qt here: lumia-office turns these models into
what its pages show, and back.

What is kept, and how saving works:
- A file that was opened is saved by rewriting only the parts that change (word/document.xml, the sheets' cell
  data, the slides' text); every other part of the package (styles, pictures, charts, comments) is copied as it
  was. Each changed part keeps its root element's start tag as written, with all its namespace declarations, so
  mc:Ignorable stays valid; its children are written with the file's own prefixes.
- Word: paragraphs (style, alignment, bullets and numbering, runs with bold, italic, underline, size, colour,
  font). A paragraph with a picture, a footnote mark or the like, and any table, is kept as it was (a "kept" block:
  its text is shown, but it is written back from the original XML). Run formatting is written as the difference
  from the paragraph style, so a heading keeps its style.
- Excel: values and formulas of every cell (shared formulas expanded), cell styles kept, dates shown as dates;
  formulas are worked out here (formula_eval) and the file asks Excel to work them out again on opening
  (fullCalcOnLoad; calcChain.xml goes). Strings are written inline. Sheets can be added and renamed.
- PowerPoint: the slides' text boxes and placeholders (position from the slide, its layout or master), their
  paragraphs (level, alignment, bold, italic, size, colour), pictures and the background colour; text can be
  changed, slides added (with the "Title and Content" layout), removed and moved.
- New files are small complete packages of our own.
"""

import copy
import datetime
import io
import math
import os
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile

# ---------------------------------------------------------------- packages

NS_REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
NS_CT = 'http://schemas.openxmlformats.org/package/2006/content-types'
NS_R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
NS_W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS_S = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
NS_P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
NS_A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
NS_XML = 'http://www.w3.org/XML/1998/namespace'
RT = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/'


def q(ns, tag):
    return '{%s}%s' % (ns, tag)


class Package:
    """The parts of an Open XML package (a zip): read, change, write back in their order."""

    def __init__(self, path=None):
        self.parts = {}             # name (no leading /) -> bytes
        self.order = []
        if path:
            with zipfile.ZipFile(path) as z:
                for info in z.infolist():
                    if info.is_dir():
                        continue
                    self.parts[info.filename] = z.read(info.filename)
                    self.order.append(info.filename)

    def get(self, name):
        return self.parts.get(name)

    def put(self, name, data):
        if isinstance(data, str):
            data = data.encode('utf-8')
        if name not in self.parts:
            self.order.append(name)
        self.parts[name] = data

    def remove(self, name):
        self.parts.pop(name, None)
        if name in self.order:
            self.order.remove(name)

    def save(self, path):
        """Written next to PATH first, then moved over it: a failed save leaves the old file."""
        tmp = path + '.saving'
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as z:
            names = ['[Content_Types].xml'] + [n for n in self.order if n != '[Content_Types].xml']
            for n in names:
                if n in self.parts:
                    z.writestr(n, self.parts[n])
        os.replace(tmp, path)

    # relationships
    @staticmethod
    def rels_name(part):
        d, f = posixpath.split(part)
        return posixpath.join(d, '_rels', f + '.rels')

    def rels(self, part):
        """{rId: (type, target part name)} of PART ('' for the package)."""
        data = self.get(self.rels_name(part) if part else '_rels/.rels')
        out = {}
        if not data:
            return out
        base = posixpath.dirname(part)
        for r in ET.fromstring(data):
            if r.get('TargetMode') == 'External':
                continue
            t = r.get('Target', '')
            name = t.lstrip('/') if t.startswith('/') else posixpath.normpath(posixpath.join(base, t))
            out[r.get('Id')] = (r.get('Type', ''), name)
        return out

    def main_part(self, default):
        for typ, name in self.rels('').values():
            if typ.endswith('/officeDocument'):
                return name
        return default

    def add_rel(self, part, typ, target_part):
        """A new relationship of PART to TARGET_PART; returns its id."""
        rn = self.rels_name(part)
        data = self.get(rn) or ('<Relationships xmlns="%s"/>' % NS_REL).encode()
        ids = set(re.findall(rb'Id="([^"]+)"', data))
        n = 1
        while ('rId%d' % n).encode() in ids:
            n += 1
        rid = 'rId%d' % n
        target = posixpath.relpath(target_part, posixpath.dirname(part) or '.')
        el = '<Relationship Id="%s" Type="%s" Target="%s"/>' % (rid, RT + typ, target)
        data = re.sub(rb'</Relationships>\s*$', el.encode() + b'</Relationships>', data) \
            if b'</Relationships>' in data else re.sub(rb'/>\s*$', b'>' + el.encode() + b'</Relationships>', data)
        self.put(rn, data)
        return rid

    def remove_rel(self, part, rid=None, target_part=None):
        rn = self.rels_name(part)
        data = self.get(rn)
        if not data:
            return
        base = posixpath.dirname(part)

        def keep(m):
            el = m.group(0)
            i = re.search(rb'Id="([^"]+)"', el)
            t = re.search(rb'Target="([^"]+)"', el)
            if rid and i and i.group(1).decode() == rid:
                return b''
            if target_part and t and posixpath.normpath(posixpath.join(base, t.group(1).decode())) == target_part:
                return b''
            return el
        self.put(rn, re.sub(rb'<Relationship\b[^>]*/>', keep, data))

    def set_override(self, part, content_type):
        ct = self.get('[Content_Types].xml')
        pn = ('/' + part).encode()
        ct = re.sub(rb'<Override\b[^>]*PartName="' + re.escape(pn) + rb'"[^>]*/>', b'', ct)
        if content_type:
            el = '<Override PartName="/%s" ContentType="%s"/>' % (part, content_type)
            ct = ct.replace(b'</Types>', el.encode() + b'</Types>')
        self.put('[Content_Types].xml', ct)


def xml_prefixes(data):
    """The namespace prefixes a part declares: [(prefix, uri)]."""
    out = []
    for ev, (prefix, uri) in ET.iterparse(io.BytesIO(data), events=('start-ns',)):
        out.append((prefix, uri))
    return out


def use_prefixes(data):
    """Register PART's own prefixes for writing; returns its default namespace (or None)."""
    default = None
    for prefix, uri in xml_prefixes(data):
        if not prefix:
            default = default or uri
            continue
        try:
            ET.register_namespace(prefix, uri)
        except ValueError:
            pass
    return default


def splice_root(original, root):
    """ROOT's children written inside ORIGINAL's own root start tag (and its prolog): bytes."""
    default = use_prefixes(original)
    text = original.decode('utf-8')
    m = re.match(r'(\s*(?:<\?[^>]*\?>\s*)?(?:<!--.*?-->\s*)*<([\w.:-]+)\b[^>]*?)(/?)>', text, re.S)
    if not m:
        raise ValueError('no root element')
    head, name = m.group(1), m.group(2)
    out = [head, '>']
    if default:
        # ElementTree's default_namespace refuses attributes without a namespace (r="A1"), so the default
        # namespace is written with a stand-in prefix, then the prefix and its declaration are taken out again:
        # the root start tag kept above declares it.
        ET.register_namespace('dflt0', default)
    for child in root:
        out.append(ET.tostring(child, encoding='unicode'))
    body = ''.join(out[2:])
    if default:
        body = body.replace(' xmlns:dflt0="%s"' % xml_attr(default), '')
        body = body.replace('<dflt0:', '<').replace('</dflt0:', '</')
    return (''.join(out[:2]) + body + '</%s>' % name).encode('utf-8')


def set_ordered(parent, el, order):
    """Put EL in PARENT where ORDER (tag names, in schema order) says, replacing one of the same tag."""
    for old in parent.findall(el.tag):
        parent.remove(old)
    try:
        rank = order.index(el.tag)
    except ValueError:
        parent.append(el)
        return el
    for i, child in enumerate(list(parent)):
        if child.tag in order and order.index(child.tag) > rank:
            parent.insert(i, el)
            return el
    parent.append(el)
    return el


def remove_all(parent, tag):
    for old in parent.findall(tag):
        parent.remove(old)


def find_path(path, exts):
    return os.path.splitext(path)[1].lower() in exts


# ---------------------------------------------------------------- Word

def w(tag):
    return q(NS_W, tag)


PPR_ORDER = [w(t) for t in ('pStyle', 'keepNext', 'keepLines', 'pageBreakBefore', 'framePr', 'widowControl', 'numPr',
                            'suppressLineNumbers', 'pBdr', 'shd', 'tabs', 'suppressAutoHyphens', 'kinsoku',
                            'wordWrap', 'overflowPunct', 'topLinePunct', 'autoSpaceDE', 'autoSpaceDN', 'bidi',
                            'adjustRightInd', 'snapToGrid', 'spacing', 'ind', 'contextualSpacing', 'mirrorIndents',
                            'suppressOverlap', 'jc', 'textDirection', 'textAlignment', 'textboxTightWrap',
                            'outlineLvl', 'divId', 'cnfStyle', 'rPr', 'sectPr', 'pPrChange')]
KEEP_IN_RUN = {w('drawing'), w('pict'), w('object'), w('footnoteReference'), w('endnoteReference'),
               q('http://schemas.openxmlformats.org/markup-compatibility/2006', 'AlternateContent'),
               w('fldChar'), w('instrText')}
JC_IN = {'left': 'left', 'start': 'left', 'center': 'center', 'right': 'right', 'end': 'right', 'both': 'justify',
         'distribute': 'justify'}
JC_OUT = {'left': None, 'center': 'center', 'right': 'right', 'justify': 'both'}
HEADING_SIZES = {0: 22, 1: 32, 2: 26, 3: 24, 4: 22, 5: 22, 6: 22}   # half-points, our new files' styles


def on(el, attr=None):
    """A toggle property (w:b, w:i) is on unless w:val says false."""
    if el is None:
        return False
    v = el.get(w(attr or 'val'))
    return v not in ('0', 'false', 'off')


class WordStyles:
    """The paragraph styles of styles.xml: heading level, and the run formatting each gives (with basedOn)."""

    def __init__(self, data):
        self.styles = {}
        self.default_run = {'b': False, 'i': False, 'u': False, 'size': 22, 'color': None, 'font': None}
        self.default_para = None
        if not data:
            return
        root = ET.fromstring(data)
        dd = root.find(w('docDefaults'))
        if dd is not None:
            rpr = dd.find('%s/%s' % (w('rPrDefault'), w('rPr')))
            self.default_run.update(run_props(rpr, {}))
        for st in root.findall(w('style')):
            if st.get(w('type')) not in ('paragraph', None):
                continue
            sid = st.get(w('styleId'))
            name = st.find(w('name'))
            based = st.find(w('basedOn'))
            ppr = st.find(w('pPr'))
            outline = ppr.find(w('outlineLvl')) if ppr is not None else None
            self.styles[sid] = {'name': (name.get(w('val')) if name is not None else sid) or sid,
                                'based': based.get(w('val')) if based is not None else None,
                                'rpr': run_props(st.find(w('rPr')), {}),
                                'outline': int(outline.get(w('val'), 9)) if outline is not None else None}
            if st.get(w('default')) in ('1', 'true'):
                self.default_para = sid

    def heading(self, sid):
        """1-6 for heading styles (by name, or outline level), 0 otherwise; 'title' counts as 0."""
        seen = set()
        while sid and sid in self.styles and sid not in seen:
            seen.add(sid)
            st = self.styles[sid]
            m = re.match(r'heading\s*(\d)$', st['name'].strip(), re.I)
            if m:
                return int(m.group(1))
            sid = st['based']
        m = re.match(r'heading\s*(\d)$', sid or '', re.I)
        return int(m.group(1)) if m else 0

    def run(self, sid):
        """The run formatting paragraph style SID gives its text."""
        chain = []
        seen = set()
        s = sid or self.default_para
        while s and s in self.styles and s not in seen:
            seen.add(s)
            chain.append(self.styles[s]['rpr'])
            s = self.styles[s]['based']
        out = dict(self.default_run)
        for rpr in reversed(chain):
            out.update(rpr)
        if sid and sid not in self.styles:          # a heading id this file doesn't define (our own new ones)
            lv = self.heading(sid)
            if lv:
                out.update({'b': True, 'size': HEADING_SIZES.get(lv, 22)})
        return out

    def heading_id(self, level):
        for sid, st in self.styles.items():
            if re.match(r'heading\s*%d$' % level, st['name'].strip(), re.I):
                return sid
        return 'Heading%d' % level


def run_props(rpr, base):
    """{b, i, u, size (half-points), color (RRGGBB), font} that RPR sets."""
    out = {}
    if rpr is None:
        return out
    for k in ('b', 'i'):
        el = rpr.find(w(k))
        if el is not None:
            out[k] = on(el)
    u = rpr.find(w('u'))
    if u is not None:
        out['u'] = u.get(w('val'), 'single') not in ('none', '0', 'false')
    sz = rpr.find(w('sz'))
    if sz is not None and (sz.get(w('val')) or '').isdigit():
        out['size'] = int(sz.get(w('val')))
    c = rpr.find(w('color'))
    if c is not None and re.fullmatch(r'[0-9A-Fa-f]{6}', c.get(w('val'), '')):
        out['color'] = c.get(w('val')).upper()
    f = rpr.find(w('rFonts'))
    if f is not None and (f.get(w('ascii')) or f.get(w('hAnsi'))):
        out['font'] = f.get(w('ascii')) or f.get(w('hAnsi'))
    return out


class WordDoc:
    """A Word document: blocks, each a paragraph {'kind': 'p', 'style', 'heading', 'align', 'list', 'level',
    'numId', 'ppr' (its own pPr, kept), 'runs': [{'text', 'b', 'i', 'u', 'size', 'color', 'font'}]} or a kept
    one {'kind': 'kept', 'text', 'what', 'xml'}."""

    def __init__(self, path=None):
        self.path = path
        self.pkg = Package(path) if path else new_docx_package()
        self.main = self.pkg.main_part('word/document.xml')
        rels = self.pkg.rels(self.main)
        self.styles_part = next((n for t, n in rels.values() if t.endswith('/styles')), None)
        self.numbering_part = next((n for t, n in rels.values() if t.endswith('/numbering')), None)
        self.styles = WordStyles(self.pkg.get(self.styles_part) if self.styles_part else None)
        self.list_kinds = self._list_kinds()
        self.root = ET.fromstring(self.pkg.get(self.main))
        self.body = self.root.find(w('body'))
        self.blocks = []
        self.sect = None
        for el in list(self.body):
            if el.tag == w('p'):
                self.blocks.append(self._para(el))
            elif el.tag == w('sectPr'):
                self.sect = el
            elif el.tag in (w('bookmarkStart'), w('bookmarkEnd'), w('proofErr')):
                continue
            else:
                what = {'tbl': 'Table', 'sdt': 'Content control'}.get(el.tag.split('}')[-1], 'Kept')
                self.blocks.append({'kind': 'kept', 'what': what, 'xml': el,
                                    'text': kept_text(el)})

    def _list_kinds(self):
        """numId -> 'bullet' or 'number' (its first level's numFmt)."""
        out = {}
        data = self.pkg.get(self.numbering_part) if self.numbering_part else None
        if not data:
            return out
        root = ET.fromstring(data)
        abstract = {}
        for an in root.findall(w('abstractNum')):
            lvl = an.find(w('lvl'))
            fmt = lvl.find(w('numFmt')) if lvl is not None else None
            abstract[an.get(w('abstractNumId'))] = 'bullet' if (fmt is not None and fmt.get(w('val')) == 'bullet') \
                else 'number'
        for n in root.findall(w('num')):
            a = n.find(w('abstractNumId'))
            if a is not None:
                out[n.get(w('numId'))] = abstract.get(a.get(w('val')), 'number')
        return out

    def _para(self, p):
        ppr = p.find(w('pPr'))
        style = None
        align = 'left'
        lst, level, num_id = '', 0, None
        if ppr is not None:
            ps = ppr.find(w('pStyle'))
            style = ps.get(w('val')) if ps is not None else None
            jc = ppr.find(w('jc'))
            if jc is not None:
                align = JC_IN.get(jc.get(w('val')), 'left')
            np_ = ppr.find(w('numPr'))
            if np_ is not None:
                ni, il = np_.find(w('numId')), np_.find(w('ilvl'))
                num_id = ni.get(w('val')) if ni is not None else None
                if num_id and num_id != '0':
                    lst = self.list_kinds.get(num_id, 'number')
                    level = int(il.get(w('val'), 0)) if il is not None else 0
        runs = []
        keep = []

        def walk(el):
            for c in el:
                t = c.tag
                if t == w('r'):
                    if any(x.tag in KEEP_IN_RUN for x in c):
                        keep.append(next(x.tag for x in c if x.tag in KEEP_IN_RUN).split('}')[-1])
                    props = run_props(c.find(w('rPr')), {})
                    for x in c:
                        if x.tag == w('t'):
                            add(x.text or '', props)
                        elif x.tag == w('tab'):
                            add('\t', props)
                        elif x.tag in (w('br'), w('cr')):
                            add('\n', props)
                        elif x.tag == w('noBreakHyphen'):
                            add('\u2011', props)
                elif t in (w('hyperlink'), w('ins'), w('smartTag'), w('fldSimple'), w('customXml'), w('dir'),
                           w('bdo')):
                    walk(c)
                elif t == w('sdt'):
                    sc = c.find(w('sdtContent'))
                    if sc is not None:
                        walk(sc)
                elif t in (w('del'), w('moveFrom')):
                    continue
                elif t.split('}')[0] == '{' + 'http://schemas.openxmlformats.org/officeDocument/2006/math':
                    keep.append('equation')
                elif t in KEEP_IN_RUN:
                    keep.append(t.split('}')[-1])

        def add(text, props):
            if runs and {k: v for k, v in runs[-1].items() if k != 'text'} == props_full(props):
                runs[-1]['text'] += text
            else:
                r = props_full(props)
                r['text'] = text
                runs.append(r)

        def props_full(props):
            base = self.styles.run(style)
            return {k: props.get(k, base[k]) for k in ('b', 'i', 'u', 'size', 'color', 'font')}

        walk(p)
        text = ''.join(r['text'] for r in runs)
        if keep:
            what = {'drawing': 'Picture', 'pict': 'Picture', 'object': 'Object', 'AlternateContent': 'Picture',
                    'footnoteReference': 'Footnote', 'endnoteReference': 'Endnote', 'equation': 'Equation',
                    'fldChar': 'Field', 'instrText': 'Field'}.get(keep[0], 'Kept')
            return {'kind': 'kept', 'what': what, 'xml': p, 'text': text}
        return {'kind': 'p', 'style': style, 'heading': self.styles.heading(style), 'align': align, 'list': lst,
                'level': level, 'numId': num_id, 'ppr': ppr, 'runs': runs}

    # ---- writing
    def save(self, path=None):
        path = path or self.path
        ids = self._our_lists() if any(b['kind'] == 'p' and b['list'] and
                                       (not b.get('numId') or self.list_kinds.get(b['numId']) != b['list'])
                                       for b in self.blocks) else {}
        body = ET.Element(w('body'))
        for b in self.blocks:
            body.append(b['xml'] if b['kind'] == 'kept' else self._para_xml(b, ids))
        if self.sect is not None:
            body.append(self.sect)
        root = ET.Element(self.root.tag)
        for c in self.root:
            root.append(body if c.tag == w('body') else c)
        self.pkg.put(self.main, splice_root(self.pkg.get(self.main), root))
        self.pkg.save(path)
        self.path = path

    def _para_xml(self, b, list_ids):
        p = ET.Element(w('p'))
        ppr = copy.deepcopy(b['ppr']) if b.get('ppr') is not None else ET.Element(w('pPr'))
        style = b.get('style')
        if b.get('heading'):
            if self.styles.heading(style) != b['heading']:
                style = self.styles.heading_id(b['heading'])
        elif self.styles.heading(style):
            style = None
        remove_all(ppr, w('pStyle'))
        if style:
            set_ordered(ppr, ET.Element(w('pStyle'), {w('val'): style}), PPR_ORDER)
        remove_all(ppr, w('numPr'))
        if b.get('list'):
            num_id = b['numId'] if b.get('numId') and self.list_kinds.get(b['numId']) == b['list'] \
                else list_ids[b['list']]
            np_ = ET.Element(w('numPr'))
            ET.SubElement(np_, w('ilvl'), {w('val'): str(max(0, min(8, b.get('level', 0))))})
            ET.SubElement(np_, w('numId'), {w('val'): str(num_id)})
            set_ordered(ppr, np_, PPR_ORDER)
            if b.get('numId') is None and not b.get('ppr'):
                pass
        remove_all(ppr, w('jc'))
        jc = JC_OUT.get(b.get('align', 'left'))
        if jc:
            set_ordered(ppr, ET.Element(w('jc'), {w('val'): jc}), PPR_ORDER)
        if len(ppr):
            p.append(ppr)
        base = self.styles.run(style)
        for r in b['runs']:
            if not r['text']:
                continue
            run = ET.SubElement(p, w('r'))
            rpr = ET.Element(w('rPr'))
            if r.get('font') and r['font'] != base['font']:
                ET.SubElement(rpr, w('rFonts'), {w('ascii'): r['font'], w('hAnsi'): r['font'],
                                                 w('cs'): r['font']})
            for k in ('b', 'i'):
                if bool(r.get(k)) != bool(base[k]):
                    ET.SubElement(rpr, w(k), {} if r.get(k) else {w('val'): '0'})
            if (r.get('color') or None) != (base['color'] or None):
                ET.SubElement(rpr, w('color'), {w('val'): r.get('color') or 'auto'})
            if r.get('size') and r['size'] != base['size']:
                ET.SubElement(rpr, w('sz'), {w('val'): str(int(r['size']))})
                ET.SubElement(rpr, w('szCs'), {w('val'): str(int(r['size']))})
            if bool(r.get('u')) != bool(base['u']):
                ET.SubElement(rpr, w('u'), {w('val'): 'single' if r.get('u') else 'none'})
            if len(rpr):
                run.append(rpr)
            parts = re.split(r'(\t|\n|\u2028)', r['text'])
            for part in parts:
                if part == '\t':
                    ET.SubElement(run, w('tab'))
                elif part in ('\n', '\u2028'):
                    ET.SubElement(run, w('br'))
                elif part:
                    t = ET.SubElement(run, w('t'))
                    t.text = part
                    t.set(q(NS_XML, 'space'), 'preserve')
        return p

    def _our_lists(self):
        """numIds of a bullet list and a numbered list of our own, added to numbering.xml (made if missing)."""
        if not self.numbering_part:
            self.numbering_part = posixpath.join(posixpath.dirname(self.main), 'numbering.xml')
            self.pkg.put(self.numbering_part, '<w:numbering xmlns:w="%s"/>' % NS_W)
            self.pkg.add_rel(self.main, 'numbering', self.numbering_part)
            self.pkg.set_override(self.numbering_part,
                                  'application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml')
        data = self.pkg.get(self.numbering_part)
        root = ET.fromstring(data)
        abstracts = root.findall(w('abstractNum'))
        nums = root.findall(w('num'))
        rest = [c for c in root if c.tag not in (w('abstractNum'), w('num'))]
        next_a = max([int(a.get(w('abstractNumId'), 0)) for a in abstracts] + [-1]) + 1
        next_n = max([int(n.get(w('numId'), 0)) for n in nums] + [0]) + 1
        out = {}
        for kind in ('bullet', 'number'):
            an = ET.Element(w('abstractNum'), {w('abstractNumId'): str(next_a)})
            ET.SubElement(an, w('multiLevelType'), {w('val'): 'hybridMultilevel'})
            for lv in range(9):
                lvl = ET.SubElement(an, w('lvl'), {w('ilvl'): str(lv)})
                ET.SubElement(lvl, w('start'), {w('val'): '1'})
                if kind == 'bullet':
                    ET.SubElement(lvl, w('numFmt'), {w('val'): 'bullet'})
                    ET.SubElement(lvl, w('lvlText'), {w('val'): '\u2022\u25e6\u25aa'[lv % 3]})
                else:
                    ET.SubElement(lvl, w('numFmt'), {w('val'): ('decimal', 'lowerLetter', 'lowerRoman')[lv % 3]})
                    ET.SubElement(lvl, w('lvlText'), {w('val'): '%%%d.' % (lv + 1)})
                ET.SubElement(lvl, w('lvlJc'), {w('val'): 'left'})
                ppr = ET.SubElement(lvl, w('pPr'))
                ET.SubElement(ppr, w('ind'), {w('left'): str(720 * (lv + 1)), w('hanging'): '360'})
            abstracts.append(an)
            num = ET.Element(w('num'), {w('numId'): str(next_n)})
            ET.SubElement(num, w('abstractNumId'), {w('val'): str(next_a)})
            nums.append(num)
            out[kind] = str(next_n)
            self.list_kinds[str(next_n)] = kind
            next_a += 1
            next_n += 1
        new = ET.Element(root.tag)
        for c in abstracts + nums + rest:
            new.append(c)
        self.pkg.put(self.numbering_part, splice_root(data, new))
        return out

    def plain_text(self):
        return '\n'.join(b['text'] if b['kind'] == 'kept' else ''.join(r['text'] for r in b['runs'])
                         for b in self.blocks)


def kept_text(el):
    return ' '.join(t.text or '' for t in el.iter(w('t'))).strip()


def new_docx_package():
    pkg = Package()
    pkg.put('[Content_Types].xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Types xmlns="%s">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.'
            'wordprocessingml.document.main+xml"/>'
            '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.'
            'wordprocessingml.styles+xml"/></Types>' % NS_CT)
    pkg.put('_rels/.rels',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="%s">'
            '<Relationship Id="rId1" Type="%sofficeDocument" Target="word/document.xml"/></Relationships>'
            % (NS_REL, RT))
    pkg.put('word/_rels/document.xml.rels',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="%s">'
            '<Relationship Id="rId1" Type="%sstyles" Target="styles.xml"/></Relationships>' % (NS_REL, RT))
    pkg.put('word/document.xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:document xmlns:w="%s" xmlns:r="%s">'
            '<w:body><w:p/><w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" '
            'w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr></w:body>'
            '</w:document>' % (NS_W, NS_R))

    def style(sid, name, size, extra_ppr='', extra_rpr='', based='Normal'):
        return ('<w:style w:type="paragraph" w:styleId="%s"><w:name w:val="%s"/><w:basedOn w:val="%s"/>'
                '<w:next w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/>%s</w:pPr><w:rPr>%s<w:sz w:val="%d"/>'
                '<w:szCs w:val="%d"/></w:rPr></w:style>' % (sid, name, based, extra_ppr, extra_rpr, size, size))
    pkg.put('word/styles.xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:styles xmlns:w="%s">'
            '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'
            '<w:sz w:val="22"/><w:szCs w:val="22"/><w:lang w:val="en-US"/></w:rPr></w:rPrDefault>'
            '<w:pPrDefault><w:pPr><w:spacing w:after="160" w:line="259" w:lineRule="auto"/></w:pPr></w:pPrDefault>'
            '</w:docDefaults>'
            '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/>'
            '</w:style>'
            '<w:style w:type="character" w:default="1" w:styleId="DefaultParagraphFont">'
            '<w:name w:val="Default Paragraph Font"/><w:uiPriority w:val="1"/><w:semiHidden/><w:unhideWhenUsed/>'
            '</w:style>'
            '%s%s%s%s</w:styles>'
            % (NS_W,
               style('Title', 'Title', 56, '<w:spacing w:after="0"/>', ''),
               style('Heading1', 'heading 1', 32, '<w:spacing w:before="240" w:after="0"/><w:outlineLvl w:val="0"/>',
                     '<w:color w:val="2F5496"/>'),
               style('Heading2', 'heading 2', 26, '<w:spacing w:before="40" w:after="0"/><w:outlineLvl w:val="1"/>',
                     '<w:color w:val="2F5496"/>'),
               style('Heading3', 'heading 3', 24, '<w:spacing w:before="40" w:after="0"/><w:outlineLvl w:val="2"/>',
                     '<w:color w:val="1F3763"/>')))
    return pkg


# ---------------------------------------------------------------- Excel: cells and formulas

def col_name(c):
    """0 -> A, 25 -> Z, 26 -> AA."""
    s = ''
    c += 1
    while c:
        c, r = divmod(c - 1, 26)
        s = chr(65 + r) + s
    return s


def col_index(name):
    n = 0
    for ch in name.upper():
        n = n * 26 + ord(ch) - 64
    return n - 1


def cell_name(r, c):
    return '%s%d' % (col_name(c), r + 1)


def parse_cell(ref):
    m = re.fullmatch(r'\$?([A-Za-z]{1,3})\$?(\d+)', ref)
    if not m:
        return None
    return int(m.group(2)) - 1, col_index(m.group(1))


class XLError(str):
    """An Excel error value (#DIV/0!, #VALUE!, ...)."""


DIV0, VALUE, NAME, REF, NA, NUM = (XLError(x) for x in ('#DIV/0!', '#VALUE!', '#NAME?', '#REF!', '#N/A', '#NUM!'))
ERRORS = {str(e): e for e in (DIV0, VALUE, NAME, REF, NA, NUM, XLError('#NULL!'))}

TOKEN = re.compile(r'''
    (?P<ws>\s+)
  | (?P<str>"(?:[^"]|"")*")
  | (?P<err>\#(?:DIV/0!|VALUE!|NAME\?|REF!|N/A|NUM!|NULL!))
  | (?P<func>[A-Za-z_][\w.]*(?=\())
  | (?P<ref>(?:(?:'[^']+'|[A-Za-z_][\w.]*)!)?\$?[A-Za-z]{1,3}\$?\d+(?::\$?[A-Za-z]{1,3}\$?\d+)?(?![\w(]))
  | (?P<num>(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)
  | (?P<bool>(?:TRUE|FALSE)(?![\w(]))
  | (?P<name>[A-Za-z_][\w.]*)
  | (?P<op><>|<=|>=|[-+*/^&=<>%(),:;])
''', re.X | re.I)


def tokenize(text):
    pos, out = 0, []
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            out.append(('bad', text[pos]))
            pos += 1
            continue
        out.append((m.lastgroup, m.group()))
        pos = m.end()
    return out


def shift_formula(text, dr, dc):
    """TEXT with its relative references moved DR rows and DC columns (a shared formula's other cells)."""
    out = []
    for kind, tok in tokenize(text):
        if kind == 'ref':
            sheet, _, refs = tok.rpartition('!')
            parts = []
            for one in refs.split(':'):
                m = re.fullmatch(r'(\$?)([A-Za-z]{1,3})(\$?)(\d+)', one)
                col = m.group(2) if m.group(1) else col_name(max(0, col_index(m.group(2)) + dc))
                row = m.group(4) if m.group(3) else str(max(1, int(m.group(4)) + dr))
                parts.append(m.group(1) + col + m.group(3) + row)
            tok = (sheet + '!' if sheet else '') + ':'.join(parts)
        out.append(tok)
    return ''.join(out)


class Unknown(Exception):
    """A function this engine doesn't know: the cell keeps the value the file has (or shows #NAME?)."""


class Range:
    def __init__(self, values):
        self.values = values        # rows of values

    def flat(self):
        return [v for row in self.values for v in row]


def to_number(v):
    if isinstance(v, XLError):
        return v
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    if isinstance(v, (int, float)):
        return float(v)
    if v is None or v == '':
        return 0.0
    try:
        return float(str(v).strip())
    except ValueError:
        return VALUE


def to_text(v):
    if isinstance(v, bool):
        return 'TRUE' if v else 'FALSE'
    if isinstance(v, float):
        return general_number(v)
    return '' if v is None else str(v)


def general_number(v):
    """Excel's General format, near enough: up to 10 significant digits, no trailing zeros."""
    if v == 0:
        return '0'
    if math.isinf(v) or math.isnan(v):
        return '#NUM!'
    if v == int(v) and abs(v) < 1e11:
        return str(int(v))
    if 1e-4 <= abs(v) < 1e11:
        s = '%.10g' % v
        if 'e' not in s:
            return s
        return ('%.9f' % v).rstrip('0').rstrip('.')
    return ('%.5E' % v).replace('E+0', 'E+').replace('E-0', 'E-')


class Parser:
    """A formula's tokens to a tree: ('num', v) ('str', v) ('bool', v) ('err', v) ('ref', sheet, r0, c0, r1, c1)
    ('call', NAME, [args]) ('op', op, a, b) ('neg', a) ('pct', a)."""

    def __init__(self, text):
        self.toks = [t for t in tokenize(text) if t[0] != 'ws']
        self.i = 0

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else ('end', '')

    def take(self):
        t = self.peek()
        self.i += 1
        return t

    def parse(self):
        e = self.compare()
        if self.peek()[0] != 'end':
            raise SyntaxError('unexpected %s' % self.peek()[1])
        return e

    def compare(self):
        a = self.concat()
        while self.peek()[1] in ('=', '<>', '<', '>', '<=', '>='):
            op = self.take()[1]
            a = ('op', op, a, self.concat())
        return a

    def concat(self):
        a = self.additive()
        while self.peek()[1] == '&':
            self.take()
            a = ('op', '&', a, self.additive())
        return a

    def additive(self):
        a = self.term()
        while self.peek()[1] in ('+', '-'):
            op = self.take()[1]
            a = ('op', op, a, self.term())
        return a

    def term(self):
        a = self.power()
        while self.peek()[1] in ('*', '/'):
            op = self.take()[1]
            a = ('op', op, a, self.power())
        return a

    def power(self):
        a = self.unary()
        while self.peek()[1] == '^':
            self.take()
            a = ('op', '^', a, self.unary())
        return a

    def unary(self):
        if self.peek()[1] in ('-', '+'):
            op = self.take()[1]
            a = self.unary()
            return ('neg', a) if op == '-' else a
        a = self.primary()
        while self.peek()[1] == '%':
            self.take()
            a = ('pct', a)
        return a

    def primary(self):
        kind, tok = self.take()
        if kind == 'num':
            return ('num', float(tok))
        if kind == 'str':
            return ('str', tok[1:-1].replace('""', '"'))
        if kind == 'bool':
            return ('bool', tok.upper() == 'TRUE')
        if kind == 'err':
            return ('err', ERRORS.get(tok.upper(), VALUE))
        if kind == 'ref':
            sheet, _, refs = tok.rpartition('!')
            sheet = sheet.strip("'").replace("''", "'") if sheet else None
            a, _, b = refs.partition(':')
            r0, c0 = parse_cell(a)
            r1, c1 = parse_cell(b) if b else (r0, c0)
            return ('ref', sheet, min(r0, r1), min(c0, c1), max(r0, r1), max(c0, c1))
        if kind == 'func':
            self.take()                                    # (
            args = []
            if self.peek()[1] != ')':
                while True:
                    if self.peek()[1] in (',', ';', ')'):
                        args.append(('blank',))
                    else:
                        args.append(self.compare())
                    if self.peek()[1] in (',', ';'):
                        self.take()
                        continue
                    break
            if self.take()[1] != ')':
                raise SyntaxError('missing )')
            return ('call', tok.upper().replace('_XLFN.', ''), args)
        if tok == '(':
            e = self.compare()
            if self.take()[1] != ')':
                raise SyntaxError('missing )')
            return e
        if kind == 'name':
            return ('err', NAME)
        raise SyntaxError('unexpected %s' % (tok or 'end'))


def numbers_of(args, direct_text=True):
    """The numbers among ARGS (ranges: numbers only; direct values: converted). An error is returned as such."""
    out = []
    for a in args:
        if isinstance(a, Range):
            for v in a.flat():
                if isinstance(v, XLError):
                    return v
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    out.append(float(v))
        elif a is None:
            continue
        else:
            n = to_number(a)
            if isinstance(n, XLError):
                if direct_text:
                    return n
                continue
            out.append(n)
    return out


def excel_round(x, digits):
    m = 10 ** digits
    return math.floor(abs(x) * m + 0.5) / m * (1 if x >= 0 else -1)


def first(v):
    if isinstance(v, Range):
        flat = v.flat()
        return flat[0] if flat else None
    return v


def truth(v):
    v = first(v)
    if isinstance(v, XLError):
        return v
    if isinstance(v, str):
        if v.upper() in ('TRUE', 'FALSE'):
            return v.upper() == 'TRUE'
        return VALUE
    return bool(to_number(v))


def criteria_match(crit):
    """COUNTIF/SUMIF criteria: "=5", ">3", "<>x", "app*" or a value."""
    if isinstance(crit, (int, float)) and not isinstance(crit, bool):
        return lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and float(v) == float(crit)
    s = to_text(crit)
    m = re.match(r'(<>|>=|<=|=|<|>)?(.*)$', s, re.S)
    op, val = m.group(1) or '=', m.group(2)
    try:
        num = float(val)
    except ValueError:
        num = None
    if num is not None:
        cmp = {'=': lambda a: a == num, '<>': lambda a: a != num, '<': lambda a: a < num, '>': lambda a: a > num,
               '<=': lambda a: a <= num, '>=': lambda a: a >= num}[op]
        return lambda v: (isinstance(v, (int, float)) and not isinstance(v, bool) and cmp(float(v))) or \
            (op == '<>' and not isinstance(v, (int, float)))
    pat = re.compile('^' + re.escape(val.lower()).replace(r'\*', '.*').replace(r'\?', '.') + '$', re.S)
    if op == '<>':
        return lambda v: not pat.match(to_text(v).lower())
    return lambda v: bool(pat.match(to_text(v).lower()))


def call(name, args):
    """Excel function NAME on evaluated ARGS (values or Ranges); None: not one we know (the cached value stays)."""
    def nums():
        return numbers_of(args)

    if name == 'SUM':
        n = nums()
        return n if isinstance(n, XLError) else sum(n)
    if name in ('AVERAGE', 'MIN', 'MAX', 'MEDIAN', 'PRODUCT', 'COUNT'):
        if name == 'COUNT':
            return float(len(numbers_of(args, direct_text=False)))
        n = nums()
        if isinstance(n, XLError):
            return n
        if name == 'PRODUCT':
            return math.prod(n) if n else 0.0
        if not n:
            return DIV0 if name == 'AVERAGE' else 0.0
        if name == 'AVERAGE':
            return sum(n) / len(n)
        if name == 'MEDIAN':
            s = sorted(n)
            k = len(s) // 2
            return s[k] if len(s) % 2 else (s[k - 1] + s[k]) / 2
        return min(n) if name == 'MIN' else max(n)
    if name == 'COUNTA':
        c = 0
        for a in args:
            vals = a.flat() if isinstance(a, Range) else [a]
            c += sum(1 for v in vals if v is not None and v != '')
        return float(c)
    if name == 'COUNTBLANK':
        return float(sum(1 for a in args if isinstance(a, Range) for v in a.flat() if v is None or v == ''))
    if name in ('COUNTIF', 'SUMIF', 'AVERAGEIF') and len(args) >= 2:
        rng = args[0].flat() if isinstance(args[0], Range) else [args[0]]
        match = criteria_match(first(args[1]))
        hits = [i for i, v in enumerate(rng) if match(v)]
        if name == 'COUNTIF':
            return float(len(hits))
        src = (args[2].flat() if isinstance(args[2], Range) else [args[2]]) if len(args) > 2 else rng
        vals = [float(src[i]) for i in hits if i < len(src) and isinstance(src[i], (int, float))
                and not isinstance(src[i], bool)]
        if name == 'SUMIF':
            return sum(vals)
        return sum(vals) / len(vals) if vals else DIV0
    if name == 'IF':
        if not args:
            return VALUE
        t = truth(args[0])
        if isinstance(t, XLError):
            return t
        if t:
            return first(args[1]) if len(args) > 1 else True
        return first(args[2]) if len(args) > 2 else False
    if name == 'IFERROR' and len(args) == 2:
        return first(args[1]) if isinstance(first(args[0]), XLError) else first(args[0])
    if name in ('AND', 'OR', 'XOR'):
        vals = []
        for a in args:
            for v in (a.flat() if isinstance(a, Range) else [a]):
                if v is None or (isinstance(a, Range) and isinstance(v, str)):
                    continue
                t = truth(v)
                if isinstance(t, XLError):
                    return t
                vals.append(t)
        if not vals:
            return VALUE
        return all(vals) if name == 'AND' else (any(vals) if name == 'OR' else sum(vals) % 2 == 1)
    if name == 'NOT' and len(args) == 1:
        t = truth(args[0])
        return t if isinstance(t, XLError) else not t
    one = [to_number(first(a)) for a in args]
    err = next((x for x in one if isinstance(x, XLError)), None)
    simple = {'ABS': abs, 'SQRT': lambda x: math.sqrt(x) if x >= 0 else NUM, 'INT': lambda x: float(math.floor(x)),
              'EXP': math.exp, 'LN': lambda x: math.log(x) if x > 0 else NUM,
              'LOG10': lambda x: math.log10(x) if x > 0 else NUM, 'SIGN': lambda x: float((x > 0) - (x < 0)),
              'EVEN': lambda x: float(math.ceil(abs(x) / 2) * 2 * (1 if x >= 0 else -1)),
              'ODD': lambda x: float((math.ceil((abs(x) + 1) / 2) * 2 - 1) * (1 if x >= 0 else -1)),
              'SIN': math.sin, 'COS': math.cos, 'TAN': math.tan, 'RADIANS': math.radians, 'DEGREES': math.degrees}
    if name in simple and len(args) == 1:
        return err or simple[name](one[0])
    if name == 'PI' and not args:
        return math.pi
    if name in ('ROUND', 'ROUNDUP', 'ROUNDDOWN') and len(args) in (1, 2):
        if err:
            return err
        d = int(one[1]) if len(one) > 1 else 0
        x = one[0]
        if name == 'ROUND':
            return excel_round(x, d)
        m = 10 ** d
        f = math.ceil if name == 'ROUNDUP' else math.floor
        return f(abs(x) * m - 1e-9 if name == 'ROUNDUP' else abs(x) * m + 1e-9) / m * (1 if x >= 0 else -1)
    if name == 'MOD' and len(args) == 2:
        if err:
            return err
        return DIV0 if one[1] == 0 else one[0] - one[1] * math.floor(one[0] / one[1])
    if name == 'POWER' and len(args) == 2:
        if err:
            return err
        try:
            return float(one[0] ** one[1])
        except (OverflowError, ZeroDivisionError, ValueError):
            return NUM
    if name == 'LOG' and len(args) in (1, 2):
        if err:
            return err
        base = one[1] if len(one) > 1 else 10.0
        return math.log(one[0], base) if one[0] > 0 and base > 0 and base != 1 else NUM
    texts = [first(a) for a in args]
    if any(isinstance(t, XLError) for t in texts) and name in ('CONCATENATE', 'CONCAT', 'LEN', 'UPPER', 'LOWER',
                                                                   'TRIM', 'LEFT', 'RIGHT', 'MID', 'PROPER'):
        return next(t for t in texts if isinstance(t, XLError))
    if name in ('CONCATENATE', 'CONCAT'):
        parts = []
        for a in args:
            parts.extend(to_text(v) for v in (a.flat() if isinstance(a, Range) else [a]))
        return ''.join(parts)
    if name == 'LEN' and len(args) == 1:
        return float(len(to_text(texts[0])))
    if name in ('UPPER', 'LOWER', 'TRIM', 'PROPER') and len(args) == 1:
        s = to_text(texts[0])
        return {'UPPER': s.upper(), 'LOWER': s.lower(), 'TRIM': ' '.join(s.split()), 'PROPER': s.title()}[name]
    if name in ('LEFT', 'RIGHT') and len(args) in (1, 2):
        s = to_text(texts[0])
        n = int(to_number(texts[1])) if len(args) > 1 else 1
        return s[:n] if name == 'LEFT' else (s[-n:] if n else '')
    if name == 'MID' and len(args) == 3:
        s = to_text(texts[0])
        st, n = int(to_number(texts[1])), int(to_number(texts[2]))
        return s[st - 1:st - 1 + n] if st >= 1 else VALUE
    if name in ('TODAY', 'NOW') and not args:
        now = datetime.datetime.now()
        serial = (now - datetime.datetime(1899, 12, 30)).total_seconds() / 86400
        return float(math.floor(serial)) if name == 'TODAY' else serial
    return None


def date_serial_text(v):
    """An Excel date serial (1900 system) as m/d/yyyy, with the time if it has one."""
    try:
        d = datetime.datetime(1899, 12, 30) + datetime.timedelta(days=float(v))
    except (OverflowError, ValueError):
        return general_number(v)
    if abs(v - math.floor(v)) > 1e-9:
        return '%d/%d/%d %d:%02d' % (d.month, d.day, d.year, d.hour, d.minute)
    return '%d/%d/%d' % (d.month, d.day, d.year)


DATE_FORMAT_IDS = set(range(14, 23)) | {45, 46, 47}


def is_date_format(code):
    code = re.sub(r'"[^"]*"|\\.|\[[^\]]*\]', '', code or '')
    return bool(re.search(r'[dyY]|m{3,}', code)) and 'General' not in code


class Sheet:
    def __init__(self, name):
        self.name = name
        self.cells = {}             # (row, col) -> {'v': value, 'f': formula or None, 's': style or None}
        self.part = None
        self.dirty = False

    def size(self):
        rows = max((r for r, c in self.cells), default=-1) + 1
        cols = max((c for r, c in self.cells), default=-1) + 1
        return rows, cols


class Workbook:
    """An Excel workbook: sheets of cells; formulas worked out by evaluate()."""

    def __init__(self, path=None):
        self.path = path
        self.pkg = Package(path) if path else new_xlsx_package()
        self.main = self.pkg.main_part('xl/workbook.xml')
        rels = self.pkg.rels(self.main)
        self.date_styles = self._date_styles(next((n for t, n in rels.values() if t.endswith('/styles')), None))
        strings = self._shared(next((n for t, n in rels.values() if t.endswith('/sharedStrings')), None))
        root = ET.fromstring(self.pkg.get(self.main))
        self.sheets = []
        sheets_el = next((c for c in root if c.tag.endswith('}sheets')), None)
        for sh in (sheets_el if sheets_el is not None else []):
            rid = sh.get(q(NS_R, 'id'))
            typ, part = rels.get(rid, ('', None))
            if not typ.endswith('/worksheet') or not part or self.pkg.get(part) is None:
                continue
            s = Sheet(sh.get('name', 'Sheet'))
            s.part = part
            s.rid = rid
            self._read_sheet(s, strings)
            self.sheets.append(s)
        if not self.sheets:
            self.sheets.append(Sheet('Sheet1'))
        self.values = {}

    def _shared(self, part):
        data = self.pkg.get(part) if part else None
        if not data:
            return []
        out = []
        for si in ET.fromstring(data):
            out.append(''.join(t.text or '' for t in si.iter() if t.tag.endswith('}t') and
                               not any(p.tag.endswith('}rPh') for p in [])))
        return out

    def _date_styles(self, part):
        data = self.pkg.get(part) if part else None
        out = set()
        if not data:
            return out
        root = ET.fromstring(data)
        custom = {}
        nf = root.find(q(NS_S, 'numFmts'))
        for f in (nf if nf is not None else []):
            custom[int(f.get('numFmtId', -1))] = f.get('formatCode', '')
        xfs = root.find(q(NS_S, 'cellXfs'))
        for i, xf in enumerate(xfs if xfs is not None else []):
            fid = int(xf.get('numFmtId', 0))
            if fid in DATE_FORMAT_IDS or (fid in custom and is_date_format(custom[fid])):
                out.add(i)
        return out

    def _read_sheet(self, s, strings):
        root = ET.fromstring(self.pkg.get(s.part))
        sd = root.find(q(NS_S, 'sheetData'))
        shared = {}
        for row in (sd if sd is not None else []):
            for c in row.findall(q(NS_S, 'c')):
                rc = parse_cell(c.get('r', ''))
                if rc is None:
                    continue
                t = c.get('t', 'n')
                v = c.find(q(NS_S, 'v'))
                f = c.find(q(NS_S, 'f'))
                text = v.text if v is not None else None
                if t == 's':
                    try:
                        val = strings[int(text)]
                    except (TypeError, ValueError, IndexError):
                        val = ''
                elif t == 'inlineStr':
                    is_ = c.find(q(NS_S, 'is'))
                    val = ''.join(x.text or '' for x in is_.iter() if x.tag == q(NS_S, 't')) if is_ is not None \
                        else ''
                elif t == 'b':
                    val = text == '1'
                elif t == 'e':
                    val = ERRORS.get(text or '', VALUE)
                elif t in ('str',):
                    val = text or ''
                else:
                    try:
                        val = float(text) if text is not None else None
                    except ValueError:
                        val = text
                formula = None
                if f is not None:
                    if f.get('t') == 'shared':
                        si = f.get('si')
                        if f.text:
                            shared[si] = (f.text, rc)
                            formula = f.text
                        elif si in shared:
                            base, (r0, c0) = shared[si]
                            formula = shift_formula(base, rc[0] - r0, rc[1] - c0)
                    elif f.text:
                        formula = f.text
                if val is None and formula is None and c.get('s') is None:
                    continue
                s.cells[rc] = {'v': val, 'f': formula, 's': c.get('s')}

    # ---- formulas
    def evaluate(self):
        """Work out every formula (cached values stay for the functions we don't know)."""
        self.values = {}
        self._busy = set()
        for si, s in enumerate(self.sheets):
            for rc, cell in s.cells.items():
                if cell.get('f'):
                    self._value(si, rc)

    def _value(self, si, rc):
        key = (si, rc)
        if key in self.values:
            return self.values[key]
        cell = self.sheets[si].cells.get(rc)
        if not cell:
            return None
        if not cell.get('f'):
            return cell['v']
        if key in self._busy:
            return REF                     # a loop
        self._busy.add(key)
        try:
            tree = Parser(cell['f']).parse()
            v = self._eval(si, tree)
            if isinstance(v, Range):
                v = first(v)
            if v is None:
                v = 0.0
        except Unknown:
            v = cell['v'] if cell['v'] is not None else NAME
        except (SyntaxError, TypeError, ValueError, AttributeError, IndexError, KeyError):
            v = cell['v'] if cell['v'] is not None else NAME
        except (ZeroDivisionError,):
            v = DIV0
        except (OverflowError,):
            v = NUM
        finally:
            self._busy.discard(key)
        self.values[key] = v
        return v

    def _sheet_index(self, name, si):
        if name is None:
            return si
        for i, s in enumerate(self.sheets):
            if s.name.lower() == name.lower():
                return i
        return None

    def _eval(self, si, t):
        k = t[0]
        if k in ('num', 'str', 'bool', 'err'):
            return t[1]
        if k == 'blank':
            return None
        if k == 'ref':
            i = self._sheet_index(t[1], si)
            if i is None:
                return REF
            r0, c0, r1, c1 = t[2:]
            if (r0, c0) == (r1, c1):
                v = self._value(i, (r0, c0))
                return v
            return Range([[self._value(i, (r, c)) for c in range(c0, c1 + 1)] for r in range(r0, r1 + 1)])
        if k == 'neg':
            a = to_number(first(self._eval(si, t[1])))
            return a if isinstance(a, XLError) else -a
        if k == 'pct':
            a = to_number(first(self._eval(si, t[1])))
            return a if isinstance(a, XLError) else a / 100
        if k == 'call':
            args = [self._eval(si, a) for a in t[2]]
            v = call(t[1], args)
            if v is None:
                raise Unknown(t[1])
            return v
        op = t[1]
        a, b = first(self._eval(si, t[2])), first(self._eval(si, t[3]))
        if op == '&':
            for x in (a, b):
                if isinstance(x, XLError):
                    return x
            return to_text(a) + to_text(b)
        if op in ('=', '<>', '<', '>', '<=', '>='):
            for x in (a, b):
                if isinstance(x, XLError):
                    return x
            ka = 0 if isinstance(a, (int, float)) and not isinstance(a, bool) else (2 if isinstance(a, bool) else 1)
            kb = 0 if isinstance(b, (int, float)) and not isinstance(b, bool) else (2 if isinstance(b, bool) else 1)
            if a is None:
                a, ka = (0.0, 0) if kb == 0 else ('', 1) if kb == 1 else (False, 2)
            if b is None:
                b, kb = (0.0, 0) if ka == 0 else ('', 1) if ka == 1 else (False, 2)
            if ka != kb:
                x, y = ka, kb
            elif ka == 1:
                x, y = a.lower(), b.lower()
            else:
                x, y = a, b
            return {'=': x == y, '<>': x != y, '<': x < y, '>': x > y, '<=': x <= y, '>=': x >= y}[op]
        x, y = to_number(a), to_number(b)
        for v in (x, y):
            if isinstance(v, XLError):
                return v
        if op == '+':
            return x + y
        if op == '-':
            return x - y
        if op == '*':
            return x * y
        if op == '/':
            return DIV0 if y == 0 else x / y
        if op == '^':
            try:
                return float(x ** y) if not (x == 0 and y < 0) else DIV0
            except (OverflowError, ValueError):
                return NUM
        raise SyntaxError(op)

    # ---- what a cell shows, and editing
    def value(self, si, r, c):
        cell = self.sheets[si].cells.get((r, c))
        if not cell:
            return None
        if cell.get('f'):
            return self.values.get((si, (r, c)), cell['v'])
        return cell['v']

    def display(self, si, r, c):
        v = self.value(si, r, c)
        if v is None:
            return ''
        if isinstance(v, bool):
            return 'TRUE' if v else 'FALSE'
        if isinstance(v, float):
            cell = self.sheets[si].cells.get((r, c)) or {}
            if cell.get('s') is not None and cell['s'].isdigit() and int(cell['s']) in self.date_styles:
                return date_serial_text(v)
            return general_number(v)
        return str(v)

    def entry(self, si, r, c):
        """What the formula bar shows: =FORMULA, or the value as typed."""
        cell = self.sheets[si].cells.get((r, c))
        if not cell:
            return ''
        if cell.get('f'):
            return '=' + cell['f']
        if isinstance(cell['v'], float) and cell.get('s') and cell['s'].isdigit() and \
                int(cell['s']) in self.date_styles:
            return date_serial_text(cell['v'])
        return self.display(si, r, c)

    def set_entry(self, si, r, c, text):
        """Cell R,C of sheet SI as typed: =formula, a number, TRUE/FALSE, or text ('' clears)."""
        s = self.sheets[si]
        old = s.cells.get((r, c), {})
        text = text.strip('\n')
        if text == '':
            if old.get('s') is not None:
                s.cells[(r, c)] = {'v': None, 'f': None, 's': old.get('s')}
            else:
                s.cells.pop((r, c), None)
        elif text.startswith('=') and len(text) > 1:
            s.cells[(r, c)] = {'v': None, 'f': text[1:], 's': old.get('s')}
        else:
            v = text
            if text.upper() in ('TRUE', 'FALSE'):
                v = text.upper() == 'TRUE'
            else:
                t = text.replace(',', '') if re.fullmatch(r'[-+]?\d{1,3}(,\d{3})+(\.\d*)?', text) else text
                try:
                    v = float(t.rstrip('%')) / (100 if t.endswith('%') else 1)
                except ValueError:
                    v = text
            s.cells[(r, c)] = {'v': v, 'f': None, 's': old.get('s')}
        s.dirty = True
        self.evaluate()

    def add_sheet(self, name=None):
        names = {s.name.lower() for s in self.sheets}
        n = len(self.sheets) + 1
        while not name or name.lower() in names:
            name = 'Sheet%d' % n
            n += 1
        s = Sheet(name)
        s.dirty = True
        self.sheets.append(s)
        return len(self.sheets) - 1

    def rename_sheet(self, si, name):
        """Sheet SI as NAME, and the formulas that name it follow (as in Excel)."""
        name = re.sub(r'[\\/?*\[\]:]', '', name).strip()[:31]
        if not name or any(s.name.lower() == name.lower() for i, s in enumerate(self.sheets) if i != si):
            return False
        old = self.sheets[si].name
        quoted = name if re.fullmatch(r'[A-Za-z_][\w.]*', name) else "'%s'" % name.replace("'", "''")
        for s in self.sheets:
            for cell in s.cells.values():
                if cell.get('f') and '!' in cell['f']:
                    out = []
                    for kind, tok in tokenize(cell['f']):
                        if kind == 'ref' and '!' in tok:
                            sheet, _, refs = tok.rpartition('!')
                            if sheet.strip("'").replace("''", "'").lower() == old.lower():
                                tok = quoted + '!' + refs
                        out.append(tok)
                    if ''.join(out) != cell['f']:
                        cell['f'] = ''.join(out)
                        s.dirty = True
        self.sheets[si].name = name
        self.sheets[si].renamed = True
        self.evaluate()
        return True

    # ---- saving
    def save(self, path=None):
        path = path or self.path
        self.evaluate()
        wb = self.pkg.get(self.main)
        prefix = (re.search(rb'<(\w+:)?sheets\b', wb).group(1) or b'').decode()
        for si, s in enumerate(self.sheets):
            if s.part is None:
                s.part = self._new_sheet_part()
                rid = self.pkg.add_rel(self.main, 'worksheet', s.part)
                self.pkg.set_override(s.part,
                                      'application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml')
                ids = [int(x) for x in re.findall(rb'sheetId="(\d+)"', wb)] or [0]
                el = '<%ssheet name="%s" sheetId="%d" r:id="%s" xmlns:r="%s"/>' % (
                    prefix, xml_attr(s.name), max(ids) + 1, rid, NS_R)
                wb = wb.replace(('</%ssheets>' % prefix).encode(), el.encode() + ('</%ssheets>' % prefix).encode())
                s.rid = rid
                self.pkg.put(s.part, '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                                     '<worksheet xmlns="%s" xmlns:r="%s"><sheetData/></worksheet>' % (NS_S, NS_R))
                s.dirty = True
            elif getattr(s, 'renamed', False):
                wb = re.sub(rb'(<' + prefix.encode() + rb'sheet\b[^>]*?r:id="' + s.rid.encode() + rb'"[^>]*>)',
                            lambda m: re.sub(rb'name="[^"]*"', b'name="' + xml_attr(s.name).encode() + b'"',
                                             m.group(1)), wb)
                wb = re.sub(rb'(<' + prefix.encode() + rb'sheet\b[^>]*?name=")[^"]*("[^>]*?r:id="' +
                            s.rid.encode() + rb'")', lambda m: m.group(1) + xml_attr(s.name).encode() + m.group(2),
                            wb)
            if s.dirty:
                self._write_sheet(si, s)
        # the formulas are worked out again when Excel opens it; its old calculation order goes
        for n in list(self.pkg.parts):
            if n.endswith('calcChain.xml'):
                self.pkg.remove(n)
                self.pkg.remove_rel(self.main, target_part=n)
                self.pkg.set_override(n, None)
        if re.search(rb'<(\w+:)?calcPr\b', wb):
            if b'fullCalcOnLoad' not in wb:
                wb = re.sub(rb'<((\w+:)?calcPr)\b', rb'<\1 fullCalcOnLoad="1"', wb, count=1)
        else:
            for after in ('definedNames', 'externalReferences', 'functionGroups', 'sheets'):
                m = re.search(('</%s%s>|<%s%s\\b[^>]*/>' % (prefix, after, prefix, after)).encode(), wb)
                if m:
                    wb = wb[:m.end()] + ('<%scalcPr fullCalcOnLoad="1"/>' % prefix).encode() + wb[m.end():]
                    break
        self.pkg.put(self.main, wb)
        self.pkg.save(path)
        self.path = path
        for s in self.sheets:
            s.dirty = False

    def _new_sheet_part(self):
        n = 1
        while 'xl/worksheets/sheet%d.xml' % n in self.pkg.parts:
            n += 1
        return 'xl/worksheets/sheet%d.xml' % n

    def _write_sheet(self, si, s):
        data = self.pkg.get(s.part)
        root = ET.fromstring(data)
        sd = ET.Element(q(NS_S, 'sheetData'))
        rows = {}
        for (r, c) in s.cells:
            rows.setdefault(r, []).append(c)
        old_rows = {}
        old_sd = root.find(q(NS_S, 'sheetData'))
        for row in (old_sd if old_sd is not None else []):
            old_rows[row.get('r')] = row
        for r in sorted(rows):
            orow = old_rows.get(str(r + 1))
            row = ET.SubElement(sd, q(NS_S, 'row'), {k: v for k, v in (orow.attrib.items() if orow is not None
                                                                         else []) if k != 'spans'})
            row.set('r', str(r + 1))
            for c in sorted(rows[r]):
                cell = s.cells[(r, c)]
                el = ET.SubElement(row, q(NS_S, 'c'), {'r': cell_name(r, c)})
                if cell.get('s') is not None:
                    el.set('s', cell['s'])
                v = self.values.get((si, (r, c)), cell['v']) if cell.get('f') else cell['v']
                if cell.get('f'):
                    ET.SubElement(el, q(NS_S, 'f')).text = cell['f']
                    if isinstance(v, bool):
                        el.set('t', 'b')
                        ET.SubElement(el, q(NS_S, 'v')).text = '1' if v else '0'
                    elif isinstance(v, XLError):
                        el.set('t', 'e')
                        ET.SubElement(el, q(NS_S, 'v')).text = str(v)
                    elif isinstance(v, str):
                        el.set('t', 'str')
                        ET.SubElement(el, q(NS_S, 'v')).text = v
                    elif isinstance(v, float):
                        ET.SubElement(el, q(NS_S, 'v')).text = repr(v) if not v.is_integer() else str(int(v))
                elif isinstance(v, bool):
                    el.set('t', 'b')
                    ET.SubElement(el, q(NS_S, 'v')).text = '1' if v else '0'
                elif isinstance(v, XLError):
                    el.set('t', 'e')
                    ET.SubElement(el, q(NS_S, 'v')).text = str(v)
                elif isinstance(v, str):
                    el.set('t', 'inlineStr')
                    t = ET.SubElement(ET.SubElement(el, q(NS_S, 'is')), q(NS_S, 't'))
                    t.text = v
                    if v != v.strip():
                        t.set(q(NS_XML, 'space'), 'preserve')
                elif isinstance(v, float):
                    ET.SubElement(el, q(NS_S, 'v')).text = repr(v) if not v.is_integer() else str(int(v))
        new = ET.Element(root.tag)
        for c in root:
            if c.tag == q(NS_S, 'sheetData'):
                new.append(sd)
            elif c.tag == q(NS_S, 'dimension'):
                nr, nc = s.size()
                new.append(ET.Element(c.tag, {'ref': 'A1:%s' % cell_name(max(0, nr - 1), max(0, nc - 1))}))
            else:
                new.append(c)
        if old_sd is None:
            new.append(sd)
        self.pkg.put(s.part, splice_root(data, new))


def xml_attr(s):
    return s.replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;').replace('>', '&gt;')


def new_xlsx_package():
    pkg = Package()
    pkg.put('[Content_Types].xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Types xmlns="%s">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-'
            'officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.styles+xml"/></Types>' % NS_CT)
    pkg.put('_rels/.rels',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="%s">'
            '<Relationship Id="rId1" Type="%sofficeDocument" Target="xl/workbook.xml"/></Relationships>'
            % (NS_REL, RT))
    pkg.put('xl/_rels/workbook.xml.rels',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="%s">'
            '<Relationship Id="rId1" Type="%sworksheet" Target="worksheets/sheet1.xml"/>'
            '<Relationship Id="rId2" Type="%sstyles" Target="styles.xml"/></Relationships>' % (NS_REL, RT, RT))
    pkg.put('xl/workbook.xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<workbook xmlns="%s" xmlns:r="%s">'
            '<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets><calcPr fullCalcOnLoad="1"/>'
            '</workbook>' % (NS_S, NS_R))
    pkg.put('xl/worksheets/sheet1.xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<worksheet xmlns="%s" xmlns:r="%s">'
            '<sheetData/></worksheet>' % (NS_S, NS_R))
    pkg.put('xl/styles.xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<styleSheet xmlns="%s">'
            '<fonts count="1"><font><sz val="11"/><name val="Calibri"/><family val="2"/></font></fonts>'
            '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/>'
            '</fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs>'
            '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'
            % NS_S)
    return pkg


# ---------------------------------------------------------------- PowerPoint

def a(tag):
    return q(NS_A, tag)


def p_(tag):
    return q(NS_P, tag)


EMU_PER_PT = 12700
THEME_DEFAULT = {'dk1': '000000', 'lt1': 'FFFFFF', 'dk2': '44546A', 'lt2': 'E7E6E6', 'accent1': '4472C4',
                 'accent2': 'ED7D31', 'accent3': 'A5A5A5', 'accent4': 'FFC000', 'accent5': '5B9BD5',
                 'accent6': '70AD47', 'hlink': '0563C1', 'folHlink': '954F72'}
CLR_MAP = {'bg1': 'lt1', 'tx1': 'dk1', 'bg2': 'lt2', 'tx2': 'dk2'}
TITLE_TYPES = ('title', 'ctrTitle')


class Slides:
    """A PowerPoint presentation: slides of shapes {'id', 'kind': 'text'|'pic'|'box', 'x', 'y', 'w', 'h' (EMU),
    'ph', 'anchor', 'fill', 'paras': [{'text', 'level', 'align', 'b', 'i', 'u', 'size' (pt), 'color'}],
    'image': part}; size (cx, cy) in EMU."""

    def __init__(self, path=None):
        self.path = path
        self.pkg = Package(path) if path else new_pptx_package()
        self.main = self.pkg.main_part('ppt/presentation.xml')
        root = ET.fromstring(self.pkg.get(self.main))
        sz = root.find(p_('sldSz'))
        self.size = (int(sz.get('cx', 9144000)), int(sz.get('cy', 6858000))) if sz is not None else (9144000, 6858000)
        rels = self.pkg.rels(self.main)
        self.slides = []
        lst = root.find(p_('sldIdLst'))
        for sid in (lst if lst is not None else []):
            rid = sid.get(q(NS_R, 'id'))
            typ, part = rels.get(rid, ('', None))
            if part and self.pkg.get(part) is not None:
                self.slides.append(self._slide(part, rid, sid.get('id')))
        self.removed = []

    # ---- reading
    def _theme(self, master):
        for typ, part in self.pkg.rels(master).values():
            if typ.endswith('/theme') and self.pkg.get(part):
                out = dict(THEME_DEFAULT)
                cs = ET.fromstring(self.pkg.get(part)).find('.//' + a('clrScheme'))
                for c in (cs if cs is not None else []):
                    k = c.tag.split('}')[-1]
                    v = c.find(a('srgbClr'))
                    sysc = c.find(a('sysClr'))
                    if v is not None:
                        out[k] = v.get('val', out.get(k, '000000')).upper()
                    elif sysc is not None:
                        out[k] = sysc.get('lastClr', out.get(k, '000000')).upper()
                return out
        return dict(THEME_DEFAULT)

    def _layout_master(self, part):
        layout = master = None
        for typ, p in self.pkg.rels(part).values():
            if typ.endswith('/slideLayout'):
                layout = p
        if layout:
            for typ, p in self.pkg.rels(layout).values():
                if typ.endswith('/slideMaster'):
                    master = p
        return layout, master

    @staticmethod
    def _ph(sp):
        ph = sp.find('%s/%s/%s' % (p_('nvSpPr'), p_('nvPr'), p_('ph')))
        if ph is None:
            ph = sp.find('.//' + p_('ph'))
        if ph is None:
            return None
        return ph.get('type', 'body' if ph.get('idx') else 'obj'), ph.get('idx')

    def _places(self, part):
        """{(type, idx) and (type,) : (xfrm, sp)} of a layout or master's placeholders."""
        out = {}
        data = self.pkg.get(part) if part else None
        if not data:
            return out
        for sp in ET.fromstring(data).iter(p_('sp')):
            ph = self._ph(sp)
            if ph:
                x = sp.find('%s/%s' % (p_('spPr'), a('xfrm')))
                out.setdefault((ph[0], ph[1]), (x, sp))
                out.setdefault((ph[0],), (x, sp))
                if ph[1]:
                    out.setdefault(('idx', ph[1]), (x, sp))
        return out

    def _color(self, el, theme, clr_map):
        if el is None:
            return None
        s = el.find(a('srgbClr'))
        if s is not None:
            return s.get('val', '000000').upper()
        sc = el.find(a('schemeClr'))
        if sc is not None:
            k = sc.get('val')
            k = clr_map.get(k, CLR_MAP.get(k, k))
            return theme.get(k, '000000')
        sysc = el.find(a('sysClr'))
        if sysc is not None:
            return sysc.get('lastClr', '000000').upper()
        return None

    def _bg(self, parts, theme, clr_map):
        for part in parts:
            data = self.pkg.get(part) if part else None
            if not data:
                continue
            bg = ET.fromstring(data).find('%s/%s' % (p_('cSld'), p_('bg')))
            if bg is None:
                continue
            pr = bg.find(p_('bgPr'))
            if pr is not None:
                fill = pr.find(a('solidFill'))
                if fill is not None:
                    return self._color(fill, theme, clr_map)
                return 'FFFFFF'
            ref = bg.find(p_('bgRef'))
            if ref is not None:
                return self._color(ref, theme, clr_map) or 'FFFFFF'
        return theme.get(clr_map.get('bg1', 'lt1'), 'FFFFFF')

    def _master_sizes(self, master):
        """Default sizes (pt) and colour per text kind and level, from the master's txStyles."""
        out = {'title': {0: 44.0}, 'body': {0: 28.0, 1: 24.0, 2: 20.0, 3: 20.0, 4: 20.0}, 'other': {0: 18.0}}
        data = self.pkg.get(master) if master else None
        if not data:
            return out
        tx = ET.fromstring(data).find(p_('txStyles'))
        if tx is None:
            return out
        for key, tag in (('title', 'titleStyle'), ('body', 'bodyStyle'), ('other', 'otherStyle')):
            st = tx.find(p_(tag))
            for lv in range(9):
                el = st.find('%s/%s' % (a('lvl%dpPr' % (lv + 1)), a('defRPr'))) if st is not None else None
                if el is not None and el.get('sz'):
                    out[key][lv] = int(el.get('sz')) / 100
        return out

    def _lst_sizes(self, sp):
        """Sizes a placeholder's own list style sets: {level: pt}."""
        out = {}
        if sp is None:
            return out
        ls = sp.find('%s/%s' % (p_('txBody'), a('lstStyle')))
        for lv in range(9):
            el = ls.find('%s/%s' % (a('lvl%dpPr' % (lv + 1)), a('defRPr'))) if ls is not None else None
            if el is not None and el.get('sz'):
                out[lv] = int(el.get('sz')) / 100
        return out

    def _slide(self, part, rid, sid):
        layout, master = self._layout_master(part)
        theme = self._theme(master) if master else dict(THEME_DEFAULT)
        clr_map = {}
        if master and self.pkg.get(master):
            cm = ET.fromstring(self.pkg.get(master)).find(p_('clrMap'))
            if cm is not None:
                clr_map = dict(cm.attrib)
        sizes = self._master_sizes(master)
        lay, mas = self._places(layout), self._places(master)
        root = ET.fromstring(self.pkg.get(part))
        tree = root.find('%s/%s' % (p_('cSld'), p_('spTree')))
        rels = self.pkg.rels(part)
        shapes = []
        text_color = theme.get(clr_map.get('tx1', 'dk1'), '000000')

        def xfrm_of(el):
            x = el.find(a('off'))
            e = el.find(a('ext'))
            if x is None or e is None:
                return None
            return [int(x.get('x', 0)), int(x.get('y', 0)), int(e.get('cx', 0)), int(e.get('cy', 0))]

        def walk(parent, tf):
            for el in parent:
                tag = el.tag
                if tag == p_('grpSp'):
                    gx = el.find('%s/%s' % (p_('grpSpPr'), a('xfrm')))
                    sub = tf
                    if gx is not None:
                        off, ext = xfrm_of(gx), None
                        cho, che = gx.find(a('chOff')), gx.find(a('chExt'))
                        if off and cho is not None and che is not None:
                            ext = (int(che.get('cx', 1)) or 1, int(che.get('cy', 1)) or 1)
                            sx, sy = off[2] / ext[0], off[3] / ext[1]
                            ox, oy = off[0] - int(cho.get('x', 0)) * sx, off[1] - int(cho.get('y', 0)) * sy
                            sub = (lambda f, ox=ox, oy=oy, sx=sx, sy=sy:
                                   lambda b: f([ox + b[0] * sx, oy + b[1] * sy, b[2] * sx, b[3] * sy]))(tf)
                    walk(el, sub)
                elif tag == p_('sp'):
                    shapes.append(self._shape(el, tf, lay, mas, sizes, theme, clr_map, text_color))
                elif tag == p_('pic'):
                    x = el.find('%s/%s' % (p_('spPr'), a('xfrm')))
                    box = xfrm_of(x) if x is not None else None
                    blip = el.find('.//' + a('blip'))
                    img = rels.get(blip.get(q(NS_R, 'embed')), ('', None))[1] if blip is not None else None
                    if box:
                        shapes.append({'id': self._id(el), 'kind': 'pic', 'box': tf(box), 'image': img})
                elif tag == p_('graphicFrame'):
                    x = el.find(p_('xfrm'))
                    box = xfrm_of(x) if x is not None else None
                    if box:
                        what = 'Table' if el.find('.//' + a('tbl')) is not None else 'Chart'
                        shapes.append({'id': self._id(el), 'kind': 'box', 'box': tf(box), 'what': what,
                                       'paras': [{'text': kept_text_a(el) or what, 'level': 0, 'align': 'center',
                                                  'b': False, 'i': True, 'u': False, 'size': 14.0,
                                                  'color': text_color}]})
        walk(tree if tree is not None else [], lambda b: b)
        for s in shapes:
            s['x'], s['y'], s['w'], s['h'] = (int(v) for v in s.pop('box'))
        notes = ''
        for typ, np_part in rels.items():
            pass
        return {'part': part, 'rid': rid, 'sid': sid, 'shapes': [s for s in shapes if s['w'] > 0 and s['h'] > 0],
                'bg': self._bg([part, layout, master], theme, clr_map), 'layout': layout, 'dirty': set()}

    @staticmethod
    def _id(el):
        c = el.find('.//' + p_('cNvPr'))
        return c.get('id') if c is not None else None

    def _shape(self, sp, tf, lay, mas, sizes, theme, clr_map, text_color):
        ph = self._ph(sp)
        x = sp.find('%s/%s' % (p_('spPr'), a('xfrm')))
        box = None
        if x is not None:
            off, ext = x.find(a('off')), x.find(a('ext'))
            if off is not None and ext is not None:
                box = [int(off.get('x', 0)), int(off.get('y', 0)), int(ext.get('cx', 0)), int(ext.get('cy', 0))]
        inherit = []
        if ph:
            for places in (lay, mas):
                hit = places.get(ph) or (places.get(('idx', ph[1])) if ph[1] else None) or places.get((ph[0],))
                if ph[0] in ('body', 'obj') and not hit:
                    hit = places.get(('body',))
                if hit:
                    inherit.append(hit)
            if box is None:
                for xf, _ in inherit:
                    if xf is not None and xf.find(a('off')) is not None:
                        off, ext = xf.find(a('off')), xf.find(a('ext'))
                        box = [int(off.get('x', 0)), int(off.get('y', 0)), int(ext.get('cx', 0)),
                               int(ext.get('cy', 0))]
                        break
        if box is None:
            box = [0, 0, 0, 0]
        kind_key = 'title' if ph and ph[0] in TITLE_TYPES else ('body' if ph else 'other')
        own = {}
        for _, isp in reversed(inherit):
            own.update(self._lst_sizes(isp))
        own.update(self._lst_sizes(sp))
        fill = sp.find('%s/%s' % (p_('spPr'), a('solidFill')))
        body = sp.find(p_('txBody'))
        anchor = 't'
        bp = body.find(a('bodyPr')) if body is not None else None
        if bp is not None and bp.get('anchor'):
            anchor = bp.get('anchor')
        elif ph and ph[0] in TITLE_TYPES:
            anchor = 'b' if ph[0] == 'ctrTitle' else 'ctr'
        paras = []
        for para in (body.findall(a('p')) if body is not None else []):
            ppr = para.find(a('pPr'))
            lv = int(ppr.get('lvl', 0)) if ppr is not None else 0
            align = {'ctr': 'center', 'r': 'right', 'just': 'justify', 'dist': 'justify'}.get(
                ppr.get('algn') if ppr is not None else None, 'center' if ph and ph[0] in ('ctrTitle', 'subTitle')
                else 'left')
            text, props = [], None
            for el in para:
                if el.tag in (a('r'), a('fld')):
                    t = el.find(a('t'))
                    text.append(t.text or '' if t is not None else '')
                    if props is None:
                        rpr = el.find(a('rPr'))
                        props = rpr
                elif el.tag == a('br'):
                    text.append('\n')
            rpr = props if props is not None else para.find(a('endParaRPr'))
            size = own.get(lv, sizes[kind_key].get(lv, sizes[kind_key].get(0, 18.0)))
            if rpr is not None and rpr.get('sz'):
                size = int(rpr.get('sz')) / 100
            col = self._color(rpr.find(a('solidFill')), theme, clr_map) if rpr is not None else None
            paras.append({'text': ''.join(text), 'level': lv, 'align': align,
                          'b': rpr is not None and rpr.get('b') in ('1', 'true'),
                          'i': rpr is not None and rpr.get('i') in ('1', 'true'),
                          'u': rpr is not None and rpr.get('u') not in (None, 'none'),
                          'size': size, 'color': col or text_color,
                          'bullet': bool(ph and ph[0] in ('body', 'obj') and ''.join(text).strip()) and
                          (ppr is None or ppr.find(a('buNone')) is None)})
        return {'id': self._id(sp), 'kind': 'text' if body is not None else 'box', 'box': tf(box),
                'ph': ph[0] if ph else None, 'anchor': anchor, 'paras': paras,
                'fill': self._color(fill, theme, clr_map) if fill is not None else None}

    def image_bytes(self, part):
        return self.pkg.get(part) if part else None

    # ---- editing
    def set_text(self, si, shape_id, lines):
        """The text of shape SHAPE_ID on slide SI: LINES, a leading tab per level."""
        s = self.slides[si]
        for sh in s['shapes']:
            if sh['id'] == shape_id and sh['kind'] == 'text':
                old = sh['paras']
                new = []
                for i, line in enumerate(lines):
                    lv = len(line) - len(line.lstrip('\t'))
                    tmpl = dict(old[min(i, len(old) - 1)]) if old else {
                        'level': 0, 'align': 'left', 'b': False, 'i': False, 'u': False, 'size': 18.0,
                        'color': '000000', 'bullet': sh.get('ph') in ('body', 'obj')}
                    tmpl['text'] = line.lstrip('\t')
                    if lv or (old and i < len(old) and old[i]['level'] != 0) or lv == 0:
                        tmpl['level'] = lv
                    new.append(tmpl)
                sh['paras'] = new or [{'text': '', 'level': 0, 'align': 'left', 'b': False, 'i': False, 'u': False,
                                       'size': 18.0, 'color': '000000', 'bullet': False}]
                s['dirty'].add(shape_id)
                return True
        return False

    def add_slide(self, at=None, title='', body=''):
        """A new "Title and Content" slide after slide AT (default: last); returns its index."""
        layout = self._content_layout()
        n = 1
        while 'ppt/slides/slide%d.xml' % n in self.pkg.parts:
            n += 1
        part = 'ppt/slides/slide%d.xml' % n
        self.pkg.put(part, slide_xml(title, body))
        self.pkg.put(self.pkg.rels_name(part),
                     '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="%s">'
                     '<Relationship Id="rId1" Type="%sslideLayout" Target="%s"/></Relationships>'
                     % (NS_REL, RT, posixpath.relpath(layout, 'ppt/slides')))
        self.pkg.set_override(part, 'application/vnd.openxmlformats-officedocument.presentationml.slide+xml')
        rid = self.pkg.add_rel(self.main, 'slide', part)
        used = [int(s['sid']) for s in self.slides if s['sid']] + [255]
        slide = self._slide(part, rid, str(max(used) + 1))
        slide['new'] = True
        i = len(self.slides) if at is None else at + 1
        self.slides.insert(i, slide)
        self.order_dirty = True
        return i

    def _content_layout(self):
        layouts = []
        for typ, part in self.pkg.rels(self.slides[0]['part']).values() if self.slides else []:
            if typ.endswith('/slideLayout'):
                layouts.append(part)
        for name in sorted(self.pkg.parts):
            if re.match(r'ppt/slideLayouts/slideLayout\d+\.xml$', name):
                data = self.pkg.get(name)
                if b'type="obj"' in data[:800]:
                    return name
                layouts.append(name)
        return layouts[0]

    def remove_slide(self, i):
        s = self.slides.pop(i)
        self.removed.append(s)
        self.order_dirty = True

    def move_slide(self, i, j):
        s = self.slides.pop(i)
        self.slides.insert(max(0, min(len(self.slides), j)), s)
        self.order_dirty = True

    order_dirty = False

    # ---- saving
    def save(self, path=None):
        path = path or self.path
        for s in self.slides:
            if s['dirty']:
                self._write_slide(s)
        for s in self.removed:
            for typ, part in self.pkg.rels(s['part']).items():
                pass
            for typ, part in self.pkg.rels(s['part']).values():
                if typ.endswith('/notesSlide'):
                    self.pkg.remove(part)
                    self.pkg.remove(self.pkg.rels_name(part))
                    self.pkg.set_override(part, None)
            self.pkg.remove_rel(self.main, rid=s['rid'])
            self.pkg.remove(s['part'])
            self.pkg.remove(self.pkg.rels_name(s['part']))
            self.pkg.set_override(s['part'], None)
        self.removed = []
        if self.order_dirty:
            data = self.pkg.get(self.main)
            root = ET.fromstring(data)
            lst = root.find(p_('sldIdLst'))
            new_lst = ET.Element(p_('sldIdLst'))
            for s in self.slides:
                ET.SubElement(new_lst, p_('sldId'), {'id': s['sid'], q(NS_R, 'id'): s['rid']})
            out = ET.Element(root.tag)
            placed = False
            for c in root:
                if c.tag == p_('sldIdLst'):
                    out.append(new_lst)
                    placed = True
                    continue
                if not placed and c.tag in (p_('sldSz'), p_('notesSz')):
                    out.append(new_lst)
                    placed = True
                out.append(c)
            if not placed:
                out.append(new_lst)
            self.pkg.put(self.main, splice_root(data, out))
            self.order_dirty = False
        self.pkg.save(path)
        self.path = path

    def _write_slide(self, s):
        data = self.pkg.get(s['part'])
        root = ET.fromstring(data)
        by_id = {sh['id']: sh for sh in s['shapes']}
        for sp in root.iter(p_('sp')):
            sid = self._id(sp)
            if sid not in s['dirty'] or sid not in by_id:
                continue
            body = sp.find(p_('txBody'))
            if body is None:
                continue
            old = body.findall(a('p'))
            tmpl_ppr = {}
            tmpl_rpr = {}
            for para in old:
                ppr = para.find(a('pPr'))
                lv = int(ppr.get('lvl', 0)) if ppr is not None else 0
                tmpl_ppr.setdefault(lv, ppr)
                r = para.find(a('r'))
                rpr = r.find(a('rPr')) if r is not None else para.find(a('endParaRPr'))
                if rpr is not None:
                    tmpl_rpr.setdefault(lv, rpr)
            for para in old:
                body.remove(para)
            for pa in by_id[sid]['paras']:
                lv = pa['level']
                para = ET.SubElement(body, a('p'))
                ppr = tmpl_ppr.get(lv)
                if ppr is not None:
                    para.append(copy.deepcopy(ppr))
                elif lv:
                    ET.SubElement(para, a('pPr'), {'lvl': str(lv)})
                rpr = tmpl_rpr.get(lv, tmpl_rpr.get(0))
                rpr = copy.deepcopy(rpr) if rpr is not None else ET.Element(a('rPr'), {'lang': 'en-US'})
                rpr.tag = a('rPr')
                rpr.attrib.pop('dirty', None)
                lines = pa['text'].split('\n')
                for k, line in enumerate(lines):
                    if k:
                        ET.SubElement(para, a('br')).append(copy.deepcopy(rpr))
                    if line:
                        r = ET.SubElement(para, a('r'))
                        r.append(copy.deepcopy(rpr))
                        ET.SubElement(r, a('t')).text = line
                end = copy.deepcopy(rpr)
                end.tag = a('endParaRPr')
                para.append(end)
        self.pkg.put(s['part'], splice_root(data, root))
        s['dirty'] = set()


def kept_text_a(el):
    return ' '.join(t.text or '' for t in el.iter(a('t'))).strip()


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def a_paras(text):
    out = []
    for line in (text.split('\n') if text else ['']):
        lv = len(line) - len(line.lstrip('\t'))
        line = line.lstrip('\t')
        ppr = '<a:pPr lvl="%d"/>' % lv if lv else ''
        run = '<a:r><a:rPr lang="en-US"/><a:t>%s</a:t></a:r>' % esc(line) if line else ''
        out.append('<a:p>%s%s<a:endParaRPr lang="en-US"/></a:p>' % (ppr, run))
    return ''.join(out)


PML_NS = 'xmlns:a="%s" xmlns:r="%s" xmlns:p="%s"' % (NS_A, NS_R, NS_P)
GROUP = ('<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm>'
         '<a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm>'
         '</p:grpSpPr>')


def ph_sp(sid, name, ph, xfrm='', body='', lst='', anchor=''):
    return ('<p:sp><p:nvSpPr><p:cNvPr id="%d" name="%s"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>'
            '<p:nvPr>%s</p:nvPr></p:nvSpPr><p:spPr>%s</p:spPr><p:txBody><a:bodyPr%s/><a:lstStyle>%s</a:lstStyle>'
            '%s</p:txBody></p:sp>' % (sid, name, ph, xfrm, anchor, lst, body or a_paras('')))


def box(x, y, cx, cy):
    return ('<a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/>'
            '</a:prstGeom>' % (x, y, cx, cy))


def slide_xml(title='', body='', title_slide=False):
    if title_slide:
        shapes = (ph_sp(2, 'Title 1', '<p:ph type="ctrTitle"/>', body=a_paras(title)) +
                  ph_sp(3, 'Subtitle 2', '<p:ph type="subTitle" idx="1"/>', body=a_paras(body)))
    else:
        shapes = (ph_sp(2, 'Title 1', '<p:ph type="title"/>', body=a_paras(title)) +
                  ph_sp(3, 'Content Placeholder 2', '<p:ph idx="1"/>', body=a_paras(body)))
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<p:sld %s><p:cSld><p:spTree>%s%s</p:spTree>'
            '</p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>' % (PML_NS, GROUP, shapes))


def new_pptx_package():
    pkg = Package()
    ct = 'application/vnd.openxmlformats-officedocument.presentationml.'
    pkg.put('[Content_Types].xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Types xmlns="%s">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Default Extension="png" ContentType="image/png"/><Default Extension="jpeg" ContentType="image/jpeg"/>'
            '<Override PartName="/ppt/presentation.xml" ContentType="%spresentation.main+xml"/>'
            '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="%sslideMaster+xml"/>'
            '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="%sslideLayout+xml"/>'
            '<Override PartName="/ppt/slideLayouts/slideLayout2.xml" ContentType="%sslideLayout+xml"/>'
            '<Override PartName="/ppt/slides/slide1.xml" ContentType="%sslide+xml"/>'
            '<Override PartName="/ppt/presProps.xml" ContentType="%spresProps+xml"/>'
            '<Override PartName="/ppt/viewProps.xml" ContentType="%sviewProps+xml"/>'
            '<Override PartName="/ppt/tableStyles.xml" ContentType="%stableStyles+xml"/>'
            '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.'
            'theme+xml"/></Types>' % ((NS_CT,) + (ct,) * 8))
    pkg.put('_rels/.rels',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="%s">'
            '<Relationship Id="rId1" Type="%sofficeDocument" Target="ppt/presentation.xml"/></Relationships>'
            % (NS_REL, RT))
    pkg.put('ppt/_rels/presentation.xml.rels',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="%s">'
            '<Relationship Id="rId1" Type="%sslideMaster" Target="slideMasters/slideMaster1.xml"/>'
            '<Relationship Id="rId2" Type="%stheme" Target="theme/theme1.xml"/>'
            '<Relationship Id="rId3" Type="%spresProps" Target="presProps.xml"/>'
            '<Relationship Id="rId4" Type="%sviewProps" Target="viewProps.xml"/>'
            '<Relationship Id="rId5" Type="%stableStyles" Target="tableStyles.xml"/>'
            '<Relationship Id="rId6" Type="%sslide" Target="slides/slide1.xml"/></Relationships>'
            % ((NS_REL,) + (RT,) * 6))
    pkg.put('ppt/presentation.xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<p:presentation %s saveSubsetFonts="1">'
            '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
            '<p:sldIdLst><p:sldId id="256" r:id="rId6"/></p:sldIdLst>'
            '<p:sldSz cx="12192000" cy="6858000"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>' % PML_NS)
    pkg.put('ppt/presProps.xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                                 '<p:presentationPr %s/>' % PML_NS)
    pkg.put('ppt/viewProps.xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<p:viewPr %s/>' % PML_NS)
    pkg.put('ppt/tableStyles.xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                                   '<a:tblStyleLst xmlns:a="%s" def="{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}"/>'
            % NS_A)

    def lvl(n, mar, size, bullet=True):
        bu = '<a:buFont typeface="Arial"/><a:buChar char="\u2022"/>' if bullet else '<a:buNone/>'
        return ('<a:lvl%dpPr marL="%d" indent="-228600" algn="l" defTabSz="914400" rtl="0" eaLnBrk="1" '
                'latinLnBrk="0" hangingPunct="1"><a:lnSpc><a:spcPct val="90000"/></a:lnSpc><a:spcBef>'
                '<a:spcPts val="%d"/></a:spcBef>%s<a:defRPr sz="%d" kern="1200"><a:solidFill><a:schemeClr val="tx1"/>'
                '</a:solidFill><a:latin typeface="+mn-lt"/><a:ea typeface="+mn-ea"/><a:cs typeface="+mn-cs"/>'
                '</a:defRPr></a:lvl%dpPr>' % (n, mar, 1000 if n == 1 else 500, bu, size, n))
    master = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<p:sldMaster %s><p:cSld><p:bg><p:bgRef '
              'idx="1001"><a:schemeClr val="bg1"/></p:bgRef></p:bg><p:spTree>%s%s%s</p:spTree></p:cSld>'
              '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" '
              'accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" '
              'folHlink="folHlink"/><p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/>'
              '<p:sldLayoutId id="2147483650" r:id="rId2"/></p:sldLayoutIdLst><p:txStyles><p:titleStyle>'
              '<a:lvl1pPr algn="l" defTabSz="914400" rtl="0" eaLnBrk="1" latinLnBrk="0" hangingPunct="1"><a:lnSpc>'
              '<a:spcPct val="90000"/></a:lnSpc><a:spcBef><a:spcPct val="0"/></a:spcBef><a:buNone/>'
              '<a:defRPr sz="4400" kern="1200"><a:solidFill><a:schemeClr val="tx1"/></a:solidFill><a:latin '
              'typeface="+mj-lt"/><a:ea typeface="+mj-ea"/><a:cs typeface="+mj-cs"/></a:defRPr></a:lvl1pPr>'
              '</p:titleStyle><p:bodyStyle>%s%s%s</p:bodyStyle><p:otherStyle><a:defPPr><a:defRPr lang="en-US"/>'
              '</a:defPPr></p:otherStyle></p:txStyles></p:sldMaster>'
              % (PML_NS, GROUP,
                 ph_sp(2, 'Title Placeholder 1', '<p:ph type="title"/>', box(838200, 365125, 10515600, 1325563),
                       anchor=' vert="horz" lIns="91440" tIns="45720" rIns="91440" bIns="45720" rtlCol="0" '
                              'anchor="ctr"'),
                 ph_sp(3, 'Text Placeholder 2', '<p:ph type="body" idx="1"/>', box(838200, 1825625, 10515600, 4351338),
                       anchor=' vert="horz" lIns="91440" tIns="45720" rIns="91440" bIns="45720" rtlCol="0"'),
                 lvl(1, 228600, 2800), lvl(2, 685800, 2400), lvl(3, 1143000, 2000)))
    pkg.put('ppt/slideMasters/slideMaster1.xml', master)
    pkg.put('ppt/slideMasters/_rels/slideMaster1.xml.rels',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="%s">'
            '<Relationship Id="rId1" Type="%sslideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
            '<Relationship Id="rId2" Type="%sslideLayout" Target="../slideLayouts/slideLayout2.xml"/>'
            '<Relationship Id="rId3" Type="%stheme" Target="../theme/theme1.xml"/></Relationships>'
            % (NS_REL, RT, RT, RT))
    title_layout = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<p:sldLayout %s type="title" '
                    'preserve="1"><p:cSld name="Title Slide"><p:spTree>%s%s%s</p:spTree></p:cSld><p:clrMapOvr>'
                    '<a:masterClrMapping/></p:clrMapOvr></p:sldLayout>'
                    % (PML_NS, GROUP,
                       ph_sp(2, 'Title 1', '<p:ph type="ctrTitle"/>', box(1524000, 1122363, 9144000, 2387600),
                             lst='<a:lvl1pPr algn="ctr"><a:defRPr sz="6000"/></a:lvl1pPr>', anchor=' anchor="b"'),
                       ph_sp(3, 'Subtitle 2', '<p:ph type="subTitle" idx="1"/>',
                             box(1524000, 3602038, 9144000, 1655762),
                             lst='<a:lvl1pPr marL="0" indent="0" algn="ctr"><a:buNone/><a:defRPr sz="2400"/>'
                                 '</a:lvl1pPr>')))
    content_layout = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<p:sldLayout %s type="obj" '
                      'preserve="1"><p:cSld name="Title and Content"><p:spTree>%s%s%s</p:spTree></p:cSld>'
                      '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>'
                      % (PML_NS, GROUP, ph_sp(2, 'Title 1', '<p:ph type="title"/>'),
                         ph_sp(3, 'Content Placeholder 2', '<p:ph idx="1"/>')))
    for n, xml in ((1, title_layout), (2, content_layout)):
        pkg.put('ppt/slideLayouts/slideLayout%d.xml' % n, xml)
        pkg.put('ppt/slideLayouts/_rels/slideLayout%d.xml.rels' % n,
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="%s">'
                '<Relationship Id="rId1" Type="%sslideMaster" Target="../slideMasters/slideMaster1.xml"/>'
                '</Relationships>' % (NS_REL, RT))
    colors = ''.join('<a:%s><a:srgbClr val="%s"/></a:%s>' % (k, v, k) for k, v in THEME_DEFAULT.items()
                     if k not in ('dk1', 'lt1'))
    fill3 = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>' * 3
    pkg.put('ppt/theme/theme1.xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<a:theme xmlns:a="%s" name="Office Theme">'
            '<a:themeElements><a:clrScheme name="Office"><a:dk1><a:sysClr val="windowText" lastClr="000000"/>'
            '</a:dk1><a:lt1><a:sysClr val="window" lastClr="FFFFFF"/></a:lt1>%s</a:clrScheme>'
            '<a:fontScheme name="Office"><a:majorFont><a:latin typeface="Calibri Light"/><a:ea typeface=""/>'
            '<a:cs typeface=""/></a:majorFont><a:minorFont><a:latin typeface="Calibri"/><a:ea typeface=""/>'
            '<a:cs typeface=""/></a:minorFont></a:fontScheme><a:fmtScheme name="Office"><a:fillStyleLst>%s'
            '</a:fillStyleLst><a:lnStyleLst>%s</a:lnStyleLst><a:effectStyleLst>%s</a:effectStyleLst>'
            '<a:bgFillStyleLst>%s</a:bgFillStyleLst></a:fmtScheme></a:themeElements><a:objectDefaults/>'
            '<a:extraClrSchemeLst/></a:theme>'
            % (NS_A, colors, fill3,
               ''.join('<a:ln w="%d" cap="flat" cmpd="sng" algn="ctr"><a:solidFill><a:schemeClr val="phClr"/>'
                       '</a:solidFill><a:prstDash val="solid"/><a:miter lim="800000"/></a:ln>' % wd
                       for wd in (6350, 12700, 19050)),
               '<a:effectStyle><a:effectLst/></a:effectStyle>' * 3, fill3))
    pkg.put('ppt/slides/slide1.xml', slide_xml(title_slide=True))
    pkg.put('ppt/slides/_rels/slide1.xml.rels',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="%s">'
            '<Relationship Id="rId1" Type="%sslideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
            '</Relationships>' % (NS_REL, RT))
    return pkg


# ---------------------------------------------------------------- self-test

def selftest(check):
    """CHECK(name, got, want) for each case."""
    import tempfile
    # Excel: references, formulas, General format
    check('col names', [col_name(i) for i in (0, 25, 26, 701, 702)], ['A', 'Z', 'AA', 'ZZ', 'AAA'])
    check('col index', [col_index(x) for x in ('A', 'Z', 'AA', 'ZZ', 'AAA')], [0, 25, 26, 701, 702])
    check('shift', shift_formula('A1+$B$2+C$3*SUM(D4:E5)+Sheet2!F6', 2, 1), 'B3+$B$2+D$3*SUM(E6:F7)+Sheet2!G8')
    check('shift keeps names', shift_formula('LOG10(A1)', 1, 0), 'LOG10(A2)')
    check('general', [general_number(x) for x in (3.0, 0.1 + 0.2, 1 / 3, 1e12, -2.5, 123456789012.0)],
          ['3', '0.3', '0.3333333333', '1.00000E+12', '-2.5', '1.23457E+11'])
    with tempfile.TemporaryDirectory() as tmp:
        wb = Workbook()
        for ref, text in (('A1', '2'), ('A2', '3'), ('A3', '=A1*A2+1'), ('B1', 'Total'), ('B2', '=SUM(A1:A3)'),
                          ('B3', '=AVERAGE(A1:A3)'), ('C1', '=IF(A3>5,"big","small")'), ('C2', '=B1&" "&A1'),
                          ('C3', '=1/0'), ('D1', '=-2^2'), ('D2', '=10%+1'), ('D3', '=ROUND(2.345,2)'),
                          ('E1', '=COUNTIF(A1:A3,">2")'), ('E2', '=SUMIF(A1:A3,"<3")'), ('E3', '=E3+1'),
                          ('F1', '1,234.5'), ('F2', 'TRUE'), ('F3', '=MAX(A1:A3)-MIN(A1:A3)'),
                          ('G1', '=UNKNOWNFN(A1)'), ('G2', '=LEN("héllo")'), ('G3', '=LOG10(1000)')):
            r, c = parse_cell(ref)
            wb.set_entry(0, r, c, text)
        got = {ref: wb.display(0, *parse_cell(ref)) for ref in ('A3', 'B2', 'B3', 'C1', 'C2', 'C3', 'D1', 'D2', 'D3',
                                                                'E1', 'E2', 'E3', 'F1', 'F2', 'F3', 'G1', 'G2', 'G3')}
        check('formulas', got, {'A3': '7', 'B2': '12', 'B3': '4', 'C1': 'big', 'C2': 'Total 2', 'C3': '#DIV/0!',
                                'D1': '4', 'D2': '1.1', 'D3': '2.35', 'E1': '2', 'E2': '2', 'E3': '#REF!',
                                'F1': '1234.5', 'F2': 'TRUE', 'F3': '5', 'G1': '#NAME?', 'G2': '5', 'G3': '3'})
        check('entry', (wb.entry(0, 2, 0), wb.entry(0, 0, 0)), ('=A1*A2+1', '2'))
        wb.add_sheet()
        wb.set_entry(1, 0, 0, '=Sheet1!B2*2')
        wb.rename_sheet(0, 'Data')
        check('sheet ref renamed', (wb.display(1, 0, 0), wb.entry(1, 0, 0)), ('24', '=Data!B2*2'))
        wb.rename_sheet(0, 'My data')
        check('sheet ref quoted', wb.entry(1, 0, 0), "='My data'!B2*2")
        wb.rename_sheet(0, 'Data')
        x = os.path.join(tmp, 'b.xlsx')
        wb.save(x)
        wb2 = Workbook(x)
        wb2.evaluate()
        check('xlsx round trip', ([s.name for s in wb2.sheets], wb2.display(0, 2, 0), wb2.entry(0, 1, 1),
                                  wb2.display(0, 0, 1), wb2.display(0, 1, 5), wb2.display(1, 0, 0)),
              (['Data', 'Sheet2'], '7', '=SUM(A1:A3)', 'Total', 'TRUE', '24'))
        with zipfile.ZipFile(x) as z:
            names = z.namelist()
            wbx = z.read('xl/workbook.xml')
        check('xlsx parts', ('xl/worksheets/sheet2.xml' in names, b'fullCalcOnLoad="1"' in wbx,
                             b'name="Data"' in wbx), (True, True, True))
        # a workbook written the way Excel does: shared strings, shared formulas, a date style, calcChain
        y = os.path.join(tmp, 'excel.xlsx')
        with zipfile.ZipFile(y, 'w') as z:
            z.writestr('[Content_Types].xml', '<Types xmlns="%s"><Override PartName="/xl/calcChain.xml" '
                       'ContentType="x"/></Types>' % NS_CT)
            z.writestr('_rels/.rels', '<Relationships xmlns="%s"><Relationship Id="rId1" Type="%sofficeDocument" '
                       'Target="xl/workbook.xml"/></Relationships>' % (NS_REL, RT))
            z.writestr('xl/workbook.xml', '<workbook xmlns="%s" xmlns:r="%s" xmlns:mc="http://schemas.'
                       'openxmlformats.org/markup-compatibility/2006" xmlns:x15="http://schemas.microsoft.com/office/'
                       'spreadsheetml/2010/11/main" mc:Ignorable="x15"><sheets><sheet name="One" sheetId="1" '
                       'r:id="rId1"/></sheets><definedNames/></workbook>' % (NS_S, NS_R))
            z.writestr('xl/_rels/workbook.xml.rels', '<Relationships xmlns="%s"><Relationship Id="rId1" '
                       'Type="%sworksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" '
                       'Type="%ssharedStrings" Target="sharedStrings.xml"/><Relationship Id="rId3" Type="%sstyles" '
                       'Target="styles.xml"/><Relationship Id="rId4" Type="%scalcChain" Target="calcChain.xml"/>'
                       '</Relationships>' % (NS_REL, RT, RT, RT, RT))
            z.writestr('xl/sharedStrings.xml', '<sst xmlns="%s"><si><t>Name</t></si><si><r><t>Ri</t></r><r><t>ch'
                       '</t></r></si></sst>' % NS_S)
            z.writestr('xl/styles.xml', '<styleSheet xmlns="%s"><numFmts><numFmt numFmtId="164" formatCode="'
                       'yyyy\\-mm\\-dd"/></numFmts><cellXfs><xf numFmtId="0"/><xf numFmtId="14"/><xf numFmtId="164"'
                       '/></cellXfs></styleSheet>' % NS_S)
            z.writestr('xl/calcChain.xml', '<calcChain xmlns="%s"/>' % NS_S)
            z.writestr('xl/worksheets/sheet1.xml', '<worksheet xmlns="%s" xmlns:x14ac="http://schemas.microsoft.com/'
                       'office/spreadsheetml/2009/9/ac" xmlns:mc="http://schemas.openxmlformats.org/markup-'
                       'compatibility/2006" mc:Ignorable="x14ac"><dimension ref="A1:C3"/><sheetData>'
                       '<row r="1" x14ac:dyDescent="0.25"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c>'
                       '<c r="C1" s="1"><v>45000</v></c></row><row r="2"><c r="A2"><v>1</v></c><c r="B2"><f t="shared" '
                       'ref="B2:B3" si="0">A2*10</f><v>10</v></c><c r="C2" s="2"><v>45000.5</v></c></row><row r="3">'
                       '<c r="A3"><v>2</v></c><c r="B3"><f t="shared" si="0"/><v>20</v></c></row></sheetData>'
                       '<pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3"/>'
                       '</worksheet>' % NS_S)
        wb = Workbook(y)
        wb.evaluate()
        check('xlsx read', (wb.display(0, 0, 0), wb.display(0, 0, 1), wb.display(0, 0, 2), wb.entry(0, 2, 1),
                            wb.display(0, 2, 1), wb.display(0, 1, 2)),
              ('Name', 'Rich', '3/15/2023', '=A3*10', '20', '3/15/2023 12:00'))
        wb.set_entry(0, 2, 0, '5')
        check('shared formula follows', wb.display(0, 2, 1), '50')
        wb.save(y)
        with zipfile.ZipFile(y) as z:
            names = z.namelist()
            sheet = z.read('xl/worksheets/sheet1.xml')
            wbx = z.read('xl/workbook.xml')
            rels = z.read('xl/_rels/workbook.xml.rels')
        check('xlsx kept', (b'mc:Ignorable="x14ac"' in sheet, b'x14ac:dyDescent' in sheet, b'pageMargins' in sheet,
                            b'mc:Ignorable="x15"' in wbx, b'<definedNames/><calcPr fullCalcOnLoad="1"/>' in wbx,
                            'xl/calcChain.xml' in names, b'calcChain' in rels, b'<f>A3*10</f>' in sheet,
                            b'<dimension ref="A1:C3"' in sheet),
              (True, True, True, True, True, False, False, True, True))
        check('xlsx reread', Workbook(y).display(0, 2, 1), '50')

        # Word
        d = WordDoc()
        d.blocks = [
            {'kind': 'p', 'style': None, 'heading': 1, 'align': 'left', 'list': '', 'level': 0, 'numId': None,
             'ppr': None, 'runs': [{'text': 'Title here', 'b': True, 'i': False, 'u': False, 'size': 32,
                                    'color': '2F5496', 'font': 'Calibri'}]},
            {'kind': 'p', 'style': None, 'heading': 0, 'align': 'center', 'list': '', 'level': 0, 'numId': None,
             'ppr': None, 'runs': [{'text': 'Plain ', 'b': False, 'i': False, 'u': False, 'size': 22,
                                    'color': None, 'font': 'Calibri'},
                                   {'text': 'bold\tand\nnext', 'b': True, 'i': True, 'u': True, 'size': 28,
                                    'color': 'FF0000', 'font': 'Calibri'}]},
            {'kind': 'p', 'style': None, 'heading': 0, 'align': 'left', 'list': 'bullet', 'level': 1, 'numId': None,
             'ppr': None, 'runs': [{'text': 'point', 'b': False, 'i': False, 'u': False, 'size': 22,
                                    'color': None, 'font': 'Calibri'}]}]
        x = os.path.join(tmp, 'a.docx')
        d.save(x)
        d2 = WordDoc(x)
        b = d2.blocks
        check('docx round trip', (len(b), b[0]['heading'], b[0]['style'], b[0]['runs'][0]['b'],
                                  b[1]['align'], [r['text'] for r in b[1]['runs']], b[1]['runs'][1]['b'],
                                  b[1]['runs'][1]['size'], b[1]['runs'][1]['color'], b[1]['runs'][1]['u'],
                                  b[2]['list'], b[2]['level']),
              (3, 1, 'Heading1', True, 'center', ['Plain ', 'bold\tand\nnext'], True, 28, 'FF0000', True,
               'bullet', 1))
        with zipfile.ZipFile(x) as z:
            doc = z.read('word/document.xml')
            names = z.namelist()
        check('docx heading has no run size', (b'<w:sz' in doc.split(b'Title here')[0].split(b'<w:p>')[-1],
                                               'word/numbering.xml' in names), (False, True))
        d2.blocks[2]['list'] = 'number'
        d2.save(x)
        check('docx list kind', WordDoc(x).blocks[2]['list'], 'number')
        # a document as Word writes it: mc:Ignorable prefixes, a table, a picture, a hyperlink
        y = os.path.join(tmp, 'word.docx')
        W14 = 'http://schemas.microsoft.com/office/word/2010/wordml'
        with zipfile.ZipFile(y, 'w') as z:
            z.writestr('[Content_Types].xml', '<Types xmlns="%s"/>' % NS_CT)
            z.writestr('_rels/.rels', '<Relationships xmlns="%s"><Relationship Id="rId1" Type="%sofficeDocument" '
                       'Target="word/document.xml"/></Relationships>' % (NS_REL, RT))
            z.writestr('word/document.xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n'
                       '<w:document xmlns:wpc="http://schemas.microsoft.com/office/word/2010/wordprocessingCanvas" '
                       'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" xmlns:w="%s" '
                       'xmlns:r="%s" xmlns:w14="%s" mc:Ignorable="w14 wp14"><w:body><w:p w14:paraId="1">'
                       '<w:hyperlink r:id="rId9"><w:r><w:t>link</w:t></w:r></w:hyperlink><w:r><w:rPr><w:b/>'
                       '</w:rPr><w:t xml:space="preserve"> text</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p><w:r>'
                       '<w:t>cell</w:t></w:r></w:p></w:tc></w:tr></w:tbl><w:p><w:r><w:drawing/></w:r><w:r><w:t>pic'
                       '</w:t></w:r></w:p><w:sectPr><w:pgSz w:w="11906" w:h="16838"/></w:sectPr></w:body>'
                       '</w:document>' % (NS_CT and NS_W, NS_R, W14))
        d = WordDoc(y)
        check('docx read', ([bl['kind'] for bl in d.blocks], [r['text'] for r in d.blocks[0]['runs']],
                            d.blocks[1]['text'], d.blocks[2]['what']),
              (['p', 'kept', 'kept'], ['link', ' text'], 'cell', 'Picture'))
        d.blocks[0]['runs'][0]['text'] = 'changed'
        d.save(y)
        with zipfile.ZipFile(y) as z:
            doc = z.read('word/document.xml')
        check('docx kept', (b'mc:Ignorable="w14 wp14"' in doc, b'xmlns:wpc=' in doc, b'<w:tbl>' in doc,
                            b'<w:drawing' in doc, b'w:w="11906"' in doc, b'changed' in doc, len(re.findall(rb'<w:body\b', doc))),
              (True, True, True, True, True, True, 1))
        check('docx reread', WordDoc(y).plain_text(), 'changed text\ncell\npic')

        # PowerPoint
        s = Slides()
        check('pptx new', (len(s.slides), [sh['ph'] for sh in s.slides[0]['shapes']], s.size),
              (1, ['ctrTitle', 'subTitle'], (12192000, 6858000)))
        title = s.slides[0]['shapes'][0]
        check('pptx inherits', (title['x'], title['w'], title['anchor'], title['paras'][0]['size'],
                                title['paras'][0]['align']), (1524000, 9144000, 'b', 60.0, 'center'))
        s.set_text(0, title['id'], ['Hello'])
        i = s.add_slide(title='Agenda', body='One\n\tTwo')
        s.add_slide()
        s.remove_slide(2)
        x = os.path.join(tmp, 'c.pptx')
        s.save(x)
        s2 = Slides(x)
        sl = s2.slides
        check('pptx round trip', (len(sl), sl[0]['shapes'][0]['paras'][0]['text'],
                                  [p['text'] for p in sl[1]['shapes'][1]['paras']],
                                  [p['level'] for p in sl[1]['shapes'][1]['paras']], sl[1]['shapes'][1]['x'],
                                  sl[1]['shapes'][1]['paras'][1]['size'], sl[1]['bg']),
              (2, 'Hello', ['One', 'Two'], [0, 1], 838200, 24.0, 'FFFFFF'))
        s2.move_slide(1, 0)
        s2.set_text(0, s2.slides[0]['shapes'][0]['id'], ['Agenda 2'])
        s2.save(x)
        s3 = Slides(x)
        with zipfile.ZipFile(x) as z:
            names = z.namelist()
            ct = z.read('[Content_Types].xml')
        check('pptx order', ([sh['paras'][0]['text'] for sh in (sl['shapes'][0] for sl in s3.slides)],
                             len([n for n in names if n.startswith('ppt/slides/slide')]),
                             ct.count(b'presentationml.slide+xml')), (['Agenda 2', 'Hello'], 2, 2))


if __name__ == '__main__':
    import sys
    failed = []

    def check(name, got, want):
        if got != want:
            failed.append(name)
            print('FAIL %s: got %r, want %r' % (name, got, want))
    selftest(check)
    print('selftest: %d checks failed' % len(failed))
    sys.exit(1 if failed else 0)
