"""Takes a finished .xex apart for xex_run: its image, as the console's loader makes it, its imports and its names. Checks the file's own sums on the way."""
import hashlib, struct, sys
xex, elf, table, out = sys.argv[1:5]; d = open(xex, "rb").read(); U = lambda o: struct.unpack_from(">I", d, o)[0]
assert d[:4] == b"XEX2"; flags, head, _, sec, count = struct.unpack_from(">5I", d, 4); opt = {U(24 + i * 8): U(28 + i * 8) for i in range(count)}
size = U(sec + 4); base = opt[0x10201]; entry = opt[0x10100]; ff = opt[0x3FF]; n = U(ff); enc, comp = struct.unpack_from(">HH", d, ff + 4); assert (enc, comp) == (0, 1)
img = bytearray(); at = head
for i in range((n - 8) // 8): a, z = struct.unpack_from(">II", d, ff + 8 + i * 8); img += d[at:at + a] + bytes(z); at += a
assert at == len(d), "bytes left over"; img += bytes(size - len(img)); assert hashlib.sha1(d[sec + 0x17C:head] + d[:sec + 8]).digest() == d[sec + 0x164:sec + 0x178], "header sum"
pages = U(sec + 0x180); kinds = []; p = 0; digest = d[sec + 0x114:sec + 0x128]
for i in range(pages):
    o = sec + 0x184 + i * 24; w = U(o); c = w >> 4; kinds.append((base + p, c << 16, w & 15)); body = bytes(img[p:p + (c << 16)]); assert hashlib.sha1(body + d[o:o + 24]).digest() == digest, f"page sum {i}"; digest = d[o + 4:o + 24]; p += c << 16
assert p == size; e = open(elf, "rb").read(); eh = struct.unpack_from(">16sHHIIIIIHHHHHH", e); sh = [struct.unpack_from(">10I", e, eh[6] + i * eh[11]) for i in range(eh[12])]; names = sh[eh[13]][4]; nm = lambda o, b: e[b + o:e.index(b"\0", b + o)].decode()
imports = []; words = {}
for ln in open(table):
    f = ln.split("#")[0].split()
    if len(f) >= 3: words[(f[0], int(f[1], 16))] = f[2]
for s in sh:
    t = nm(s[0], names)
    if t == ".xsdk.imports":
        for k in range(0, s[5], 32): slot, thunk, o, _ = struct.unpack_from(">4I", e, s[4] + k); lib = e[s[4] + k + 16:s[4] + k + 32].split(b"\0")[0].decode(); imports.append((slot, thunk, o, words[(lib, o)]))
code = [k[0] for k in kinds if k[2] == 1]; text = (code[0], code[-1] + 0x10000 - code[0]); data = next(k for k in kinds if k[2] == 2)
open(out + "/image", "wb").write(struct.pack(">III", base, size, entry) + img); open(out + "/imports", "w").write(f"{text[0]:x} {text[0] + text[1]:x} {data[0]:x}\n" + "".join("%x %x %x %s\n" % i for i in imports))
i = opt[0x103FF]; print(f"{xex}: image {base:#x}, {size >> 10} KB, start {entry:#x}, stack {opt[0x20200]:#x}, title {U(opt[0x40006] + 12):08X}, {len(imports)} imports, all sums right")
