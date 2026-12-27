"""Machines and rider, thinned to what a 720p picture can show -> Media/<name>.bin; also trees, props and wires."""
from world import *
import meshoptimizer as mo
MODELS = os.path.join(GAME, 'models')
COL = [(.02,)*3, (.09,)*3, (.018, .018, .019), (.010,)*3, (.016,)*3, (.62, .63, .64), (.55, .55, .54), (.86, .47, .13), (.75,)*3, (.95, .20, .02), (.72, .80, .02), (.78,)*3, (.40, .41, .43), (.62, .02, .02), (.04,)*3, (0,)*3, (.75,)*3, (.45, .01, .01), (.020, .020, .021), (.017,)*3, (.013,)*3, (.016,)*3, (.012,)*3, (.021,)*3, (.09, .09, .095), (.5,)*3, (.9, .35, .03), (1,)*3, (.03,)*3, (.03,)*3, (.90, .17, .02), (.48, .48, .47)]
PBR = [(.42, 0, .5, 0), (.40, .55, .25, 0), (.60, 0, 0, 0), (.27, 0, .25, 1), (.78, 0, 0, 2), (.34, 1, 0, 1), (.30, 1, 0, 1), (.22, 1, .3, 1), (.08, 1, 0, 1), (.38, 0, .4, 1), (.34, 0, .4, 1), (.38, 0, .3, 1), (.42, 0, .2, 1), (.42, 0, .2, 0), (.03, 0, 0, 1), (.10, 0, 0, 1), (.10, .75, 0, 1), (.18, 0, .5, 1), (.62, 0, 0, 3), (.74, 0, 0, 2), (.82, 0, 0, 2), (.30, .3, .3, 1), (.45, 0, 0, 0), (.85, 0, 0, 4), (.42, .9, 0, 1), (.4, 0, 0, 1), (.2, 0, .5, 1), (.5, 0, 0, 1), (.9, 0, 0, 5), (.55, 0, 0, 3), (.4, 0, .2, 0), (.24, 1, 0, 1)]
COL, PBR = np.array(COL, float), np.array(PBR, float); DS = np.array([22., 9, 16, 14, 9, 30]); KIND = {0: 1, 15: 2, 16: 3, 17: 4, 25: 5, 26: 6, 28: 7}      # kinds the shader treats apart: paint, display, head lamp, brake lamp, blue light, reflector, cloth
def lin3(c): return np.array([x ** 2.2 for x in c])
def enc(c): return np.sqrt(np.clip(c, 0, 1))
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def load(name, rider=False):
    b = open(os.path.join(MODELS, name + '.bin'), 'rb').read(); o = 4; parts = []
    for _ in range(struct.unpack_from('<i', b, 0)[0]):
        p = {'name': b[o:o + 32].split(b'\0')[0].decode()}; sk = 0
        if rider: nv, ni, sk = struct.unpack_from('<iii', b, o + 32); o += 44; p['pivot'] = (0, 0, 0)
        else: p['pivot'] = struct.unpack_from('<3f', b, o + 32); nv, ni = struct.unpack_from('<ii', b, o + 44); o += 52
        g = lambda t, n, w: np.frombuffer(b, t, n * w, o).reshape(-1, w)
        p['P'] = g('<f4', nv, 3).astype(float); o += nv * 12; p['N'] = g('<f4', nv, 3).astype(float); o += nv * 12; p['U'] = g('<f4', nv, 2).astype(float); o += nv * 8; p['C'] = g(np.uint8, nv, 4).astype(int); o += nv * 4; p['I'] = g('<i4', ni // 3, 3).astype(np.int64); o += ni * 4
        if sk: p['B'] = g('<i4', nv, 4).astype(int); o += nv * 16; p['W'] = g('<f4', nv, 4).astype(float); o += nv * 16
        parts.append(p)
    return parts, b[o:]
def close_end(p, I):
    """the small round opening in the shoulder end of a sleeve or leg"""
    _, w = np.unique(np.round(p['P'] * 1e5).astype(np.int64), axis=0, return_inverse=True); w = w.ravel(); E = {(w[t[a]], w[t[(a + 1) % 3]]): (t[a], t[(a + 1) % 3]) for t in I for a in range(3) if w[t[a]] != w[t[(a + 1) % 3]]}
    rim = {k: v for k, v in E.items() if (k[1], k[0]) not in E and all(np.hypot(*p['P'][x][[0, 2]]) < .01 and abs(p['P'][x][1]) < .002 for x in v)}; nx = {k[1]: (k[0], v[1]) for k, v in rim.items()}; at = next(iter(nx)); loop = []
    while at in nx: loop.append(nx[at][1]); at = nx.pop(at)[0]
    return np.vstack([I, [[loop[0], loop[i], loop[i + 1]] for i in range(1, len(loop) - 1)]])
def thin(p, err, ratio=.05, attrs=True):
    P = (np.round(p['P'], 6) + 0.).astype(np.float32);      # both sides of a seam must match to the last bit
    I = p['I'].ravel().astype(np.uint32); A = np.column_stack([p['N'], p['C'][:, 1] / 255.]).astype(np.float32); out = np.zeros_like(I)
    if len(I) < 3 * 120: return p['I']
    ext = float((P.max(0) - P.min(0)).max()); W_ = np.array([3 * err / ext] * 3 + [.002 / ext], np.float32); return I.reshape(-1, 3).astype(np.int64)[:0] if len(I) == 0 else simplify(P, I, A, W_, int(len(I) * ratio) // 3 * 3, err / ext)
def simplify(P, I, A, W_, target, err):
    import ctypes as ct
    fp, up = ct.POINTER(ct.c_float), ct.POINTER(ct.c_uint); f = mo.simplifier.lib.meshopt_simplifyWithAttributes; f.restype = ct.c_size_t; f.argtypes = [up, up, ct.c_size_t, fp, ct.c_size_t, ct.c_size_t, fp, ct.c_size_t, fp, ct.c_size_t, ct.c_void_p, ct.c_size_t, ct.c_float, ct.c_uint, fp]
    P, A, out = np.ascontiguousarray(P, np.float32), np.ascontiguousarray(A, np.float32), np.zeros_like(I); r = ct.c_float(0); n = f(out.ctypes.data_as(up), I.ctypes.data_as(up), len(I), P.ctypes.data_as(fp), len(P), 12, A.ctypes.data_as(fp), A.shape[1] * 4, W_.ctypes.data_as(fp), A.shape[1], None, target, float(err), 0, ct.byref(r)); return out[:n].reshape(-1, 3).astype(np.int64)
def light(p, cell):
    """the shadow copy: vertices of one small cell become one"""
    k = np.round(p['P'] / cell).astype(np.int64); _, first, inv = np.unique(k, axis=0, return_index=True, return_inverse=True); I = first[inv.ravel()][p['I']]; I = I[(I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])]; s = np.sort(I, 1); _, u = np.unique(s, axis=0, return_index=True); return I[np.sort(u)]
def pack_part(p, I, scale, lift, cloth=None, seat=None, extra=None):
    """24-byte vertices (32 with two extra words) split where the detail projection or the detail texture changes"""
    P, N, C = p['P'], p['N'], p['C']; m = np.minimum(C[:, 0], 31); fn = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]); ax = np.argmax(np.abs(fn), 1); tm = m[I[:, 0]]; dl = PBR[tm, 3].astype(int); V = []; Is = []; R = []; o = 0
    for l in np.unique(dl):
        disp = tm == 15
        for sel, kind in (((dl == l) & ~disp, int(l)), ((dl == l) & disp, 100)):
            if not sel.any(): continue
            T_ = I[sel]; a = np.repeat(ax[sel], 3); f = T_.ravel(); pp, nn, mm = P[f], N[f], m[f]; c = COL[mm].copy(); r = PBR[mm]
            if cloth is not None: c[mm == 28] = lin3(cloth)
            if seat is not None: c[mm == 18] = lin3(seat)
            q = pp * DS[l]; uv = np.where((a == 0)[:, None], q[:, [2, 1]], np.where((a == 1)[:, None], q[:, [0, 2]], q[:, [0, 1]]))
            if kind == 100: uv = p['U'][f] * 32
            else:      # keep coordinates near zero: whole repeats taken off per triangle
                b = np.floor(uv.reshape(-1, 3, 2).mean(1)); uv = uv - 0 * np.repeat(b, 3, 0)
            assert np.abs(uv).max() <= 32.001, (p['name'], np.abs(uv).max())
            dust = (.25 + .75 * ss(.75, .10, pp[:, 1] + lift)) * (.35 + .65 * np.maximum(nn[:, 1], 0)); dust = np.where((mm == 20) | (mm == 4), np.maximum(dust, .75), dust); dust = np.where(np.isin(mm, [15, 16, 17, 25]), 0, dust); k = np.array([KIND.get(int(x), 0) for x in range(32)])[mm]
            ps = snorm16(pp, scale); cs = u8(np.column_stack([enc(c), r[:, 0]])); w = [two16(ps[:, 0], ps[:, 1]), two16(ps[:, 2], np.round(k / 8 * 32767).astype(int)), four8(s8(nn[:, 0]), s8(nn[:, 1]), s8(nn[:, 2]), s8(a - 1.)), four8(*cs.T), four8(u8(r[:, 1]), u8(r[:, 2]), C[f, 1], u8(dust)), two16(*snorm16(uv, 32).T)]
            if extra is not None: w += [e[f] for e in extra]
            v, i = weld(np.column_stack(w).astype(np.uint32), np.arange(len(f)).reshape(-1, 3))
            if len(i): V.append(v); Is.append(i + o); R.append((kind, sum(x.size for x in Is[:-1]), i.size)); o += len(v)
    return np.concatenate(V), np.concatenate(Is), R
