"""Text locations in *unpacked* Mariage resources. All offsets are bytes."""
import re
import struct
from collections import defaultdict
from dataclasses import dataclass

from mariage_lz import checksum

VM_MAGIC = bytes.fromhex("01020010 02000010")


def u32(data, offset):
    return struct.unpack_from("<I", data, offset)[0]


@dataclass
class Span:
    start: int
    end: int  # exclusive, before final NUL(s)
    ptr: list
    box: str


def pool_spans(data, base, refs, *, vm=False):
    """Keep all uses of a shared address. Split records only at real pointers."""
    addresses = sorted(refs)
    if any(data[base:addresses[0] if addresses else len(data)]):
        raise ValueError(f"unreferenced pool prefix at {base:#x}")
    for start, stop in zip(addresses, addresses[1:] + [len(data)]):
        if not base <= start < stop <= len(data) or data[stop - 1]:
            raise ValueError(f"invalid pointer boundary {start:#x}..{stop:#x}")
        body = data[start:stop].rstrip(b"\0")
        if vm and b"\0" in body:
            raise ValueError(f"unreferenced VM text after {start:#x}")
        if not vm and (not body or b"\0\0" in body):
            raise ValueError(f"unexpected table delimiter at {start:#x}")
        uses = refs[start]
        yield Span(start, start + len(body), [p for p, _ in uses], uses[0][1])


def vm_group(words, pc):
    """Provisional call-site groups for the marker pass."""
    after = words[pc + 2:pc + 7]
    if after[:1] == (0x74,):
        return "dialogue"
    if after[1:3] == (0xb5, 0x4008) or after[2:4] == (0x135, 0x1041):
        return "choice"
    if after[:2] == (0x75, 0x400b):
        return "notice"
    return "event"


def vm_spans(data):
    base, refs = vm_refs(data)
    return base, list(pool_spans(data, base, refs, vm=True))


def vm_lines(data, start):
    """A string as the patched dialogue handler reads it: the byte before it, if not 0, is the distance to a
    second line (insert.TWO_LINES)."""
    lines = [data[start:data.index(0, start)]]
    if data[start - 1]:
        second = start + data[start - 1]
        lines.append(data[second:data.index(0, second)])
    return lines


def vm_refs(data):
    if data[:8] != VM_MAGIC or len(data) != u32(data, 8) or len(data) % 4:
        raise ValueError("bad VM header")
    if checksum(data[20:]) != u32(data, 12):
        raise ValueError("bad VM checksum")
    base = u32(data, 16)
    if not 10 <= base <= len(data) // 2:
        raise ValueError("bad VM string base")
    refs = defaultdict(list)
    words = struct.unpack_from(f"<{base}H", data)
    for pc, code in vm_ops(words):
        if code[0] & 0xfff == 0x172:
            refs[2 * (base + ((code[0] >> 12) << 16) + code[1])].append((2 * pc, vm_group(words, pc)))
    return 2 * base, refs


def vm_ops(words):
    """(word index, instruction words) through the whole code section."""
    pc, base = 10, len(words)
    while pc < base:
        word = words[pc]
        op, mode = word & 63, word >> 6 & 63
        if op <= 0x16 or op in (0x30, 0x31, 0x36, 0x3f):
            size = 1
        elif op in (0x34, 0x35, 0x37, 0x38, 0x39, 0x3a):
            size = 2
        elif op == 0x32 and mode <= 11:
            size = 3 if mode == 4 else 1 if mode in (7, 8, 9, 11) else 2
        elif op == 0x33 and mode <= 9:
            size = 2 if mode < 4 else 1
        else:
            raise ValueError(f"unknown VM instruction {word:#06x} at word {pc:#x}")
        if pc + size > base:
            raise ValueError("truncated VM instruction")
        yield pc, words[pc:pc + size]
        pc += size


