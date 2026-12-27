"""Shared helpers: big-endian output, the texture pack, image tools."""
import ctypes, os, struct, subprocess, sys, zlib, numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
HERE = os.path.dirname(os.path.abspath(__file__)); GAME = os.path.join(HERE, '..', '..', 'game'); MEDIA = os.environ.get('MEDIA', os.path.join(HERE, '..', 'Media')); TMP = os.environ.get('TMPDIR_X360', os.path.join(HERE, '..', 'build')); os.makedirs(MEDIA, exist_ok=True); os.makedirs(TMP, exist_ok=True)
_so = os.path.join(TMP, 'libdxt.so')
if not os.path.exists(_so) or os.path.getmtime(_so) < os.path.getmtime(os.path.join(HERE, 'dxt.c')): subprocess.check_call(['gcc', '-O3', '-shared', '-fPIC', '-fopenmp', os.path.join(HERE, 'dxt.c'), '-o', _so, '-lm'])
_dxt = ctypes.CDLL(_so)
DXT1, DXT5, R8, RGBA8, DXT5A = 0, 1, 2, 3, 4      # the numbers game code knows formats by (src/gfx.h)
_CODE = {DXT1: 1, DXT5: 5, DXT5A: 4}
def encode(im, fmt, normal=False):
    im = np.ascontiguousarray(im.astype(np.uint8)); h, w = im.shape[:2]
    if fmt == R8: return im.reshape(h, w, -1)[:, :, 0].tobytes()
    if im.ndim == 2 or im.shape[2] == 1: im = np.repeat(im.reshape(h, w, 1), 4, 2)
    if im.shape[2] == 3: im = np.dstack([im, np.full((h, w), 255, np.uint8)])
    if fmt == RGBA8: return im.tobytes()
    im = np.ascontiguousarray(im); out = np.zeros(((h + 3) // 4) * ((w + 3) // 4) * (8 if fmt != DXT5 else 16), np.uint8); _dxt.dxt_encode(im.ctypes.data_as(ctypes.c_void_p), w, h, _CODE[fmt], int(normal), out.ctypes.data_as(ctypes.c_void_p)); return out.tobytes()
def lin(c): return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def srgb(c): c = np.clip(c, 0, 1); return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
def half(a):
    h, w = a.shape[:2]
    if h > 1: a = (a[0:h // 2 * 2:2] + a[1::2]) * .5
    if w > 1: a = (a[:, 0:w // 2 * 2:2] + a[:, 1::2]) * .5
    return a
def resize(im, w, h, color=False):
    """box filter down by whole powers of two, colours in linear light and weighted by alpha"""
    a = im.astype(np.float32) / 255
    if color: a[..., :3] = lin(a[..., :3])
    while a.shape[1] > w: a = half(a)
    assert a.shape[1] == w and a.shape[0] == h, (a.shape, w, h)
    if color: a[..., :3] = srgb(a[..., :3])
    return np.clip(a * 255 + .5, 0, 255).astype(np.uint8)
def mips(im, color=False, normal=None, cutout=None, levels=99):
    """levels as uint8 images. normal: (i, j) channels holding a normal's x and y, renormalised. cutout: alpha threshold whose coverage every level keeps"""
    a = im.astype(np.float32) / 255
    if a.ndim == 2: a = a[..., None]
    if color: a[..., :3] = lin(a[..., :3])
    out = []; cov = None
    if cutout is not None: cov = (a[..., 3] > cutout).mean()
    while True:
        b = a.copy()
        if color: b[..., :3] = np.sqrt(np.clip(b[..., :3], 0, 1))      # shaders undo this with one multiply, c * c
        if cutout is not None and out:
            lo, hi = .3, 6.
            for _ in range(14):
                m = (lo + hi) / 2
                if (a[..., 3] * m > cutout).mean() < cov: lo = m
                else: hi = m
            b[..., 3] = np.clip(a[..., 3] * hi, 0, 1)
        out.append(np.clip(b * 255 + .5, 0, 255).astype(np.uint8))
        if len(out) >= levels or (a.shape[0] == 1 and a.shape[1] == 1): break
        if cutout is not None:      # colour does not bleed in from clear texels
            w = a[..., 3:4] + 1e-3; c = half(a[..., :3] * w) / half(w); al = half(a[..., 3:4]); a = np.concatenate([c, al], 2)
        else: a = half(a)
        if normal:
            i, j = normal; x = a[..., i] * 2 - 1; y = a[..., j] * 2 - 1; l = np.maximum(np.sqrt(x * x + y * y), 1.0); a[..., i] = x / l * .5 + .5; a[..., j] = y / l * .5 + .5
    return out
class Pack:
    """textures.pak: count, then per texture name[24] format gamma w h levels offset size, then the levels, big-endian"""
    def __init__(s): s.e = []
    def add(s, name, im, fmt, color=False, normal=None, cutout=None, levels=99):
        # packed mip tails are the SDK's business; every level down to 1 x 1 is given
        L = mips(im, color, normal, cutout, levels); d = b''.join(encode(x, fmt, normal is not None) for x in L); h, w = im.shape[:2]; s.e.append((name, fmt, int(color), w, h, len(L), d)); print(f'  {name:16s} {w}x{h} x{len(L)} {["DXT1","DXT5","R8","RGBA8","DXT5A"][fmt]:6s} {len(d)/1048576:.2f} MB', flush=True)
    def write(s, file):
        o = 4 + len(s.e) * 52; t = b''
        for n, f, g, w, h, l, d in s.e: t += struct.pack('>24s7I', n.encode(), f, g, w, h, l, o, len(d)); o += len(d)
        with open(os.path.join(MEDIA, file), 'wb') as f:
            f.write(struct.pack('>I', len(s.e)) + t)
            for e in s.e: f.write(e[6])
        print(file, '%.1f MB' % (o / 1048576))
def squeeze(b): return zlib.compress(b, 9)[2:-4]      # raw deflate
def save(name, b):
    with open(os.path.join(MEDIA, name), 'wb') as f: f.write(b)
    print(f'{name} {len(b)/1048576:.2f} MB', flush=True)
def snorm16(v, s): return np.clip(np.round(np.asarray(v, np.float64) / s * 32767), -32767, 32767).astype(np.int64)
def two16(a, b): return ((np.asarray(a) & 0xFFFF) | ((np.asarray(b) & 0xFFFF) << 16)).astype(np.uint32)      # first component in the low bits
def four8(a, b, c, d): f = lambda v: np.asarray(v).astype(np.int64) & 0xFF; return (f(a) | f(b) << 8 | f(c) << 16 | f(d) << 24).astype(np.uint32)
def s8(v): return np.clip(np.round(np.asarray(v, np.float64) * 127), -127, 127).astype(np.int64)
def u8(v): return np.clip(np.round(np.asarray(v, np.float64) * 255), 0, 255).astype(np.int64)
