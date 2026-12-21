"""LIBCOMP's compiled libraries: one container, two programs.

LIBCOMP, ULTImate Technology's library compiler (V4.21, 1989), compiles DDF
shape text for Ultiboard and SCH symbol text for Ulticap into the same
container: the signature "ULTImate-LIB", an index of 22-byte slots, and per
slot the record's text without its *S<name> line. Ultiboard's shape
libraries are these; so are the Ulticap libraries that OrCAD's converter
(ORCL2UC, then LIBCOMP) made. Ulticap's own DOS libraries use another,
binary format with "ULTImate LIB" (a space) -- kiuc_lib reads those.

The header cannot tell the two programs apart; the records can. A shape
record starts with a text descriptor of six integers, a symbol record with
its width and height: two integers. See FILEFORMAT_ULTIBOARD_LIB_TEC.md
and FILEFORMAT_ULTICAP_LIB.md.
"""

import re
from typing import Iterator, Optional, Tuple

SIGNATURE = b'ULTImate-LIB\0'
INDEX_AT = 0x14
SLOT = 22                       # bytes per index slot
NAME_AT, NAME_LEN = 9, 13       # in a slot: the name, zero-terminated

ULTIBOARD = 'ultiboard'
ULTICAP = 'ulticap'

_SAMPLE = 16                    # records looked at to tell the program
_SHAPE_LINE = re.compile(r'\s*-?\d+(\s+-?\d+){5}\s*')
_SYMBOL_LINE = re.compile(r'\s*-?\d+\s+-?\d+\s*')


def has_signature(data: bytes) -> bool:
    return data[:len(SIGNATURE)] == SIGNATURE


def records(data: bytes) -> Iterator[Tuple[str, Optional[str]]]:
    """(name, text) of each slot in use, in index order: the text with LF
    line ends and without the zero byte; None when it lies outside the file.
    Stops where the index runs past the end of the file."""
    if len(data) < INDEX_AT:
        return
    slots = int.from_bytes(data[0x10:0x12], 'little')
    for i in range(slots):
        at = INDEX_AT + i * SLOT
        if at + SLOT > len(data):
            return
        if not int.from_bytes(data[at:at + 2], 'little'):
            continue
        offset = int.from_bytes(data[at + 2:at + 6], 'little')
        length = int.from_bytes(data[at + 6:at + 8], 'little')
        name = data[at + NAME_AT:at + NAME_AT + NAME_LEN].split(b'\0')[0].decode('cp437')
        if offset + length > len(data):
            yield name, None
            continue
        text = data[offset:offset + length].rstrip(b'\0').decode('cp437')
        yield name, text.replace('\r\n', '\n').rstrip('\n')


def record_kind(text: Optional[str]) -> Optional[str]:
    """ULTIBOARD for a shape record, ULTICAP for a symbol record, None when
    the first line is neither (a damaged slot)."""
    if not text:
        return None
    first = text.split('\n', 1)[0]
    if _SHAPE_LINE.fullmatch(first):
        return ULTIBOARD
    if _SYMBOL_LINE.fullmatch(first):
        return ULTICAP
    return None


def content_kind(data: bytes) -> Optional[str]:
    """Which program a LIBCOMP library is for, by the majority of its first
    records (a damaged slot gets no vote); None when no record tells, or
    when the data has no LIBCOMP signature."""
    if not has_signature(data):
        return None
    votes = {ULTIBOARD: 0, ULTICAP: 0}
    seen = 0
    for _name, text in records(data):
        kind = record_kind(text)
        if kind:
            votes[kind] += 1
        seen += 1
        if seen == _SAMPLE:
            break
    if votes[ULTIBOARD] == votes[ULTICAP]:
        return None
    return ULTIBOARD if votes[ULTIBOARD] > votes[ULTICAP] else ULTICAP


def file_content_kind(path) -> Optional[str]:
    """content_kind of a file; None when it cannot be read."""
    try:
        with open(path, 'rb') as f:
            return content_kind(f.read())
    except OSError:
        return None


__all__ = ['SIGNATURE', 'ULTIBOARD', 'ULTICAP', 'content_kind', 'file_content_kind',
           'has_signature', 'record_kind', 'records']
