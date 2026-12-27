"""PC textures -> Media/textures.pak. Normal maps are packed as A = x, G = y, R = roughness (or height), B = occlusion."""
import json
from be import *
T = os.path.join(GAME, 'tex'); W = os.path.join(GAME, 'world')
def img(p, d=T): return np.asarray(Image.open(os.path.join(d, p)))
def layers(im, cols, rows): h, w = im.shape[0] // rows, im.shape[1] // cols; return [im[j * h:(j + 1) * h, i * w:(i + 1) * w] for j in range(rows) for i in range(cols)]
def pack_n(n, r=2, b=3): return np.dstack([n[..., r], n[..., 1], n[..., b] if n.shape[2] > b else np.full(n.shape[:2], 255, np.uint8), n[..., 0]])
def tile_noise(n, cells, seed, octaves=4, gain=.5):
    """value noise that repeats every n texels, 0..1"""
    r = np.random.default_rng(seed); out = np.zeros((n, n)); amp = 1.; tot = 0
    for o in range(octaves):
        c = cells << o
        if c > n: break
        g = r.random((c, c)); t = np.arange(n) / n * c; i = t.astype(int); f = t - i; f = f * f * (3 - 2 * f); i1 = (i + 1) % c
        a = g[np.ix_(i, i)] * (1 - f)[None, :] + g[np.ix_(i, i1)] * f[None, :]; b = g[np.ix_(i1, i)] * (1 - f)[None, :] + g[np.ix_(i1, i1)] * f[None, :]; out += amp * (a * (1 - f)[:, None] + b * f[:, None]); tot += amp; amp *= gain
    return out / tot
def spread(a): lo, hi = np.percentile(a, [1, 99]); return np.clip((a - lo) / (hi - lo), 0, 1)
def perlin(n, cells, seed, octaves):
    r = np.random.default_rng(seed); out = np.zeros((n, n)); amp = 1.
    for o in range(octaves):
        c = cells << o; a = r.random((c, c)) * 2 * np.pi; gx, gy = np.cos(a), np.sin(a); t = (np.arange(n) + .5) / n * c; i = t.astype(int); f = t - i; u = f * f * f * (f * (f * 6 - 15) + 10); i1 = (i + 1) % c; X, Y = f[None, :], f[:, None]
        d = lambda q, p, dx, dy: gx[np.ix_(q, p)] * (X - dx) + gy[np.ix_(q, p)] * (Y - dy)
        p = (d(i, i, 0, 0) * (1 - u)[None, :] + d(i, i1, 1, 0) * u[None, :]) * (1 - u)[:, None] + (d(i1, i, 0, 1) * (1 - u)[None, :] + d(i1, i1, 1, 1) * u[None, :]) * u[:, None]; out += amp * p; amp *= .52
    return out
def cut_layers():
    import struct, zstandard
    b = open(os.path.join(W, 'chunks.bin'), 'rb').read(); ix = np.frombuffer(b[:12288], '<i4').reshape(1024, 3); D = zstandard.ZstdDecompressor(); cut = set(); used = set()
    for o, l, n in ix[::3]:
        d = D.decompress(b[o:o + l], max_output_size=int(n)); q = 4 + struct.unpack_from('<i', d, 0)[0] * 24
        for s in range(7):
            nv, ni = struct.unpack_from('<ii', d, q); q += 8; c1 = np.frombuffer(d, np.uint8, nv * 4, q + nv * 36).reshape(-1, 4)[:, 0]; q += nv * 40 + ni * 4
            if s in (2, 5): cut |= set(np.unique(c1).tolist())
            if s in (1, 2, 4, 5): used |= set(np.unique(c1).tolist())
    return cut, used
