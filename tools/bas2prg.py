#!/usr/bin/env python3
"""Minimal Commodore 64 BASIC v2 (.bas) to .prg tokenizer and verifier."""

import re
import struct
import sys
from pathlib import Path

LOAD_ADDR = 0x0801

# Official Commodore 64 BASIC v2 token table ($80 - $CB)
TOKENS = [
    (0x80, "END"), (0x81, "FOR"), (0x82, "NEXT"), (0x83, "DATA"),
    (0x84, "INPUT#"), (0x85, "INPUT"), (0x86, "DIM"), (0x87, "READ"),
    (0x88, "LET"), (0x89, "GOTO"), (0x8A, "RUN"), (0x8B, "IF"),
    (0x8C, "RESTORE"), (0x8D, "GOSUB"), (0x8E, "RETURN"), (0x8F, "REM"),
    (0x90, "STOP"), (0x91, "ON"), (0x92, "WAIT"), (0x93, "LOAD"),
    (0x94, "SAVE"), (0x95, "VERIFY"), (0x96, "DEF"), (0x97, "POKE"),
    (0x98, "PRINT#"), (0x99, "PRINT"), (0x9A, "CONT"), (0x9B, "LIST"),
    (0x9C, "CLR"), (0x9D, "CMD"), (0x9E, "SYS"), (0x9F, "OPEN"),
    (0xA0, "CLOSE"), (0xA1, "GET"), (0xA2, "NEW"), (0xA3, "TAB("),
    (0xA4, "TO"), (0xA5, "FN"), (0xA6, "SPC("), (0xA7, "THEN"),
    (0xA8, "NOT"), (0xA9, "STEP"), (0xAA, "+"), (0xAB, "-"),
    (0xAC, "*"), (0xAD, "/"), (0xAE, "^"), (0xAF, "AND"),
    (0xB0, "OR"), (0xB1, ">"), (0xB2, "="), (0xB3, "<"),
    (0xB4, "SGN"), (0xB5, "INT"), (0xB6, "ABS"), (0xB7, "USR"),
    (0xB8, "FRE"), (0xB9, "POS"), (0xBA, "SQR"), (0xBB, "RND"),
    (0xBC, "LOG"), (0xBD, "EXP"), (0xBE, "COS"), (0xBF, "SIN"),
    (0xC0, "TAN"), (0xC1, "ATN"), (0xC2, "PEEK"), (0xC3, "LEN"),
    (0xC4, "STR$"), (0xC5, "VAL"), (0xC6, "ASC"), (0xC7, "CHR$"),
    (0xC8, "LEFT$"), (0xC9, "RIGHT$"), (0xCA, "MID$"), (0xCB, "GO"),
]

# Match longer keywords first (e.g., PRINT# before PRINT, GOTO before GO)
TOKENS_BY_LEN = sorted(TOKENS, key=lambda item: len(item[1]), reverse=True)
TOKEN_TO_TEXT = {code: text for code, text in TOKENS}


def ascii_to_petscii_byte(ch: str) -> int:
    code = ord(ch)
    if ord("a") <= code <= ord("z"):
        return code - 32  # C64 uppercase/graphics PETSCII
    if 0x20 <= code <= 0x5F:
        return code
    raise ValueError(f"Unsupported character {ch!r} (0x{code:02X}) in BASIC source")


def tokenize_line(text: str) -> bytes:
    out = bytearray()
    i = 0
    n = len(text)
    in_quotes = False
    in_rem = False
    in_data = False

    while i < n:
        ch = text[i]

        if in_rem:
            out.append(ascii_to_petscii_byte(ch))
            i += 1
            continue

        if ch == '"':
            in_quotes = not in_quotes
            out.append(ord('"'))
            i += 1
            continue

        if in_quotes:
            out.append(ascii_to_petscii_byte(ch))
            i += 1
            continue

        if in_data:
            if ch == ":":
                in_data = False
            out.append(ascii_to_petscii_byte(ch))
            i += 1
            continue

        upper_rest = text[i:].upper()
        matched = False
        for token_byte, keyword in TOKENS_BY_LEN:
            if upper_rest.startswith(keyword):
                out.append(token_byte)
                i += len(keyword)
                if token_byte == 0x8F:  # REM
                    in_rem = True
                elif token_byte == 0x83:  # DATA
                    in_data = True
                matched = True
                break

        if not matched:
            out.append(ascii_to_petscii_byte(ch))
            i += 1

    return bytes(out)


