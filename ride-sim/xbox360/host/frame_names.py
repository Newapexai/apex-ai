"""Which compiled shader lies where in a picture saved by xex_run (shot=). usage: frame_names.py FRAME ride360_shaders.h > NAMES"""
import re, struct, sys
import numpy as np
f = open(sys.argv[1], 'rb'); h = struct.unpack('<6I', f.read(24)); f.seek(24 + 0x8000 * 4); log = np.frombuffer(f.read(h[4] * 12), '<u4').reshape(-1, 3); d = f.read(); mem = {}
for p in range(0, len(d), 65540): mem[struct.unpack_from('<I', d, p)[0]] = p + 4
def words(a, n): return np.frombuffer(b''.join(d[mem[p]:mem[p] + 65536] if p in mem else bytes(65536) for p in range(a >> 16, (a + n * 4 >> 16) + 1))[a & 65535:][:n * 4], '>u4')
code = [{}, {}]
for m in re.finditer(r'(\w+)_(vert|frag)_container\[\d*\][^=]*=\s*\{([^}]*)\}', open(sys.argv[2]).read()): code[m[2] == 'frag'][m[1]] = np.array([int(x, 0) for x in re.findall(r'0x[0-9A-Fa-f]+|\d+', m[3])], dtype=np.uint32)
seen = {(0, h[0], h[1]), (1, h[2], h[3])} | {(int(k) - 0x10000, int(a), int(n)) for k, a, n in log[(log[:, 0] == 0x10000) | (log[:, 0] == 0x10001)]}
for k, a, n in sorted(seen):
    if not n: continue
    w = words(a, n); best = (0, None)
    for name, c in code[k].items():      # the code ends the container. Vertex reads and moved textures are written anew as it is loaded, the rest is the same
        rec = int(c[6]) // 4
        if int(c[rec + 1]) != n * 4: continue
        for off in {len(c) - n, (int(c[1]) // 4)}:
            if 0 <= off <= len(c) - n: s = float((c[off:off + n] == w).mean()); best = max(best, (s, name))
    if best[0] > .6: print(k, f'{a:08X}', best[1])
    else: print(f'nothing like {a:08X} ({n} words), best {best}', file=sys.stderr)