def vm_pages(data):
    """Dialogue boxes: (push addresses of their lines, speaker, voice id or None, shares its box).
    A page the script assembles from alternatives comes back as one page per line, marked as sharing.

    Lines queue up through one script-local call until another call shows them. Its first argument is an index into
    the speakers table (-1 for none), a pushed name ("ptr", address) or a script variable ("var", number)."""
    base = u32(data, 16)
    words = struct.unpack_from(f"<{base}H", data)
    ops = list(vm_ops(words))

    def value(code):
        mode = code[0] >> 6 & 63
        if mode == 11:
            return (code[0] >> 12) - 1
        if mode in (3, 10):
            return struct.unpack("<h", struct.pack("<H", code[1]))[0]
        return ("var", code[1]) if mode < 3 else None

    pages, lines, add, voice, split = [], [], None, None, False
    for i, (pc, code) in enumerate(ops):
        if code[0] & 0xfff == 0x172 and vm_group(words, pc) == "dialogue":
            lines.append(2 * pc)
            add = ops[i + 1][1][1]
        elif code[0] & 63 in (0x37, 0x38, 0x39):
            split |= bool(lines)  # the script picks between lines (gems left, parts left): one page each
        elif code[0] & 63 == 0x34:
            args = code[0] >> 6
            if lines and code[1] != add:
                at, first = ops[i - args]
                speaker = ("ptr", 2 * at) if first[0] & 0xfff == 0x172 else value(first)
                pages += [([p], speaker, voice, True) for p in lines] if split else [(lines, speaker, voice, False)]
                lines, voice, split = [], None, False
            elif not lines and args == 1 and ops[i - 1][1][0] & 0xfff == 0x2b2 and ops[i - 1][1][1] >= 5000:
                voice = value(ops[i - 1][1])
    if lines:
        raise ValueError(f"unshown dialogue at {lines[0]:#x}")
    return pages


def vm_branches(data):
    """{push address of a string: [(variable, value, holds)]}: the tests of a script variable it stands behind.

    `if` is push variable, push value, == or !=, 0x39 to the else part, which the last jump of the first part skips.
    `switch` stores the variable (0x33 mode 7), then compares it: push value, 0x14, 0x38 to the case; 0x37 to the rest."""
    words = struct.unpack_from(f"<{u32(data, 16)}H", data)
    ops = list(vm_ops(words))
    before = {pc + len(code): code for pc, code in ops}
    spans, cases, variable = [], [], None

    def number(code):
        mode = code[0] >> 6 & 63
        return code[1] if mode in (3, 10) else (code[0] >> 12) - 1 if mode == 11 else None

    for i, (pc, code) in enumerate(ops):
        op, last = code[0] & 63, [c for _, c in ops[max(i - 3, 0):i]]
        if code[0] & 0xfff == 0x1f3:
            variable = last[-1][1] if last[-1][0] & 0xfff == 0x32 else None
        elif op == 0x38 and last[-1][0] & 63 == 0x14 and last[-2][0] & 63 == 0x32:
            cases.append((code[1], number(last[-2])))
        elif op == 0x37 and cases:
            starts = sorted({at for at, _ in cases} | {code[1]})
            if variable is not None:
                spans += [(at, starts[starts.index(at) + 1], variable, value, True) for at, value in cases if at < code[1]]
            cases = []
        elif op == 0x39 and last[0][0] & 0xfff == 0x32 and last[1][0] & 63 == 0x32 and last[2][0] & 63 in (0xc, 0xd):
            equal, var, value, other = last[2][0] & 63 == 0xc, last[0][1], number(last[1]), code[1]
            spans.append((pc, other, var, value, equal))
            jump = before.get(other)
            if jump and jump[0] & 63 == 0x37 and jump[1] > other:
                spans.append((other, jump[1], var, value, not equal))
    return {2 * pc: [test for first, end, *test in spans if first <= pc < end and test[1] is not None]
            for pc, code in ops if code[0] & 0xfff == 0x172}


# Source paths relative to USRDIR. One logical table can have multiple copies.
def tables():
    for i, stride in {0: 68, 1: 156, 6: 88, 8: 88, 10: 88, 12: 52,
                      **dict.fromkeys(range(14, 21), 80), 62: 44}.items():
        fields = {0: "name"}
        if i not in (0, 1, 8, 62):
            fields[4] = "description"
        yield f"db{i:02}", [(10, 13, i)], stride, fields
    yield "tutorial", [(2, 1, 0)], 0x418, {0: "page"}
    yield "speakers", [(2, i, 0) for i in (59, 64, 68)], 40, {0: "name"}
    yield "quests", [(2, 63, 0)], 72, {0: "title", 4: "client", 8: "description"}
    yield "credits", [(2, 66, 0)], 20, dict.fromkeys(range(0, 16, 4), "credit")
    # Ten 0x1c-byte speech records in each conversation.
    talk = {i + off: group for i in range(0, 280, 28)
            for off, group in ((4, "speaker"), (12, "line"), (16, "line"))}
    yield "town", [(2, 64, 1)], 280, talk
    for j in range(2):
        yield f"dungeon{j}", [(2, i, 20, j) for i in range(723, 742)], 280, talk
    for i in range(723, 742):
        fields = {0: "area"}
        if i == 723:
            fields.update(dict.fromkeys(range(0x2c, 0x75, 12), "portal"))
        yield f"map{i}", [(2, i, 0)], 176, fields
    yield "bestiary", [(3, 2, 15)], 148, {0: "name", 4: "description"}
    yield "events", [(3, 3, 0)], 28, {0: "title"}
    yield "endings", [(3, 4, 0)], 28, {0: "title"}