def write_model(name, parts, marks, scale):
    """name, stride; per part: name[16] pivot, first vertex, count, first index, count, shadow first index, count, ranges"""
    vb = b''; ib = []; head = b''; nv = 0; ni = 0; tris = shadow = 0
    for p, V, I, R, Sh in parts:
        assert len(V) < 65536; stride = V.shape[1]; head += struct.pack('>16s3f7I', p['name'].encode(), *p['pivot'], len(vb), len(V), stride * 4, ni, I.size, ni + I.size, Sh.size) + struct.pack('>I', len(R)) + b''.join(struct.pack('>3I', *r) for r in R); vb += be32(V); ib += [I.ravel(), Sh.ravel()]; ni += I.size + Sh.size; tris += I.size // 3; shadow += Sh.size // 3
    idx = np.concatenate(ib); idx = np.r_[idx, np.zeros(len(idx) % 2, int)]; raw = struct.pack('>4sIfIII', b'RIDE', len(parts), scale, len(head), len(vb), len(idx)) + head + vb + u16(idx) + struct.pack('>I', len(marks)) + b''.join(struct.pack('>16s3f', n.encode(), *v) for n, v in marks); z = squeeze(raw); save(name + '.bin', struct.pack('>I', len(raw)) + z); print(f'  {name}: {tris} triangles, {shadow} for the shadow')
