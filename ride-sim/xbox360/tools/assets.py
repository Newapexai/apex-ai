"""Sounds -> Media/sounds.pak, letters -> Media/font.bin"""
import glob, json, soundfile as sf
from PIL import ImageDraw, ImageFont
from be import *
from be import _dxt
def sounds():
    L = []
    for f in sorted(glob.glob(os.path.join(GAME, 'snd', '*.ogg'))):
        x, r = sf.read(f, dtype='float32', always_2d=True); ch = x.shape[1]; n = len(x) // 2 * 2; d = b''
        for c in range(ch): s = np.ascontiguousarray(np.clip(x[:n, c] * 32767, -32768, 32767).astype(np.int16)); o = np.zeros(n // 2, np.uint8); _dxt.adpcm(s.ctypes.data_as(ctypes.c_void_p), n, o.ctypes.data_as(ctypes.c_void_p)); d += o.tobytes()
        L.append((os.path.basename(f)[:-4], r, ch, n, d + bytes(-len(d) % 4)))
    o = 4 + len(L) * 40; h = struct.pack('>I', len(L)); print(max(len(l[0]) for l in L))
    for n, r, ch, k, d in L: h += struct.pack('>24s4I', n.encode(), r, ch, k, o); o += len(d)
    save('sounds.pak', h + b''.join(l[4] for l in L))
def font():
    names = json.load(open(os.path.join(GAME, 'world', 'world.json'))); extra = '·×°–—…’“”•©ăâîșțĂÂÎȘȚşţŞŢöüé' + ''.join(names['street_names']) + str(names.get('credits', '')); full = sorted(set(chr(c) for c in range(32, 127)) | {c for c in extra if ord(c) > 126}); digits = sorted('0123456789 .-%')      # in code order: the game searches by halves
    F = [('Barlow-Medium', 18, full), ('Barlow-Medium', 23, full), ('Barlow-SemiBold', 36, full), ('Barlow-SemiBold', 22, full), ('BarlowSemiCondensed-SemiBold', 64, digits), ('BarlowSemiCondensed-SemiBold', 30, [chr(c) for c in range(32, 127)])]; W, H = 1024, 1024; im = Image.new('L', (W, H), 0); x = y = 2; row = 0; out = struct.pack('>I', len(F))
    def place(w, h):
        nonlocal x, y, row
        if x + w + 2 > W: x = 2; y += row + 2; row = 0
        r = (x, y); x += w + 2; row = max(row, h); assert y + h < H, 'atlas full'; return r
    for name, size, chars in F:
        f = ImageFont.truetype(os.path.join(GAME, 'fonts', name + '.ttf'), size); asc, desc = f.getmetrics(); G = []
        for c in chars:
            x0, y0, x1, y1 = f.getbbox(c, anchor='ls'); x0 -= 1; y0 -= 1; x1 += 1; y1 += 1; w, h = x1 - x0, y1 - y0; px, py = place(w, h); g = Image.new('L', (w, h), 0); ImageDraw.Draw(g).text((-x0, -y0), c, font=f, fill=255, anchor='ls'); im.paste(g, (px, py)); G.append((ord(c), px, py, w, h, x0, y0, round(f.getlength(c) * 16)))
        out += struct.pack('>4h', size, asc, desc, len(G)) + b''.join(struct.pack('>H7h', *g) for g in G)
    # shapes: a disc, a soft disc, a white square
    S = []
    for k in range(2):
        px, py = place(64, 64); yy, xx = np.mgrid[0:64, 0:64]; r = np.hypot(xx - 31.5, yy - 31.5); a = np.clip(31 - r, 0, 1) if k == 0 else np.clip(1 - r / 31.5, 0, 1) ** 2; im.paste(Image.fromarray((a * 255).astype(np.uint8)), (px, py)); S.append((px, py, 64, 64))
    px, py = place(8, 8); im.paste(255, (px, py, px + 8, py + 8)); S.append((px + 2, py + 2, 4, 4)); out += b''.join(struct.pack('>4h', *s) for s in S); print('atlas used to row', y + row); out += bytes(-len(out) % 4); save('font.bin', struct.pack('>I', len(out)) + out + im.tobytes()); im.save(os.path.join(TMP, 'font.png'))
    txt = names.get('credits', ''); save('credits.txt', txt.encode())
if __name__ == '__main__': sounds(); font()
