"""A very small exchange as a Solana program, assembled here byte by byte, so that tests can run real swaps in a real Solana VM.

It is loaded at Jupiter's address and takes its arguments in the same order as Jupiter's route instruction:
8 bytes name, in_amount u64, quoted_out u64, slippage u16, fee u8. It moves in_amount from the trader to the pool and quoted_out
back, with two calls to the real SPL token program. The pool lets the trader take its tokens with an SPL approval.

Accounts: 0 trader source, 1 pool target, 2 pool source, 3 trader target, 4 trader (signer), 5 token program."""

import struct

TOKEN_ACCOUNT, EMPTY = 10504, 10336                 # size of a serialised account with 165 and with 0 bytes of data
AT = [8 + i * TOKEN_ACCOUNT for i in range(4)] + [8 + 4 * TOKEN_ACCOUNT, 8 + 4 * TOKEN_ACCOUNT + EMPTY]


def _op(code: int, dst: int = 0, src: int = 0, off: int = 0, imm: int = 0) -> bytes:
    return struct.pack("<BBhI", code, src << 4 | dst, off, imm & 0xFFFFFFFF)


CALL = _op(0x85, 0, 1, imm=-1)                      # the loader puts in the system call named by the relocation


def _text() -> bytes:
    out = [_op(0xBF, 6, 1)]                                                       # r6 = input

    def store(off: int, reg: int, size: int = 8) -> None:
        out.append(_op(0x7B if size == 8 else 0x73, 10, reg, off))

    def store_ptr(off: int, base: int, add: int) -> None:                          # [r10+off] = base + add
        out.extend([_op(0xBF, 2, base), _op(0x07, 2, imm=add)])
        store(off, 2)

    def store_imm(off: int, value: int, size: int = 8) -> None:
        out.append(_op(0xB7, 2, imm=value))
        store(off, 2, size)
    last = AT[5]                                                                   # r7 = instruction data behind the last account
    out += [_op(0x79, 7, 6, last + 80 if last + 80 < 32768 else 0)] if last + 80 < 32768 else \
        [_op(0xBF, 8, 6), _op(0x07, 8, imm=last + 80), _op(0x79, 7, 8, 0)]
    out += [_op(0x07, 7, imm=88 + 10240 + 7), _op(0x57, 7, imm=-8), _op(0x07, 7, imm=8 + 8 + last), _op(0x0F, 7, 6)]
    infos = -400
    for i in range(5):                                                             # SolAccountInfo[5]
        o, a = infos + 56 * i, AT[i]
        store_ptr(o, 6, a + 8)
        store_ptr(o + 8, 6, a + 72)
        store_imm(o + 16, 165 if i < 4 else 0)
        store_ptr(o + 24, 6, a + 88)
        store_ptr(o + 32, 6, a + 40)
        store_imm(o + 40, 0)
        store_imm(o + 48, 1 if i == 4 else 0, 1)
        store_imm(o + 49, 1, 1)
        store_imm(o + 50, 0, 1)
    for source, target, amount_at in ((0, 1, 8), (2, 3, 16)):
        metas, data, ix = -480, -500, -560
        for n, (i, writable, signer) in enumerate(((source, 1, 0), (target, 1, 0), (4, 0, 1))):
            store_ptr(metas + 16 * n, 6, AT[i] + 8)
            store_imm(metas + 16 * n + 8, writable, 1)
            store_imm(metas + 16 * n + 9, signer, 1)
        store_imm(data, 3, 1)                                                      # SPL token: Transfer
        out.append(_op(0x79, 2, 7, amount_at))
        store(data + 1, 2)
        store_ptr(ix, 6, AT[5] + 8)
        store_ptr(ix + 8, 10, metas)
        store_imm(ix + 16, 3)
        store_ptr(ix + 24, 10, data)
        store_imm(ix + 32, 9)
        out += [_op(0xBF, 1, 10), _op(0x07, 1, imm=ix), _op(0xBF, 2, 10), _op(0x07, 2, imm=infos), _op(0xB7, 3, imm=5),
                _op(0xB7, 4, imm=0), _op(0xB7, 5, imm=0), CALL]
    out += [_op(0xB7, 0, imm=0), _op(0x95)]
    return b"".join(out)


def elf() -> bytes:
    """A shared object with the few sections that Solana's loader reads."""
    text = _text()
    calls = [i for i in range(0, len(text), 8) if text[i:i + 8] == CALL]
    names = ["", ".text", ".dynsym", ".dynstr", ".rel.dyn", ".dynamic", ".shstrtab"]
    strtab = b"\0".join(n.encode() for n in names) + b"\0"
    symbol = b"\0sol_invoke_signed_c\0"
    start = 64 + 56
    rel = b"".join(struct.pack("<QQ", start + i, 1 << 32 | 10) for i in calls)
    parts, at = {}, start
    contents = {".text": text, ".dynsym": bytes(24) + struct.pack("<IBBHQQ", 1, 0x10, 0, 0, 0, 0), ".dynstr": symbol, ".rel.dyn": rel,
                ".dynamic": bytes(16 * 7), ".shstrtab": strtab}
    for n, c in contents.items():
        parts[n], at = at, (at + len(c) + 7) & ~7
    contents[".dynamic"] = b"".join(struct.pack("<QQ", *x) for x in (
        (17, parts[".rel.dyn"]), (18, len(rel)), (19, 16), (6, parts[".dynsym"]), (5, parts[".dynstr"]), (10, len(symbol)), (0, 0)))
    kinds = {".text": (1, 6, 0, 0), ".dynsym": (11, 2, 3, 24), ".dynstr": (3, 2, 0, 0), ".rel.dyn": (9, 2, 2, 16), ".dynamic": (6, 2, 3, 16), ".shstrtab": (3, 0, 0, 0)}
    head = b"\x7fELF\x02\x01\x01" + bytes(9) + struct.pack("<HHIQQQIHHHHHH", 3, 247, 1, start, 64, at, 0, 64, 56, 1, 64, len(names), 6)
    out = head + struct.pack("<IIQQQQQQ", 1, 5, start, start, start, at - start, at - start, 0x1000)
    for n, c in contents.items():
        out = out.ljust(parts[n], b"\0") + c
    out = out.ljust(at, b"\0") + bytes(64)
    for n in names[1:]:
        kind, flags, link, entry = kinds[n]
        out += struct.pack("<IIQQQQIIQQ", strtab.index(n.encode() + b"\0"), kind, flags, parts[n] if flags else 0, parts[n], len(contents[n]), link, 0, 8, entry)
    return out