def main():
    P = Pack()
    ga, gn = layers(img('ground_albedo.webp'), 5, 2), layers(img('ground_normal.webp'), 5, 2)
    for i in range(10):      # 0 new asphalt 1 old 2 gravel 3 dirt 4 grass 5 meadow 6 forest 7 soil 8 paving 9 base
        big = i in (0, 1, 2, 8); s = 1024 if big else 512; P.add(f'ga{i}', resize(ga[i], s, s, True), DXT5, True); P.add(f'gn{i}', resize(pack_n(gn[i]), 1024 if i < 2 else 512, 1024 if i < 2 else 512), DXT5, normal=(3, 1))
    ba, bn = layers(img('build_albedo.webp'), 6, 5), layers(img('build_normal.webp'), 6, 5); cut, used = cut_layers(); print('cut layers', sorted(cut), 'used', sorted(used)); avg = []
    for i in range(29):
        a = resize(ba[i], 512, 512, True); m = a[..., 3:].astype(float) / 255; avg.append((lin(a[..., :3] / 255.) * m).mean((0, 1)) / max(m.mean(), .01))
        P.add(f'ba{i}', a, DXT5 if i in cut else DXT1, True, cutout=.45 if i in cut else None); P.add(f'bn{i}', resize(pack_n(bn[i]), 512, 512), DXT5, normal=(3, 1))
    wa, wm = layers(img('win_albedo.webp'), 6, 1), layers(img('win_mask.webp'), 6, 1)
    # window kinds side by side in cells of 512 with a 16 texel rim; alpha is the glass
    at = np.zeros((1024, 2048, 4), np.uint8); q = np.clip(np.arange(512) - 16, 0, 479) * wa[0].shape[1] // 480
    for i in range(6): c = wa[i][..., :3] / 255. * (.80 + .20 * wm[i][..., 3:] / 255.); at[i // 4 * 512:i // 4 * 512 + 512, i % 4 * 512:i % 4 * 512 + 512] = np.dstack([(c * 255).astype(np.uint8), wm[i][..., 0]])[np.ix_(q, q)]
    P.add('win', at, DXT5, True, levels=6)
    # every wall and roof surface once, small, with a wrapped rim, so a far block of the city is one draw
    fa = np.zeros((512, 1024, 3), np.uint8); q = (np.arange(128) - 32) % 64
    for i in range(29): fa[i // 8 * 128:i // 8 * 128 + 128, i % 8 * 128:i % 8 * 128 + 128] = resize(ba[i], 64, 64, True)[..., :3][np.ix_(q, q)]
    P.add('farwall', fa, DXT1, True, levels=6)
    wavg = [(lin(wa[i] / 255.) * (1 - wm[i][..., :1] / 255.)).sum((0, 1)) / max((1 - wm[i][..., 0] / 255.).sum(), 1) for i in range(6)]; wgl = [float((wm[i][..., 0] / 255.).mean()) for i in range(6)]
    da, dn = img('deco_albedo.webp'), img('deco_normal.webp'); P.add('deco_a', resize(da, 2048, 1024, True), DXT5, True, levels=7); P.add('deco_n', resize(pack_n(dn), 2048, 1024), DXT5, normal=(3, 1), levels=7)
    wear = spread(tile_noise(512, 18, 5, 1) * .45 + tile_noise(512, 76, 6, 1) * .4 + tile_noise(512, 3, 7, 1) * .4); tone = resize(layers(da, 8, 4)[28], 512, 512)[..., :1].astype(float) / 255; P.add('paint', np.dstack([wear * 255, tone[..., 0] * 255, tile_noise(512, 40, 8, 3) * 255]).astype(np.uint8), DXT1)
    ka, kn = layers(img('bark_albedo.webp'), 3, 2), layers(img('bark_normal.webp'), 3, 2)
    for i in range(6): P.add(f'ka{i}', resize(ka[i], 512, 512, True), DXT1, True); P.add(f'kn{i}', resize(pack_n(kn[i]), 256, 256), DXT5, normal=(3, 1))
    P.add('leaf_a', resize(img('leaf_albedo.webp'), 2048, 2048, True), DXT5, True, cutout=.42, levels=8); ln = img('leaf_normal.webp'); P.add('leaf_n', resize(np.dstack([ln[..., 2], ln[..., 1], ln[..., 2], ln[..., 0]]), 1024, 1024), DXT5, normal=(3, 1), levels=7)
    P.add('imp_a', resize(img('impostor_albedo.webp'), 1024, 2560, True), DXT5, True, cutout=.45, levels=6); im = img('impostor_normal.webp'); P.add('imp_n', resize(im, 1024, 2560), DXT5, levels=6)
    P.add('signs', resize(img('signs.webp'), 1024, 1024, True), DXT5, True, cutout=.5, levels=6); P.add('names', img('street_names.webp'), DXT1, True, levels=5)
    for i, d in enumerate(layers(img('detail.webp'), 3, 2)): P.add(f'dt{i}', np.dstack([d[..., 2], d[..., 1], d[..., 3], d[..., 0]]), DXT5, normal=(3, 1))
    P.add('cover', img('cover.png', W), DXT5); P.add('info', img('info.png', W), DXT1); P.add('roads', img('roads.png', W), DXT1); P.add('tint', img('tint.png', W), DXT1, True); P.add('horizon', np.asarray(Image.open(os.path.join(W, 'horizon.jpg')).convert('RGB')), DXT1, True)
    # noise the PC shaders worked out per pixel: big spots, middle spots, small spots, wear
    P.add('noise', (np.dstack([tile_noise(256, 8, 11, 1), tile_noise(256, 32, 12, 1), tile_noise(256, 128, 13, 1), spread(tile_noise(256, 16, 14, 4))]) * 255).astype(np.uint8), RGBA8)
    c = spread(perlin(1024, 5, 21, 7)); P.add('cloud', (c * 255).astype(np.uint8), DXT5A); r = np.random.default_rng(3); P.add('grain', r.integers(0, 256, (128, 128, 4)).astype(np.uint8), RGBA8, levels=1)
    lampmap(P)
    P.write('textures.pak'); json.dump({'build_avg': [list(map(float, a)) for a in avg], 'win_avg': [list(map(float, a)) for a in wavg], 'win_glass': wgl, 'cut': sorted(cut)}, open(os.path.join(TMP, 'avg.json'), 'w'))
def lampmap(P):
    """light every street lamp throws on the ground, 2 m a texel: at night this replaces 40 live lamps"""
    b = open(os.path.join(W, 'props.bin'), 'rb').read(); d = np.frombuffer(b[4:], '<f4').reshape(-1, 6); L = np.zeros((2048, 2048, 3), np.float32); n = 0
    for k, x, y, z, r, _ in d:
        if int(k) not in (1, 2): continue
        rnd = (x * .731 + z * .417) % 1.0
        if rnd < .06: continue
        o = 1.72 if k == 1 else 1.95; lx, lz = x - np.sin(r) * o, z - np.cos(r) * o; H = 8.3 if k == 1 else 8.85; col = np.array([1., .65, .35] if (k == 1 and rnd < .55) else [1., .90, .75], np.float32); i, j = int((lx + 2048) / 2), int((lz + 2048) / 2); n += 1
        y0, y1, x0, x1 = max(j - 14, 0), min(j + 15, 2048), max(i - 14, 0), min(i + 15, 2048); Y, X = np.mgrid[y0:y1, x0:x1]; dx = X * 2 - 2047 - lx; dz = Y * 2 - 2047 - lz; q = dx * dx + dz * dz; dist = np.sqrt(q + H * H); c = H / dist; a = np.arccos(c) / np.deg2rad(68); cone = np.clip(1 - a ** 1.6, 0, 1); nd = dist / 21; fall = np.clip(1 - nd ** 4, 0, 1) ** 2 / dist ** 1.35; L[y0:y1, x0:x1] += (fall * cone * c)[..., None] * col
    m = L.max(); print('lamps', n, 'brightest', m); P.add('lamps', (srgb(np.clip(L / .062, 0, 1)) * 255).astype(np.uint8), DXT1, True, levels=6)
if __name__ == '__main__': main()
