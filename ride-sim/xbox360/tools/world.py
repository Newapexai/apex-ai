"""Map data -> Media/height.bin, ground.bin, chunks.bin, trees.bin, plants.bin, props.bin, horizon.bin, roads.bin. All numbers big-endian."""
import io, json, zstandard
from concurrent.futures import ProcessPoolExecutor as Pool
from be import *
from textures import layers, T
W = os.path.join(GAME, 'world'); meta = json.load(open(os.path.join(W, 'world.json'))); SC = [2, 2, 3, 1.9, 1.4, 1.55, 1, 2.16, 1.8, (1.1, 1.4), (1, 2), 2.6, 3, 2, 1.5, 1.6, 1.6, (2, 1.9), 2, 1.6, (1, .5), 1.6, 1, 1, 1, 1, (1.2, 1.15), .8, 1.2]; SC = np.array([s if isinstance(s, tuple) else (s, s) for s in SC], np.float64)
def rd(n): return open(os.path.join(W, n), 'rb').read()
def be32(a): return np.asarray(a).astype('>u4').tobytes() if np.asarray(a).dtype != np.float32 else np.asarray(a).astype('>f4').tobytes()
def f32(a): return np.asarray(a, np.float32).astype('>f4').tobytes()
def u16(a): return np.asarray(a).astype('>u2').tobytes()
def pad4(b): return b + bytes(-len(b) % 4)
def planes(a):
    """words as four byte planes, each byte less the one before: shrinks about twice as well"""
    b = np.asarray(a, np.uint32); d = np.diff(b, prepend=np.uint32(0)).astype(np.uint32); return b''.join(((d >> s) & 255).astype(np.uint8).tobytes() for s in (24, 16, 8, 0))
def pred(a):
    """picture bytes less a prediction from the left and upper neighbours"""
    a = a.astype(np.int16); p = np.zeros_like(a); p[1:, 1:] = a[:-1, 1:] + a[1:, :-1] - a[:-1, :-1]; p[0, 1:] = a[0, :-1]; p[1:, 0] = a[:-1, 0]; return (a - p).astype(np.uint8)
def height():
    h = np.frombuffer(zstandard.ZstdDecompressor().decompress(rd('height.bin'), max_output_size=4096 * 4096 * 2), '<u2').reshape(4096, 4096); parts = []
    for r in range(64):       # 64 rows a part, so several threads can unpack them
        a = h[r * 64:r * 64 + 64].astype(np.int32); p = np.zeros_like(a); p[1:, 1:] = a[:-1, 1:] + a[1:, :-1] - a[:-1, :-1]; p[0, 1:] = a[0, :-1]; p[1:, 0] = a[:-1, 0]; d = (a - p).astype(np.int16).astype(np.int32); z = ((d << 1) ^ (d >> 31)) & 0xFFFF; parts.append(squeeze((z >> 8).astype(np.uint8).tobytes() + (z & 255).astype(np.uint8).tobytes()))
    o = 64 * 8; ix = b''
    for p in parts: ix += struct.pack('>II', o, len(p)); o += len(p)
    save('height.bin', ix + b''.join(parts)); mm = np.frombuffer(rd('minmax.bin'), '<f4'); save('minmax.bin', f32(mm))
def _tile(b):
    a = np.asarray(Image.open(io.BytesIO(b)).convert('RGBA')); return squeeze(b''.join(pred(a[..., i]).tobytes() for i in range(4)))
def ground(pool):
    b = rd('ground.bin'); ix = np.frombuffer(b[:8192], '<i4').reshape(1024, 2); L = [b[o:o + l] for o, l in ix]; have = [i for i in range(1024) if len(L[i])]; r = pool.map(_tile, [L[i] for i in have], chunksize=16); parts = {i: x for i, x in zip(have, r)}; o = 8192; ixb = b''
    for i in range(1024): l = len(parts.get(i, b'')); ixb += struct.pack('>II', o if l else 0, l); o += l
    save('ground.bin', ixb + b''.join(parts[i] for i in have))
def tangent(P, N, UV, I):
    """an angle per vertex: where u grows, turning from a reference direction in the surface; the sign says which way v runs"""
    a, b, c = P[I[:, 0]], P[I[:, 1]], P[I[:, 2]]; ua, ub, uc = UV[I[:, 0]], UV[I[:, 1]], UV[I[:, 2]]; e1, e2 = b - a, c - a; d1, d2 = ub - ua, uc - ua; det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]; k = np.where(np.abs(det) < 1e-12, 0, 1 / np.where(det == 0, 1, det)); t = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) * k[:, None]; bt = (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) * k[:, None]; tl = np.linalg.norm(t, axis=1, keepdims=True); t = t / np.maximum(tl, 1e-12)
    T_ = np.zeros_like(P); B_ = np.zeros_like(P)
    for j in range(3): np.add.at(T_, I[:, j], t); np.add.at(B_, I[:, j], bt)
    return frame_angle(N, T_, B_)
