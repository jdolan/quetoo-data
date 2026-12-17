"""
Reads and writes an aircraft's parts, the top-level "parts" of its model's aircraft.json
(target/aces/models/aircraft/<model>/aircraft.json), for the scripts that lift parts out of an
airframe: acparts.py, acwheels.py, acbreak.py, xp2obj.py and fbx2obj.py. The format is
aces-sources' plans/aircraft-json.md; the client game reads the parts by Cg_ReadParts, in quetoo's
src/cgame/aces/cg_parts.c.

aircraft.json is JSON as the game reads it, Objectively's: standard JSON, plus // and /* */
comments, and optional and trailing commas. It is written by hand, with comments, so no script
writes the whole file back: the text of its top-level "parts" alone is replaced, found by a
tokenizer that skips strings and comments, and every other byte of the file is kept. A file without
"parts" gains them before its closing brace; parts that are empty are taken out of it.

Parts are written as aces-sources' scripts/aircraft_json.py writes them: an object to a part, on one
line where it fits in 110 columns and wrapped where it does not, two spaces in from the array that
holds it, its vectors inline, and the parts nested in it in its own "parts". A part's keys:

  name     the part's name
  model    its OBJ, in the model's directory; omitted for a part that only turns the parts nested in it
  driver   elevator, aileron, rudder or wheels
  break    left, right or tail: a structure, which nests in no part
  pivot    [x, y, z] in the airframe's coordinates (x toward the nose, y toward the left wing, z up)
  axis     [x, y, z]
  travel   [[input, degrees], ...], the input rising: what parts.cfg's flat "table" was
  rest     a structure's height above its lowest point, in metres
  radius   the wheels' tyres', or a structure's reach from its pivot, in metres
  fixed    true for a part that stays on when its control is shot away
  hitBoxes [{ "zone": ..., "mins": [...], "maxs": [...] }, ...]
  parts    the parts nested in it, which it turns about its own pivot as well

The scripts work on parts flattened, as parts.cfg held them: depth first, parents before the parts
nested in them, each a dict of its keys with its parent's name as "parent" (None for a part at the
top), and no "parts". flatten() and nest() turn one into the other. A number read keeps its text
(Number), so that parts written back as they were read are written as they were.

Usage: python3 scripts/aces/acjson.py [aircraft.json ...]
  Checks that each file (with none, every aircraft.json of the data) reads, and that its parts,
  written back as they were read, leave it byte for byte as it was. Writes nothing.
"""
import glob, json, os, re, sys
from decimal import Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.dirname(os.path.dirname(HERE))
AIRCRAFT = DATA + '/target/aces/models/aircraft'

# The widest line, and a part's keys in the order they are written; "parts" goes last.
WIDTH = 110
KEYS = ('name', 'model', 'driver', 'break', 'pivot', 'axis', 'travel', 'rest', 'radius', 'fixed', 'hitBoxes')

JSON_NUMBER = re.compile(r'-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][-+]?\d+)?\Z')


class Number(float):
    """A number that is written as the text it was read, or made, with: Number(fmt(x))."""

    def __new__(cls, text):
        n = float.__new__(cls, text)
        n.text = text if isinstance(text, str) else number_text(float(text))
        if not JSON_NUMBER.match(n.text):
            raise ValueError('%r is not a number as JSON writes one' % n.text)
        return n


# ---------------------------------------------------------------------------------------------------
# Reading

TOKEN = re.compile(r'''
    (?P<space>\s+)
  | (?P<line>//[^\n]*)
  | (?P<block>/\*.*?\*/)
  | (?P<string>"(?:[^"\\\n]|\\.)*")
  | (?P<punct>[{}\[\],:])
  | (?P<word>[^\s{}\[\],:"/]+)
''', re.S | re.X)


def line_of(text, pos):
    return text.count('\n', 0, pos) + 1