def table_spans(data, name, stride, fields):
    start, count = 4, u32(data, 0)
    if name == "tutorial":
        start, count = 0x60, 22
    base = start + count * stride
    if name in ("events", "endings"):
        # Image layout data between the records and the first title.
        base = u32(data, 4)
    refs = defaultdict(list)
    for row in range(count):
        for column, group in fields.items():
            p = start + row * stride + column
            target = u32(data, p)
            if target:
                refs[target].append((p, f"{name}_{group}"))
    return base, list(pool_spans(data, base, refs))


def title_span(data):
    keys, values, count = struct.unpack_from("<III", data, 8)
    for p in range(20, 20 + 16 * count, 16):
        key, fmt, used, capacity, offset = struct.unpack_from("<HHIII", data, p)
        if data[keys + key:].startswith(b"TITLE\0"):
            pos = values + offset
            if (fmt != 0x204 or capacity != 128 or not 1 <= used <= capacity
                    or data.index(0, pos) != pos + used - 1 or any(data[pos + used:pos + capacity])):
                raise ValueError("invalid TITLE slot")
            return Span(pos, pos + used - 1, [p + 12], "xmb")
    raise ValueError("missing SFO title")


# File offsets and virtual addresses for the verified ELF (disc v1.01).
PH0 = 0xc0
RO_START, RO_END = 0x17d7d0, 0x185dc8
PUNCTUATION = range(0x184960, 0x184978, 4)
# Subsequent lines and answer labels are adjacent, with no pointer of their own.
EXTRA_LINES = {0x1802e4: 2, 0x1812a8: 1, 0x182464: 3, 0x182640: 1,
               0x1826ac: 1, 0x182730: 1, 0x183c48: 2, 0x183df8: 1, 0x183ff0: 2}


def relocations(elf):
    """PH0 targets -> direct word or [HI16, LO16] instruction addresses."""
    refs = defaultdict(list)
    pending = []
    for offset, info in struct.iter_unpack("<II", elf[0x19da88:0x19da88 + 0x5f470]):
        if info >> 16:
            continue  # points outside PH0
        kind = info & 255
        segment = info >> 8
        src = offset + (0, 0x199060)[segment]
        word = u32(elf, (PH0, 0x199140)[segment] + offset)
        if kind == 2:
            refs[word].append(src)
        elif kind == 5:
            pending.append((src, word & 65535))
        elif kind == 6:
            low = (word + 32768) % 65536 - 32768
            for hi_src, high in pending:
                refs[(high << 16) + low].append([hi_src, src])
            pending.clear()
    return refs


def system_spans(elf):
    refs = relocations(elf)
    ro = elf[PH0:PH0 + RO_END]
    # ASCII stat labels and menu symbols among the localized strings. Exclude
    # paths, resource names, save identifiers, library and debug format strings.
    starts = {v for v in refs if (0x17e65c <= v <= 0x17e690 or 0x17eb48 <= v <= 0x17eb5c
              or v in (0x17e6a8, 0x17e6b4, 0x17e6d4, 0x17e8f4, 0x17eb44,
                       0x180b70, 0x180cac, 0x181b70, 0x1825c4, 0x1825c8))}
    # Two strings immediately follow binary constants without a leading NUL.
    for m in re.finditer(rb"[^\0]+", ro[RO_START:]):
        pos = RO_START + m.start()
        pos = {0x180f58: 0x180f60, 0x182fd8: 0x182fe8}.get(pos, pos)
        if pos == 0x184f27:  # binary floating-point data
            continue
        raw = ro[pos:RO_START + m.end()]
        if re.search(rb"[\xe2-\xef][\x80-\xbf]{2}", raw):
            raw.decode("utf-8")
            starts.add(pos)
    spans = []
    for pos in sorted(starts):
        if spans and pos < spans[-1].end:
            if refs[pos]:
                raise ValueError(f"interior ELF reference at {pos:#x}")
            continue
        end = ro.index(0, pos)
        for _ in range(EXTRA_LINES.get(pos, 0)):
            end = ro.index(0, end + 1)
        if not refs[pos] and pos not in (0x17ec44, 0x182c4c):
            raise ValueError(f"unresolved ELF string at {pos:#x}")
        if any(refs.get(v) for v in range(pos + 1, end)):
            raise ValueError(f"unexpected interior reference at {pos:#x}")
        box = "punctuation" if pos in PUNCTUATION else "system"
        spans.append(Span(pos, end, refs[pos], box))
    return spans