def compile_bas_to_prg(src: str) -> bytes:
    prg = bytearray(struct.pack("<H", LOAD_ADDR))
    addr = LOAD_ADDR
    prev_line_no = -1

    for raw_line in src.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        m = re.match(r"^(\d+)\s?(.*)$", line)
        if not m:
            raise ValueError(f"Missing line number: {raw_line!r}")
        line_no = int(m.group(1))
        body = m.group(2)
        if not (0 <= line_no <= 63999):
            raise ValueError(f"Line number out of range (0-63999): {line_no}")
        if line_no <= prev_line_no:
            raise ValueError(f"Line numbers must be strictly increasing: {line_no} after {prev_line_no}")
        prev_line_no = line_no

        tokenized = tokenize_line(body)
        # 2 (next ptr) + 2 (line no) + len(tokenized) + 1 (null terminator)
        next_addr = addr + 4 + len(tokenized) + 1
        prg.extend(struct.pack("<HH", next_addr, line_no))
        prg.extend(tokenized)
        prg.append(0x00)
        addr = next_addr

    # End-of-program null next-line pointer
    prg.extend(b"\x00\x00")
    return bytes(prg)


def detokenize_prg(data: bytes) -> list[str]:
    if len(data) < 4:
        raise ValueError("PRG too short")
    load_addr = struct.unpack_from("<H", data, 0)[0]
    if load_addr != LOAD_ADDR:
        raise ValueError(f"Unexpected load address: 0x{load_addr:04X}")

    lines = []
    offset = 2
    addr = load_addr
    while offset + 2 <= len(data):
        next_addr = struct.unpack_from("<H", data, offset)[0]
        if next_addr == 0:
            break
        line_no = struct.unpack_from("<H", data, offset + 2)[0]
        pos = offset + 4
        chars = []
        in_quotes = False
        while pos < len(data) and data[pos] != 0:
            b = data[pos]
            if b == ord('"'):
                in_quotes = not in_quotes
                chars.append('"')
            elif not in_quotes and b in TOKEN_TO_TEXT:
                chars.append(TOKEN_TO_TEXT[b])
            else:
                chars.append(chr(b))
            pos += 1
        expected_next = addr + (pos - offset) + 1
        if next_addr != expected_next:
            raise ValueError(
                f"Broken link pointer on line {line_no}: got 0x{next_addr:04X}, expected 0x{expected_next:04X}"
            )
        lines.append(f"{line_no} {''.join(chars)}")
        addr = next_addr
        offset = pos + 1
    return lines


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(f"Usage: {argv[0]} <input.bas> <output.prg> [--verify]", file=sys.stderr)
        return 1

    in_path = Path(argv[1])
    out_path = Path(argv[2])
    verify = "--verify" in argv[3:]

    src = in_path.read_text(encoding="utf-8")
    prg = compile_bas_to_prg(src)
    out_path.write_bytes(prg)

    if verify:
        detok = detokenize_prg(prg)
        orig = [l.strip() for l in src.splitlines() if l.strip()]
        if len(detok) != len(orig):
            print(f"Verification failed: line count {len(detok)} != {len(orig)}", file=sys.stderr)
            return 1
        for a, b in zip(orig, detok):
            if a.upper() != b.upper():
                print(f"Verification mismatch:\n  SRC: {a}\n  PRG: {b}", file=sys.stderr)
                return 1
        print(f"Built & verified {out_path} ({len(prg)} bytes, {len(detok)} BASIC lines)")
    else:
        print(f"Built {out_path} ({len(prg)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