def tokens(text):
    """Yields the text's tokens, but its space and comments, as (kind, start, end): kind is the
    punctuation itself, 'string', or 'word' (a number, true, false or null)."""
    pos = 0
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            raise ValueError('line %d: %r cannot be read' % (line_of(text, pos), text[pos:pos + 20]))
        kind = m.lastgroup
        if kind == 'punct':
            yield m.group(), m.start(), m.end()
        elif kind in ('string', 'word'):
            yield kind, m.start(), m.end()
        pos = m.end()


def plain(text):
    """The text as standard JSON: its comments blanked, a trailing comma dropped and an omitted one
    given. Its lines stay where they were, so that json's errors say where."""
    out, last, prev = [], 0, None
    toks = list(tokens(text))
    for i, (kind, start, end) in enumerate(toks):
        out.append(re.sub(r'[^\n]', ' ', text[last:start]))
        following = toks[i + 1][0] if i + 1 < len(toks) else None
        if kind == ',' and following in ('}', ']'):
            out.append(' ')
        else:
            if prev in ('string', 'word', '}', ']') and kind in ('string', 'word', '{', '['):
                out.append(',')
            out.append(text[start:end])
        last, prev = end, kind
    out.append(re.sub(r'[^\n]', ' ', text[last:]))
    return ''.join(out)


def loads(text):
    """The text's value, its numbers with fractions or exponents as Numbers."""
    return json.loads(plain(text), parse_float=Number)


def load(path):
    """The file's value and its text."""
    text = open(path).read()
    try:
        return loads(text), text
    except ValueError as e:
        raise ValueError('%s: %s' % (path, e))


class Member:
    """A member of the top-level object: its name, where its key starts, the span of its value, and
    the span of the comma after it, if it has one."""

    def __init__(self, name, key):
        self.name, self.key = name, key
        self.start = self.end = None
        self.comma = None


def members(text):
    """The members of the text's top-level object, in order, and the offset of its opening brace."""
    depth, open_, closed = 0, None, False
    out, member, state, last = [], None, 'key', 0

    def finish():
        if member is not None:
            if member.start is None:
                raise ValueError('line %d: %s has no value' % (line_of(text, member.key), member.name))
            member.end = last
            out.append(member)

    for kind, start, end in tokens(text):
        if closed:
            raise ValueError('line %d: text after the closing brace' % line_of(text, start))
        if depth == 0:
            if kind != '{':
                raise ValueError('line %d: the file is not an object' % line_of(text, start))
            open_, depth = start, 1
        elif depth > 1:
            depth += 1 if kind in ('{', '[') else -1 if kind in ('}', ']') else 0
        elif state == 'key':
            if kind == 'string':
                member, state = Member(json.loads(text[start:end]), start), 'colon'
            elif kind == '}':
                closed, depth = True, 0
            elif kind != ',':
                raise ValueError('line %d: a key was expected' % line_of(text, start))
        elif state == 'colon':
            if kind != ':':
                raise ValueError('line %d: %s has no colon' % (line_of(text, start), member.name))
            state = 'value'
        elif state == 'value':
            if kind in (',', ':', '}', ']'):
                raise ValueError('line %d: %s has no value' % (line_of(text, start), member.name))
            member.start = start
            if kind in ('{', '['):
                depth = 2
            state = 'after'
        else:                                                           # after a value
            if kind == ',':
                finish()
                member.comma = (start, end)
                member, state = None, 'key'
            elif kind == '}':
                finish()
                member, closed, depth = None, True, 0
            elif kind == 'string':                                      # an omitted comma
                finish()
                member, state = Member(json.loads(text[start:end]), start), 'colon'
            else:
                raise ValueError('line %d: a comma was expected' % line_of(text, start))
        last = end
    if not closed:
        raise ValueError('the top-level object is not closed')
    return out, open_


def read_parts(path):
    """The aircraft.json's parts, nested, or none if the file or its parts are absent."""
    if not os.path.exists(path):
        return []
    data, _ = load(path)
    return data.get('parts') or []