def frame_angle(N, T_, B_):
    s = np.where(np.abs(N[:, 1]) > .9, 1, 0)[:, None]; up = s * np.array([1., 0, 0]) + (1 - s) * np.array([0, 1., 0]); R = np.cross(up, N); R /= np.maximum(np.linalg.norm(R, axis=1, keepdims=True), 1e-9); Q = np.cross(N, R); an = np.arctan2((T_ * Q).sum(1), (T_ * R).sum(1)); h = np.where((np.cross(N, T_) * B_).sum(1) < 0, -1, 1); return np.where(np.isfinite(an), an, 0), h
def surf(d, q):
    nv, ni = struct.unpack_from('<ii', d, q); q += 8; g = lambda t, n, k: np.frombuffer(d, t, n, k); P = g('<f4', nv * 3, q).reshape(-1, 3).astype(np.float64); N = g('<f4', nv * 3, q + nv * 12).reshape(-1, 3).astype(np.float64); U = g('<f4', nv * 2, q + nv * 24).reshape(-1, 2).astype(np.float64); c0 = g(np.uint8, nv * 4, q + nv * 32).reshape(-1, 4).astype(np.int64); c1 = g(np.uint8, nv * 4, q + nv * 36).reshape(-1, 4).astype(np.int64); I = g('<i4', ni, q + nv * 40).reshape(-1, 3).astype(np.int64); return (P, N, U, c0, c1, I), q + nv * 40 + ni * 4
def weld(V, I):
    """drop unused and repeated vertices, then order triangles for the vertex cache"""
    import meshoptimizer as mo
    if len(I) == 0: return V, I
    V = np.ascontiguousarray(V.astype(np.uint32)); _, first, inv = np.unique(V.view(np.dtype((np.void, V.shape[1] * 4))).ravel(), return_index=True, return_inverse=True); V = V[first]; I = inv.ravel()[I.ravel()].reshape(-1, 3); I = I[(I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])]
    if len(I) == 0: return V[:0], I
    ix = I.ravel().astype(np.uint32); out = np.zeros_like(ix); mo.optimize_vertex_cache(out, ix, len(ix), len(V)); order = np.full(len(V), -1, np.int64); f = np.unique(out, return_index=True)[1]; seq = out[np.sort(f)]; order[seq] = np.arange(len(seq)); return V[seq], order[out].reshape(-1, 3)
