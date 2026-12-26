extends Node
## Ground surface shared by rendering and physics: 1 m height map plus streamed 25 cm tiles.
## Coordinates: x east, z south, y up (metres above sea level), origin in the middle of the map.
const SIZE := 4096
const HALF := 2048.0
const TILE := 128.0
const LAYERS := 25
enum Surf { ASPHALT, OLD_ASPHALT, GRAVEL, DIRT, GRASS, FOREST, SOIL, PAVING }

var meta: Dictionary
var h0 := 0.0
var hs := 0.0
var _h: PackedByteArray
var height_tex: ImageTexture
var tiles_tex: Texture2DArray
var page_tex: ImageTexture
var _page: Image
var cover: Image
var info: Image
var _index: PackedInt32Array
var _file: FileAccess
var _slots := {}          # Vector2i -> layer
var _data := {}           # Vector2i -> PackedByteArray (RGBA, 512x512), used by physics
var _free: Array[int] = []
var _want := {}
var _jobs := {}
var _mutex := Mutex.new()
var _blank: Image
var _noise: PackedByteArray
var minmax: PackedFloat32Array

func _ready() -> void:
	meta = JSON.parse_string(FileAccess.get_file_as_string("res://world/world.json"))
	h0 = meta.h0
	hs = (meta.h1 - meta.h0) / 65535.0
	_h = FileAccess.get_file_as_bytes("res://world/height.bin").decompress(SIZE * SIZE * 2, FileAccess.COMPRESSION_ZSTD)
	height_tex = ImageTexture.create_from_image(Image.create_from_data(SIZE, SIZE, false, Image.FORMAT_R16, _h))
	minmax = FileAccess.get_file_as_bytes("res://world/minmax.bin").to_float32_array()
	cover = (load("res://world/cover.png") as Texture2D).get_image()
	info = (load("res://world/info.png") as Texture2D).get_image()
	if cover.is_compressed(): cover.decompress()
	if info.is_compressed(): info.decompress()
	_file = FileAccess.open("res://world/ground.bin", FileAccess.READ)
	_index = _file.get_buffer(8192).to_int32_array()
	_blank = Image.create(512, 512, true, Image.FORMAT_RGBA8)
	_blank.fill(Color(0, 0, 0.4314, 1))
	_blank.generate_mipmaps()
	var imgs: Array[Image] = []
	for i in LAYERS:
		imgs.append(_blank)
		_free.append(i)
	tiles_tex = Texture2DArray.new()
	tiles_tex.create_from_images(imgs)
	_page = Image.create(32, 32, false, Image.FORMAT_R8)
	_page.fill(Color(0, 0, 0))
	page_tex = ImageTexture.create_from_image(_page)
	# tileable small relief for open ground; the terrain shader uses the same image
	var n := FastNoiseLite.new()
	n.seed = 5; n.frequency = 0.045; n.fractal_octaves = 4
	var im := n.get_seamless_image(256, 256)
	im.convert(Image.FORMAT_L8)
	_noise = im.get_data()
	relief_tex = ImageTexture.create_from_image(im)
var relief_tex: ImageTexture

func base_height(x: float, z: float) -> float:
	var u := clampf(x + HALF, 0.0, SIZE - 1.001)
	var v := clampf(z + HALF, 0.0, SIZE - 1.001)
	var i := int(u); var j := int(v)
	var a := u - i; var b := v - j
	var o := (j * SIZE + i) * 2
	var t := lerpf(_h.decode_u16(o), _h.decode_u16(o + 2), a)
	o += SIZE * 2
	return h0 + hs * lerpf(t, lerpf(_h.decode_u16(o), _h.decode_u16(o + 2), a), b)

func relief(x: float, z: float) -> float:
	## 16 m tile, +-3.5 cm, bilinear like the shader
	var u := fposmod(x * 16.0 - 0.5, 256.0); var v := fposmod(z * 16.0 - 0.5, 256.0)
	var i := int(u); var j := int(v); var a := u - i; var b := v - j
	var i1 := (i + 1) & 255; var j1 := ((j + 1) & 255) * 256; j = (j & 255) * 256; i = i & 255
	return (lerpf(lerpf(_noise[j + i], _noise[j + i1], a), lerpf(_noise[j1 + i], _noise[j1 + i1], a), b) / 255.0 - 0.5) * 0.07

func _tile_at(x: float, z: float) -> PackedByteArray:
	return _data.get(Vector2i(int(floor((x + HALF) / TILE)), int(floor((z + HALF) / TILE))), PackedByteArray())