def read_flat(path):
    """The aircraft.json's parts, flattened."""
    return flatten(read_parts(path))


def models(flat):
    """The model of each of the flattened parts that has one."""
    return [p['model'] for p in flat if p.get('model')]


# ---------------------------------------------------------------------------------------------------
# Flattened and nested

def flatten(parts, parent=None):
    """The parts depth first, parents before the parts nested in them, each without its "parts" and
    with its parent's name as "parent"."""
    out = []
    for p in parts:
        q = {k: v for k, v in p.items() if k not in ('parts', 'parent')}
        q['parent'] = parent
        out.append(q)
        out += flatten(p.get('parts') or [], p['name'])
    return out


def nest(flat):
    """The flattened parts nested: each in its parent's "parts", which must be given before it, in the
    order they are given. A part's "parent" goes."""
    roots, by_name = [], {}
    for p in flat:
        q = {k: v for k, v in p.items() if k not in ('parent', 'parts')}
        name = q.get('name')
        if not name:
            raise ValueError('a part has no name')
        if name in by_name:
            raise ValueError('%s is given twice' % name)
        by_name[name] = q
        parent = p.get('parent')
        if parent:
            if parent not in by_name:
                raise ValueError('%s\'s parent %s is not a part given before it' % (name, parent))
            by_name[parent].setdefault('parts', []).append(q)
        else:
            roots.append(q)
    return roots


def carry(old, new, keys=('hitBoxes',)):
    """Gives each of the new parts, flattened, the keys of the old part of its name that it lacks, as
    a part made afresh keeps its hit boxes. Returns the names of the old parts whose keys no new part
    took."""
    by_name = {p['name']: p for p in new}
    lost = []
    for p in old:
        held = [k for k in keys if k in p]
        if not held:
            continue
        if p['name'] not in by_name:
            lost.append(p['name'])
            continue
        for k in held:
            by_name[p['name']].setdefault(k, p[k])
    return lost


# ---------------------------------------------------------------------------------------------------
# Writing

def number_text(x):
    if isinstance(x, Number):
        return x.text
    if isinstance(x, int):
        return str(x)
    if x != x or x in (float('inf'), float('-inf')):
        raise ValueError('%r is not a number JSON writes' % x)
    if x == 0:
        return '0'
    if x == int(x) and abs(x) < 1e15:
        return str(int(x))
    s = repr(float(x))
    return format(Decimal(s), 'f') if 'e' in s or 'E' in s else s


def value_text(v):
    """A value, as aircraft_json.py writes one: vectors and pairs inline, an object in braces with
    spaces inside them, and an array of objects in brackets with spaces inside them."""
    if hasattr(v, 'tolist'):                                            # numpy's
        v = v.tolist()
    if v is None:
        return 'null'
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, (int, float)):
        return number_text(v)
    if isinstance(v, dict):
        return '{ ' + ', '.join('%s: %s' % (json.dumps(k), value_text(x)) for k, x in v.items()) + ' }'
    if isinstance(v, (list, tuple)):
        if any(isinstance(x, dict) for x in v):
            return '[ ' + ', '.join(value_text(x) for x in v) + ' ]'
        return '[' + ', '.join(value_text(x) for x in v) + ']'
    raise ValueError('%r is not a value JSON writes' % (v,))


def inline(fields):
    return '{ ' + ', '.join('"%s": %s' % (k, v) for k, v in fields) + ' }'


def wrap(fields, indent, closing):
    """An object's fields over as many lines as WIDTH asks, the last closed by `closing`."""
    pieces = ['"%s": %s' % (k, v) for k, v in fields]
    lines = []
    cur = indent + '{ '
    for i, piece in enumerate(pieces):
        token = piece + (closing if i == len(pieces) - 1 else ',')
        if i and len(cur) + 1 + len(token) > WIDTH:
            lines.append(cur)
            cur = indent + '  ' + token
        else:
            cur += (' ' if i else '') + token
    lines.append(cur)
    return lines


