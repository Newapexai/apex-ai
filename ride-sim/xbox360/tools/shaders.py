"""Expands shaders/*.glsl (includes, variants, night versions) into plain files for the console compiler and for the PC test build, and writes the table C uses.
usage: shaders.py OUT_DIR"""
import glob, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(HERE, '..', 'shaders'); OUT = sys.argv[1]
# curve fitted to the PC version's film look, tools/film_fit.py
FILM = {'FILM_SAT': '0.93', 'FILM_A': '1.0', 'FILM_B': '0.02', 'FILM_C': '1.0', 'FILM_D': '0.5', 'FILM_E': '0.04'}
if os.path.exists(os.path.join(HERE, 'film.txt')): FILM = dict(l.split() for l in open(os.path.join(HERE, 'film.txt')) if l.strip() and l[0] != '#')
def inc(name, seen=()):
    out = []
    for l in open(os.path.join(SRC, name)):
        m = re.match(r'\s*#include "(.+)"', l); out.append(inc(m[1]) if m else l)
    return ''.join(out)
def cpp(text, defs):
    r = subprocess.run(['cpp', '-P', '-undef', '-nostdinc', '-w'] + [f'-D{k}={v}' for k, v in defs.items()], input=text, capture_output=True, text=True); assert r.returncode == 0, r.stderr; return r.stdout
def clean(t):
    # a sampler nobody reads would still take a slot
    for m in re.findall(r'layout\(binding = \d+\) uniform sampler2D (\w+);', t):
        if len(re.findall(r'\b%s\b' % m, t)) == 1: t = re.sub(r'layout\(binding = \d+\) uniform sampler2D %s;\n?' % m, '', t)
    return t
progs = []; stages = {}      # text -> name
def stage(kind, text, name):
    k = (kind, text)
    if k not in stages: stages[k] = name
    return stages[k]
for f in sorted(glob.glob(os.path.join(SRC, '*.glsl'))):
    raw = open(f).read()
    if '//@variant' not in raw: continue
    raw = inc(os.path.basename(f)); head, rest = raw.split('//@vs\n'); vs, ps = rest.split('//@ps\n'); common = ''.join(l for l in head.splitlines(True) if not l.startswith('//')); night = '//@nights' in head
    for m in re.findall(r'//@variant (.+)', head):
        w = m.split(); base = dict(FILM); base.update({x: 1 for x in w[1:]})
        if w[0].startswith('terrain') and 'NEAR' in w: vv = [('', {}), ('_w', {'WETV': 1}), ('_n', {'DARK': 1}), ('_nw', {'DARK': 1, 'WETV': 1})]
        elif night: vv = [('', {}), ('_n', {'DARK': 1})]
        else: vv = [('', {})]
        for suf, d in vv:
            de = {**base, **d}; n = w[0] + suf; v = clean(cpp(common + vs, de)); p = clean(cpp(common + ps, de)); progs.append((n, stage('vert', v, n), stage('frag', p, n)))
os.makedirs(os.path.join(OUT, 'xe'), exist_ok=True); os.makedirs(os.path.join(OUT, 'gl'), exist_ok=True); keep = set()
def put(p, t):
    keep.add(os.path.abspath(p))
    if not os.path.exists(p) or open(p).read() != t: open(p, 'w').write(t)
smp = lambda t: sorted(int(x) for x in re.findall(r'layout\(binding = (\d+)\) uniform sampler2D', t))
def own(kind, t):      # OpenGL links both stages into one program: a texture both use under different numbers needs two names
    if kind == 'vert':
        for m in re.findall(r'uniform sampler2D (\w+);', t): t = re.sub(r'\b%s\b' % m, 'v_' + m, t)
    return t
# The console's shader compiler takes the length of two numbers over all four of the register, so whatever else is in there counts too; its dot does not
FIX = ''.join(f'float length_({v} v) {{ return sqrt(dot(v, v)); }}\nfloat distance_({v} a, {v} b) {{ {v} v = a - b; return sqrt(dot(v, v)); }}\n{v} normalize_({v} v) {{ return v * inversesqrt(dot(v, v)); }}\n' for v in ('vec2', 'vec3')) + ''.join(f'#define {f} {f}_\n' for f in ('length', 'distance', 'normalize'))
for (kind, t), n in stages.items():
    assert 'gl_VertexIndex' not in t or 'gl_InstanceIndex' in t, f'{n}: gfx_x360.c gives only instanced shaders their first corner'
    put(os.path.join(OUT, 'xe', f'{n}.{kind}'), '#version 450\n' + FIX + t); put(os.path.join(OUT, 'gl', f'{n}.{kind}'), '#version 450\n#define gl_InstanceIndex gl_InstanceID\n#define gl_VertexIndex gl_VertexID\n' + own(kind, t))
for d in ('xe', 'gl'):
    for f in glob.glob(os.path.join(OUT, d, '*')):
        if os.path.abspath(f) not in keep: os.remove(f)
text = {n: (k, t) for (k, t), n in []}; T = {(n, k): t for (k, t), n in stages.items()}
# The chip has 32 places for textures, for both stages together, and vertex streams take theirs from 31 down: pixel textures 0 to 22, corners' 23 to 25
VT_SLOT, VT_MAX = 23, 3
for n, v, p in progs: a, b = len(smp(T[v, 'vert'])), len(smp(T[p, 'frag'])); assert b <= VT_SLOT and a <= VT_MAX, f'{n}: {b} pixel textures and {a} vertex textures do not fit'
h = f'// made by tools/shaders.py\n#pragma once\nenum {{ VT_SLOT = {VT_SLOT} }};\nenum {{\n' + ''.join(f'\tS_{n.upper()},\n' for n, _, _ in progs) + '\tS_COUNT,\n};\n'
h += '#ifdef SHADER_TABLE\ntypedef struct { const char *name, *vs, *ps; int vn, pn; unsigned char vb[4], pb[28]; } ShaderRow;\nstatic const ShaderRow shader_rows[] = {\n'
for n, v, p in progs: a, b = smp(T[v, 'vert']), smp(T[p, 'frag']); h += f'\t{{ "{n}", "{v}", "{p}", {len(a)}, {len(b)}, {{ {", ".join(map(str, a)) or 0} }}, {{ {", ".join(map(str, b)) or 0} }} }},\n'
h += '};\n#ifdef XENON\nstatic const XsdkBuiltShader *const shader_built[][2] = {\n' + ''.join(f'\t{{ &{v}_vert, &{p}_frag }},\n' for n, v, p in progs) + '};\n#endif\n#endif\n'; put(os.path.join(OUT, 'shader_table.h'), h)
put(os.path.join(OUT, 'shaders.txt'), '\n'.join(sorted(f'{n}.{k}' for (k, t), n in stages.items())) + '\n'); print(len(progs), 'programs,', len(stages), 'stages')