def nearest_vertex(P, Q):
    from scipy.spatial import cKDTree
    return cKDTree(P).query(Q)[1]
def add_shadow(p, V, I, R, cell):
    """the shadow copy uses the drawn vertices; the drawn mesh is merged on a coarse grid"""
    q = V[:, 0].astype(np.int64), V[:, 1].astype(np.int64); s16 = lambda x: np.where(x > 32767, x - 65536, x) / 32767.; P = np.column_stack([s16(q[0] & 65535), s16(q[0] >> 16), s16(q[1] & 65535)]) * p['scale']; return light({'P': P, 'I': I}, cell)
def machine(name):
    parts, tail = load(name); scale = 1.6; out = []; n = struct.unpack_from('<i', tail, 0)[0]; marks = []
    for i in range(n): o = 4 + i * 44; marks.append((tail[o:o + 32].split(b'\0')[0].decode()[:15], struct.unpack_from('<3f', tail, o + 32)))
    for p in parts:
        e = {'steer': .0005, 'throttle': .0005, 'lever_l': .0003, 'lever_r': .0003, 'frame': .0009, 'fork_low': .0008}.get(p['name'], .0009); I = thin(p, e); p['scale'] = scale; V, I2, R = pack_part(p, I, scale, 0.); out.append((p, V, I2, R, add_shadow(p, V, I2, R, .012))); print('   ', p['name'], len(p['I']), '->', len(I2), [r[0] for r in R])
    write_model(name, out, marks, scale)