def part_lines(part, indent, comma=''):
    """A part's lines, at the indent, the last ending with `comma`, the parts nested in it after it."""
    for k, v in part.items():
        if k not in KEYS and k != 'parts':
            raise ValueError('%s: %s is not a key of a part' % (part.get('name'), k))
    children = part.get('parts') or []
    boxes = part.get('hitBoxes') or []
    fields = [(k, value_text(part[k])) for k in KEYS if k in part and k != 'hitBoxes']
    end = ' }' + comma
    if not children:
        one = indent + inline(fields + ([('hitBoxes', value_text(boxes))] if boxes else [])) + comma
        if len(one) <= WIDTH:
            return [one]
        if not boxes:
            return wrap(fields, indent, end)
    lines = wrap(fields, indent, ',')
    if boxes:
        closing = ',' if children else end
        line = indent + '  "hitBoxes": ' + value_text(boxes) + closing
        if len(line) <= WIDTH:
            lines.append(line)
        else:
            lines.append(indent + '  "hitBoxes": [')
            for i, box in enumerate(boxes):
                lines.append(indent + '    ' + value_text(box) + (',' if i < len(boxes) - 1 else ''))
            lines.append(indent + '  ]' + closing)
    if children:
        lines.append(indent + '  "parts": [')
        for i, child in enumerate(children):
            lines += part_lines(child, indent + '    ', ',' if i < len(children) - 1 else '')
        lines.append(indent + '  ]' + end)
    return lines


def parts_text(parts, indent='  '):
    """The value of "parts", nested, from its opening bracket to its closing one, for a key at the
    indent. A top-level part is formatted as the last is, and its comma then added, as
    aircraft_json.py's Writer does."""
    lines = ['[']
    for i, part in enumerate(parts):
        item = part_lines(part, indent + '  ')
        if i < len(parts) - 1:
            item[-1] += ','
        lines += item
    lines.append(indent + ']')
    return '\n'.join(lines)


def indent_of(text, pos):
    start = text.rfind('\n', 0, pos) + 1
    lead = text[start:pos]
    return lead if not lead.strip() else '  '


def set_parts(text, parts):
    """The aircraft.json's text with its top-level "parts" replaced by the parts, nested, and every
    other byte as it was: added before the closing brace if it has none, and taken out if the parts
    are empty."""
    nested(parts)
    found, open_ = members(text)
    named = [m for m in found if m.name == 'parts']
    if len(named) > 1:
        raise ValueError('"parts" is given %d times' % len(named))
    member = named[0] if named else None
    indent = indent_of(text, (member or found[-1]).key) if found else '  '

    if member and parts:
        out = text[:member.start] + parts_text(parts, indent) + text[member.end:]
    elif parts:
        value = '"parts": ' + parts_text(parts, indent)
        if not found:
            rest = text[open_ + 1:]
            out = text[:open_ + 1] + '\n' + indent + value + ('' if rest.startswith('\n') else '\n') + rest
        else:
            last = found[-1]
            after = last.comma[1] if last.comma else last.end
            eol = text.find('\n', after)
            eol = len(text) if eol == -1 else eol
            rest = text[after:eol].strip()
            at = eol if not rest or rest.startswith('//') else after
            out = (text[:last.end] + ('' if last.comma else ',') + text[last.end:at] + '\n' + indent + value +
                   (',' if last.comma else '') + text[at:])
    elif member:
        cut = []
        start, end = member.key, member.comma[1] if member.comma else member.end
        line = text.rfind('\n', 0, start) + 1
        if not text[line:start].strip():
            start = line
        eol = text.find('\n', end)
        if eol != -1 and not text[end:eol].strip():
            end = eol + 1
        cut.append((start, end))
        i = found.index(member)
        if not member.comma and i and found[i - 1].comma:
            cut.append(found[i - 1].comma)
        out = text
        for s, e in sorted(cut, reverse=True):
            out = out[:s] + out[e:]
    else:
        return text

    # proof: the parts read back are the parts, and the rest of the file is as it was
    before, after = loads(text), loads(out)
    if canon(after.pop('parts', [])) != canon(parts):
        raise ValueError('the parts written do not read back as they were given')
    before.pop('parts', None)
    if before != after:
        raise ValueError('writing the parts changed more of the file than its parts')
    return out