## returns [height, surface, paved distance, wetness bowl depth]
func probe(x: float, z: float) -> Array:
	var h := base_height(x, z)
	var d := _tile_at(x, z)
	var dp := -3.2; var dg := -3.2; var m := 0.0
	if not d.is_empty():
		var p := fposmod(x + HALF, TILE) * (508.0 / TILE) + 1.5
		var q := fposmod(z + HALF, TILE) * (508.0 / TILE) + 1.5
		var i := int(p); var j := int(q); var a := p - i; var b := q - j
		var o := (j * 512 + i) * 4; var o2 := o + 2048
		dp = (lerpf(lerpf(d[o], d[o + 4], a), lerpf(d[o2], d[o2 + 4], a), b) - 128.0) * 0.025
		dg = (lerpf(lerpf(d[o + 1], d[o + 5], a), lerpf(d[o2 + 1], d[o2 + 5], a), b) - 128.0) * 0.025
		m = lerpf(lerpf(d[o + 2], d[o + 6], a), lerpf(d[o2 + 2], d[o2 + 6], a), b) / 255.0 * 0.30 - 0.13
	var off := (1.0 - smoothstep(-0.2, 0.15, dp)) * (1.0 - smoothstep(-0.2, 0.2, dg))
	h += m + relief(x, z) * off
	var s := Surf.GRASS
	var ci := clampi(int((x + HALF) * 0.5), 0, 2047); var cj := clampi(int((z + HALF) * 0.5), 0, 2047)
	if dp > 0.0:
		s = Surf.ASPHALT if info.get_pixel(ci, cj).r > 0.45 else Surf.OLD_ASPHALT
	elif dg > 0.0:
		var c := info.get_pixel(ci, cj)
		s = Surf.PAVING if c.b > 0.45 else (Surf.GRAVEL if c.g > 0.5 else Surf.DIRT)
	else:
		var c := cover.get_pixel(ci, cj)
		if c.r > 0.5: s = Surf.FOREST
		elif c.g > 0.45: s = Surf.SOIL
	return [h, s, dp, m]

func height(x: float, z: float) -> float:
	return probe(x, z)[0]

func normal(x: float, z: float, e := 0.5) -> Vector3:
	return Vector3(base_height(x - e, z) - base_height(x + e, z), 2.0 * e, base_height(x, z - e) - base_height(x, z + e)).normalized()

func node_range(x: float, z: float, size: float) -> Vector2:
	var i0 := clampi(int((x + HALF) / 32.0), 0, 127); var j0 := clampi(int((z + HALF) / 32.0), 0, 127)
	var n := maxi(1, int(size / 32.0))
	var lo := 1e9; var hi := -1e9
	var st := maxi(1, n / 8)
	for j in range(j0, mini(j0 + n, 128)):
		if n > 16 and j % st: continue
		for i in range(i0, mini(i0 + n, 128)):
			var o := (j * 128 + i) * 2
			lo = minf(lo, minmax[o]); hi = maxf(hi, minmax[o + 1])
	return Vector2(lo - 1.0, hi + 1.0)

## keeps the tiles around the rider loaded; decoding runs on worker threads
func stream(p: Vector3, block := false) -> void:
	var cx := int(floor((p.x + HALF) / TILE)); var cz := int(floor((p.z + HALF) / TILE))
	_want.clear()
	for dz in range(-2, 3):
		for dx in range(-2, 3):
			var k := Vector2i(cx + dx, cz + dz)
			if k.x >= 0 and k.y >= 0 and k.x < 32 and k.y < 32: _want[k] = true
	for k in _slots.keys():
		if not _want.has(k):
			_free.append(_slots[k]); _slots.erase(k); _data.erase(k)
			_page.set_pixel(k.x, k.y, Color(0, 0, 0)); page_tex.update(_page)
	for k: Vector2i in _want:
		if _slots.has(k) or _jobs.has(k): continue
		var o := (k.y * 32 + k.x) * 2
		if _index[o + 1] == 0:
			continue
		_file.seek(_index[o])
		var raw := _file.get_buffer(_index[o + 1])
		if block:
			_done(k, _decode(raw))
		else:
			_jobs[k] = WorkerThreadPool.add_task(func() -> void:
				var im := _decode(raw)
				_done.call_deferred(k, im))

func _decode(raw: PackedByteArray) -> Image:
	var im := Image.new()
	im.load_webp_from_buffer(raw)
	im.convert(Image.FORMAT_RGBA8)
	im.generate_mipmaps()
	return im

func _done(k: Vector2i, im: Image) -> void:
	if _jobs.has(k): WorkerThreadPool.wait_for_task_completion(_jobs[k])
	_jobs.erase(k)
	if not _want.has(k) or _free.is_empty(): return
	var l: int = _free.pop_back()
	_slots[k] = l
	_data[k] = im.get_data().slice(0, 512 * 512 * 4)
	tiles_tex.update_layer(im, l)
	_page.set_pixel(k.x, k.y, Color((l + 1) / 255.0, 0, 0)); page_tex.update(_page)

func _exit_tree() -> void:
	for t in _jobs.values(): WorkerThreadPool.wait_for_task_completion(t)
	_jobs.clear()