def rider():
    parts, tail = load('rider', True); scale = 1.2; out = []; n = struct.unpack_from('<i', tail, 0)[0]; marks = []
    for i in range(n): o = 4 + i * 32; nm = tail[o:o + 8].split(b'\0')[0].decode(); marks += [(nm + '.a', struct.unpack_from('<3f', tail, o + 8)), (nm + '.b', struct.unpack_from('<3f', tail, o + 20))]
    CL = {'hand_r': ((.15, .15, .155), None, 1.), 'hand_l': ((.15, .15, .155), None, 1.), 'sleeve': ((.235, .255, .27), None, 1.), 'leg': (None, (.27, .255, .225), .35), 'torso': ((.235, .255, .27), (.27, .255, .225), 1.), 'helmet': ((.235, .255, .27), (.27, .255, .225), 1.), 'shoe': (None, None, 0.)}; dc = (.19,)*3; ds = (.15,)*3
    for p in parts:
        nm = p['name']; e = .0005 if nm.startswith('hand') else .0009; ex = None
        if 'B' in p:
            w = np.round(p['W'] * 255).astype(int); w[np.arange(len(w)), np.argmax(w, 1)] += 255 - w.sum(1); ex = [four8(*p['B'].T), four8(*w.T)]
        elif nm in ('sleeve', 'leg'): ex = [two16(np.round(p['U'][:, 1] * 32767).astype(int), 0 * p['U'][:, 1].astype(int)), np.zeros(len(p['U']), np.uint32)]
        c, s, l = CL.get(nm, (None, None, 0.)); p['scale'] = scale
        if nm in ('sleeve', 'leg'):      # the tube bends at the middle: its rings stay
            I = p['I']; keep = thin({**p, 'P': p['P'] * np.array([1, 1, 1]), 'N': p['N']}, .0006, .25); I = close_end(p, keep)
        else: I = thin(p, e)
        V, I2, R = pack_part(p, I, scale, l, c or dc, s or ds, ex); out.append((p, V, I2, R, add_shadow(p, V, I2, R, .006 if nm.startswith('hand') else .018))); print('   ', nm, len(p['I']), '->', len(I2), [r[0] for r in R])
    write_model('rider', out, marks, scale)