def canon(v):
    """The value with its vectors as lists and its numbers as floats, to compare."""
    if hasattr(v, 'tolist'):
        v = v.tolist()
    if isinstance(v, dict):
        return {k: canon(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [canon(x) for x in v]
    if v is None or isinstance(v, (bool, str)):
        return v
    return float(v)


def nested(parts):
    """Fails unless the parts are nested, as nest() gives them, and not flattened."""
    for p in parts:
        if 'parent' in p:
            raise ValueError('%s: the parts are flattened; nest() them' % p.get('name'))
        nested(p.get('parts') or [])


def write_parts(path, parts):
    """Writes the parts, nested, into the aircraft.json, replacing its own and keeping every other
    byte. A model with no aircraft.json is given one that holds only its parts, which the game reads
    as an aircraft that it cannot load until its spec is written there."""
    nested(parts)
    if os.path.exists(path):
        text = open(path).read()
    elif parts:
        text = '{\n}\n'
        sys.stderr.write('%s: new, holding only its parts: write its spec there (aces-sources\' '
                         'plans/aircraft-json.md) before the game reads it\n' % path)
    else:
        return
    out = set_parts(text, parts)
    if out != text:
        open(path, 'w').write(out)


def write_flat(path, flat):
    """Writes the parts, flattened, into the aircraft.json in place of its own, as a script that makes
    them afresh does: each keeps the hit boxes of the old part of its name, and those of an old part
    that is not made again are dropped, which it says."""
    lost = carry(read_flat(path), flat)
    if lost:
        print('WARNING: %s: the hit boxes of %s are dropped with them' % (path, ', '.join(lost)))
    write_parts(path, nest(flat))


# ---------------------------------------------------------------------------------------------------
# Directories

def aircraft_json(directory):
    return os.path.join(directory, 'aircraft.json')


def model_of(name, aircraft=AIRCRAFT):
    """The model directory of the aircraft: its aircraft.json's "model", or its own name."""
    path = aircraft_json(os.path.join(aircraft, name))
    if os.path.exists(path):
        data, _ = load(path)
        return data.get('model') or name
    return name


def model_names(names, aircraft=AIRCRAFT):
    """The model directories of the aircraft named, each once, in order; with no names, every
    directory that holds an airframe, <name>/<name>.obj."""
    if not names:
        return sorted(d for d in os.listdir(aircraft) if os.path.isfile('%s/%s/%s.obj' % (aircraft, d, d)))
    out = []
    for name in names:
        model = model_of(name, aircraft)
        if model != name:
            print('%s: its model is %s\'s' % (name, model))
        if model not in out:
            out.append(model)
    return out


# ---------------------------------------------------------------------------------------------------

def check(path):
    """Fails unless the file reads and its parts, written back as read, leave it as it was."""
    data, text = load(path)
    parts = data.get('parts') or []
    out = set_parts(text, parts)
    if out != text:
        a, b = text.splitlines(), out.splitlines()
        line = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        raise ValueError('%s: its parts, written back, differ from line %d' % (path, line + 1))
    if nest(flatten(parts)) != parts:
        raise ValueError('%s: its parts do not flatten and nest back as they were' % path)
    return len(flatten(parts))


def main():
    paths = [a for a in sys.argv[1:] if not a.startswith('--')] or sorted(glob.glob(AIRCRAFT + '/*/aircraft.json'))
    failed = 0
    for path in paths:
        try:
            print('%-60s %2d parts, unchanged' % (os.path.relpath(path, DATA), check(path)))
        except ValueError as e:
            print('acjson: %s' % e)
            failed += 1
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