S = 120.0      # a chunk's coordinates run from -S to S round its middle
def pos_words(P, C, w=0): q = snorm16(np.clip(P - C, -S, S), S); return two16(q[:, 0], q[:, 1]), two16(q[:, 2], np.full(len(P), w) if np.isscalar(w) else w)
def chunk(a):
    k, d = a; n = struct.unpack_from('<i', d, 0)[0]; q = 4 + n * 24; walls = np.frombuffer(d, '<f4', n * 6, 4).reshape(-1, 6); s = []
    for _ in range(7): m, q = surf(d, q); s.append(m)
    ys = np.concatenate([m[0][:, 1] for m in s] + [walls[:, 5]]) if any(len(m[0]) for m in s) else np.zeros(1); C = np.array([(k % 32) * 128 - 2048 + 64, (ys.min() + ys.max()) / 2, (k // 32) * 128 - 2048 + 64]); out = []; assert ys.max() - ys.min() < 2 * S, (k, ys.min(), ys.max())
    def build(m, layer_scale=True):
        P, N, U, c0, c1, I = m
        if not len(I): return np.zeros((0, 6), np.uint32), np.zeros((0, 3), np.int64), []
        an, h = tangent(P, N, U, I); l = np.minimum(c1[:, 0], 28); u = U / SC[l]; a, b = pos_words(P, C, snorm16(h * (l + 1), 32)); V = np.column_stack([a, b, four8(s8(N[:, 0]), s8(N[:, 1]), s8(N[:, 2]), s8(an / np.pi)), four8(*c0.T), np.ascontiguousarray(u.astype(np.float32)).view(np.uint32).reshape(-1, 2)]); tl = l[I[:, 0]]; R = []; Vs = []; Is = []; o = 0
        for x in np.unique(tl): v, i = weld(V, I[tl == x]); R.append((int(x), o_i(Is), i.size, o, len(v))); Is.append(i); Vs.append(v); o += len(v)
        return np.concatenate(Vs), np.concatenate(Is), R
    def o_i(L): return sum(x.size for x in L)
    def windows(m):
        P, N, U, c0, c1, I = m
        if not len(I): return np.zeros((0, 6), np.uint32), np.zeros((0, 3), np.int64), []
        an, h = tangent(P, N, U, I); a, b = pos_words(P, C, snorm16(h * (np.minimum(c1[:, 0], 5) + 1), 32)); uv = np.clip(np.round(U * 65535), 0, 65535).astype(np.int64); V = np.column_stack([a, b, four8(s8(N[:, 0]), s8(N[:, 1]), s8(N[:, 2]), s8(an / np.pi)), four8(*c0.T), two16(uv[:, 0], uv[:, 1]), four8(c1[:, 1], c1[:, 2], c1[:, 3], c1[:, 0])]); shop = c1[I[:, 0], 0] == 3; R = []; Vs = []; Is = []; o = 0
        for x in (0, 1):
            if (shop == bool(x)).any(): v, i = weld(V, I[shop == bool(x)]); R.append((x, o_i(Is), i.size, o, len(v))); Is.append(i); Vs.append(v); o += len(v)
        return np.concatenate(Vs), np.concatenate(Is), R
    def deco(m):
        P, N, U, c0, c1, I = m
        if not len(I): return np.zeros((0, 6), np.uint32), np.zeros((0, 3), np.int64), []
        a, b = pos_words(P, C); V = np.column_stack([a, b, four8(c1[:, 0], c1[:, 1], c1[:, 2], c1[:, 3]), four8(*c0.T), np.ascontiguousarray(U.astype(np.float32)).view(np.uint32).reshape(-1, 2)]); decal = c1[I[:, 0], 0] > 1; R = []; Vs = []; Is = []; o = 0
        for x in (0, 1):
            if (decal == bool(x)).any(): v, i = weld(V, I[decal == bool(x)]); R.append((x, o_i(Is), i.size, o, len(v))); Is.append(i); Vs.append(v); o += len(v)
        return np.concatenate(Vs), np.concatenate(Is), R
    groups = [deco(s[0]), build(s[1]), build(s[2]), windows(s[3]), build(s[4]), build(s[5]), windows(s[6])]; blobs = []
    for sel in ((0, 1, 2, 3), (4, 5, 6)):      # near part, far part: each reads and unpacks on its own
        head = b''; vb = b''; ib = b''; nv = 0
        for g in sel:
            V, I, R = groups[g]; head += struct.pack('>3I', len(V), I.size, len(R))
            for r in R: head += struct.pack('>5I', *r)
            if max([r[4] for r in R], default=0) > 65535: raise ValueError(f'chunk {k}: too many vertices in one range')
            vb += b''.join(planes(V[:, j]) for j in range(6)); w = I.ravel().astype(np.uint16); dd = np.diff(w, prepend=np.uint16(0)).astype(np.uint16); ib += (dd >> 8).astype(np.uint8).tobytes() + (dd & 255).astype(np.uint8).tobytes()
        raw = struct.pack('>3fI', *C, len(head)) + head + (struct.pack('>I', len(walls)) + f32(walls) if sel[0] == 0 else b''); raw = pad4(raw); raw = struct.pack('>I', len(raw) + 4) + raw; blobs.append((squeeze(raw + vb + ib), len(raw + vb + ib)))
    return k, blobs, [(len(g[0]), g[1].size // 3) for g in groups]
def chunks(pool):
    b = rd('chunks.bin'); ci = np.frombuffer(b[:12288], '<i4').reshape(1024, 3); D = zstandard.ZstdDecompressor(); jobs = ((k, D.decompress(b[o:o + l], max_output_size=int(n))) for k, (o, l, n) in enumerate(ci)); res = [None] * 1024; tot = np.zeros((7, 2), np.int64)
    for k, bl, st in pool.map(chunk, jobs, chunksize=1): res[k] = bl; tot += np.array(st)
    o = 1024 * 32; ix = b''; data = []
    for bl in res:
        for z, n in bl: ix += struct.pack('>4I', o, len(z), n, 0); data.append(z); o += len(z)
    save('chunks.bin', ix + b''.join(data)); print('verts, tris per surface\n', tot)
def main():
    part = sys.argv[1:] or ['height', 'ground', 'chunks']
    with Pool(int(os.environ.get('JOBS', 4))) as pool:
        if 'height' in part: height()
        if 'ground' in part: ground(pool)
        if 'chunks' in part: chunks(pool)
if __name__ == '__main__': main()