def plants():
    """trees: an added first level between the PC's first two; leaves of all levels as two-triangle cards"""
    sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'plants')); import trees as TR; b = rd('plants.bin'); ns, nv = struct.unpack_from('<ii', b, 0); o = 8; blobs = b''; head = struct.pack('>II', ns * nv, 4); vb = []; ib = []; nvert = 0; nidx = 0; names = list(TR.SPEC)
    for s in range(ns):
        for v in range(nv):
            H, ex, ey, ez = struct.unpack_from('<4f', b, o); o += 16; L = []
            for k in range(3):
                n, i = struct.unpack_from('<ii', b, o); o += 8; g = lambda t, w, off: np.frombuffer(b, t, n * w, off).reshape(-1, w); L.append((g('<f4', 3, o).astype(float), g('<f4', 3, o + n * 12).astype(float), g('<f4', 2, o + n * 24).astype(float), g(np.uint8, 4, o + n * 32).astype(int), np.frombuffer(b, '<i4', i, o + n * 36).reshape(-1, 3).astype(np.int64))); o += n * 36 + i * 4
            L = [middle(L[0], L[1])] + L[1:] + [solid(L[2], 2, .40)]; sc = max(float(np.abs(l[0]).max()) for l in L) * 1.02; head += struct.pack('>5f', H, ex, ey, ez, sc)
            for k, (P, N, U, C, I) in enumerate(L):
                q = snorm16(P, sc); ulim = 16.; bark = C[:, 2] < 128; uu = np.where(bark[:, None], U, U * 1.); assert np.abs(uu).max() <= ulim, np.abs(uu).max(); V = np.column_stack([two16(q[:, 0], q[:, 1]), two16(q[:, 2], C[:, 1] * 128), four8(s8(N[:, 0]), s8(N[:, 1]), s8(N[:, 2]), np.where(bark, 0, 127)), two16(*snorm16(uu, ulim).T), four8(C[:, 0], C[:, 1], C[:, 2], C[:, 3])]); tb = bark[I[:, 0]]; r = []
                for w in (True, False):      # bark, then leaves
                    if (tb == w).any(): v_, i_ = weld(V, I[tb == w]); vb.append(v_); ib.append(i_.ravel()); r += [nvert, len(v_), nidx, i_.size]; nvert += len(v_); nidx += i_.size
                    else: r += [0, 0, 0, 0]
                head += struct.pack('>9I', *r, int(C[bark, 3].max()) if bark.any() else 0)
            print('  ', names[s], v, [len(l[4]) for l in L], end=';', flush=True)
    raw = head + struct.pack('>II', nvert, nidx) + be32(np.concatenate(vb)) + u16(np.concatenate(ib)); print(); save('plants.bin', struct.pack('>I', len(raw)) + squeeze(raw)); print(nvert, 'vertices', nidx // 3, 'triangles')
def middle(A, B):
    """level for the closest trees: thick wood of the full model, every second leaf card, flat and a third larger"""
    P, N, U, C, I = A; bark = C[I[:, 0], 2] < 128; Ib = I[bark]; m = {'P': P, 'N': N, 'C': C, 'I': Ib}
    pp = P.astype(np.float32).copy(); ix = Ib.ravel().astype(np.uint32); out = np.zeros_like(ix); n = mo.simplify(out, ix, pp, target_index_count=int(min(len(ix), 900 * 3)), target_error=.02); Ib = out[:n].reshape(-1, 3).astype(np.int64); Il = I[~bark].reshape(-1, 4, 3); keep = Il[::2]; Q = []; 
    first = keep[:, 0, 0]; K = np.stack([first + j for j in range(6)], 1); lp = P[K]; c = lp.mean(1, keepdims=True); lp = c + (lp - c) * 1.36; nP, nN, nU, nC = [P], [N], [U], [C]; base = len(P); sel = [0, 1, 4, 5]; nP.append(lp[:, sel].reshape(-1, 3)); nN.append(N[K][:, sel].reshape(-1, 3)); nU.append(U[K][:, sel].reshape(-1, 2)); nC.append(C[K][:, sel].reshape(-1, 4)); b0 = base + np.arange(len(K))[:, None] * 4; tri = np.concatenate([b0 + np.array([[0, 1, 2]]), b0 + np.array([[1, 3, 2]])], 1).reshape(-1, 3); return np.concatenate(nP), np.concatenate(nN), np.concatenate(nU), np.concatenate(nC), np.concatenate([Ib, tri])
def solid(A, cnt, r):
    """leaf cards as solid triangles for the shadow map"""
    P, N, U, C, I = A; bark = C[I[:, 0], 2] < 128; Il = I[~bark].reshape(-1, 2, 3); R_ = np.random.default_rng(5); V = []; K = []
    for t in Il:
        o = P[t[0, 0]]; x = P[t[0, 1]] - o; y = P[t[0, 2]] - o
        for j in range(cnt):
            an = (j + R_.random() * .7) * 6.2832 / cnt; d = .30 * np.sqrt(R_.uniform(.15, 1)); cx, cy = .5 + np.cos(an) * d, .5 + np.sin(an) * d; q = R_.random() * 6.2832; rr = r * R_.uniform(.75, 1.25)
            for e in range(3): V.append(o + x * (cx + np.cos(q + e * 2.1) * rr) + y * (cy + np.sin(q + e * 2.1) * rr)); K.append(C[t[0, 0]])
    n = len(P); V = np.array(V); return np.concatenate([P, V]), np.concatenate([N, np.tile([0., 1, 0], (len(V), 1))]), np.concatenate([U, np.zeros((len(V), 2))]), np.concatenate([C, np.array(K)]), np.concatenate([I[bark], n + np.arange(len(V)).reshape(-1, 3)])
def props():
    b = rd('propmesh.bin'); o = 4; n = struct.unpack_from('<i', b, 0)[0]; head = struct.pack('>I', n); vb = []; ib = []; nv = ni = 0; PS = 8.
    for t in range(n):
        R = []; rad = 0
        for s in range(3):
            if struct.unpack_from('<i', b, o)[0] == 0: o += 8; continue
            (P, N, U, c0, c1, I), o = surf(b, o); rad = max(rad, float(np.abs(P).max())); sc = 32.; an, h = tangent(P, N, U, I); q = snorm16(P, sc)
            if s == 0: l = np.minimum(c1[:, 0], 28); key = l; u = U / SC[l]
            else: key = c1[:, 0]; u = U
            V = np.column_stack([two16(q[:, 0], q[:, 1]), two16(q[:, 2], snorm16(h * (key + 1), 32)), four8(s8(N[:, 0]), s8(N[:, 1]), s8(N[:, 2]), s8(an / np.pi)), four8(*c0.T), np.ascontiguousarray(u.astype(np.float32)).view(np.uint32).reshape(-1, 2)])
            for x in np.unique(key[I[:, 0]]): v, i = weld(V, I[key[I[:, 0]] == x]); vb.append(v); ib.append(i.ravel()); R.append((s, int(x), nv, len(v), ni, i.size)); nv += len(v); ni += i.size
        head += struct.pack('>fI', rad, len(R)) + b''.join(struct.pack('>6I', *r) for r in R)
    raw = head + struct.pack('>II', nv, ni) + be32(np.concatenate(vb)) + u16(np.r_[np.concatenate(ib), np.zeros(ni % 2, int)]); save('propmesh.bin', struct.pack('>I', len(raw)) + squeeze(raw)); print(nv, ni // 3)
    p = rd('props.bin'); w = rd('wires.bin'); d = np.frombuffer(p[4:], '<f4'); e = np.frombuffer(w[4:], '<f4'); save('props.bin', struct.pack('>II', len(d) // 6, len(e) // 7) + f32(d) + f32(e))
def misc():
    D = zstandard.ZstdDecompressor(); t = rd('trees.bin'); n = struct.unpack_from('<i', t, 0)[0]; save('trees.bin', struct.pack('>I', n) + np.frombuffer(t, '<i4', 4097, 4).astype('>i4').tobytes() + f32(np.frombuffer(t, '<f4', n * 6, 4 + 4097 * 4)))
    h = np.frombuffer(D.decompress(rd('horizon.bin'), max_output_size=768 * 768 * 4), '<f4').reshape(768, 768); m = 193; ix = np.minimum(np.arange(m) * 4, 767); a = h[np.ix_(ix, ix)]; gx = h[np.ix_(ix, np.maximum(ix - 2, 0))] - h[np.ix_(ix, np.minimum(ix + 2, 767))]; gz = h[np.ix_(np.maximum(ix - 2, 0), ix)] - h[np.ix_(np.minimum(ix + 2, 767), ix)]; N = np.stack([gx, np.full_like(gx, 64), gz], -1); N /= np.linalg.norm(N, axis=-1, keepdims=True); f = np.frombuffer(D.decompress(rd('far_buildings.bin'), max_output_size=meta['far_buildings'] * 32), '<f4'); save('horizon.bin', struct.pack('>III', m, meta['far_buildings'], 0) + f32(a) + be32(four8(s8(N[..., 0]), s8(N[..., 1]), s8(N[..., 2]), 0 * gx)) + f32(f))
    r = np.frombuffer(rd('roads.bin'), '<u4'); nm = b''.join(n.encode() + b'\0' for n in meta['street_names']); save('roads.bin', struct.pack('>II', len(r) * 4, len(meta['street_names'])) + r.astype('>u4').tobytes() + nm)
if __name__ == '__main__':
    part = sys.argv[1:]
    for x in part:
        if x == 'rider': rider()
        elif x in ('plants', 'props', 'misc'): globals()[x]()
        else: machine(x)
