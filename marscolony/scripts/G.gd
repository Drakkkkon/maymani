extends Node
# Global data + grid math. Formulas are the same as in the web prototype.
const R := 24.0
const N := 64
const CELL := R * PI / 2.0 / N
const M := 256
const MS := M + 1
const NCELLS := 6 * N * N
const VERSION := "0.3.1"
const VERSION_CODE := 4

var FN: Array[Vector3] = [Vector3(1,0,0), Vector3(-1,0,0), Vector3(0,1,0), Vector3(0,-1,0), Vector3(0,0,1), Vector3(0,0,-1)]
var FU: Array[Vector3] = [Vector3(0,0,-1), Vector3(0,0,1), Vector3(1,0,0), Vector3(1,0,0), Vector3(1,0,0), Vector3(-1,0,0)]
var FV: Array[Vector3] = [Vector3(0,1,0), Vector3(0,1,0), Vector3(0,0,-1), Vector3(0,0,1), Vector3(0,1,0), Vector3(0,1,0)]

var htab: PackedFloat32Array
var cdirs: PackedVector3Array
var flat: PackedByteArray
var chs: PackedFloat32Array
var nbs: PackedInt32Array

# ---- settings (saved to user://settings.cfg)
var cfg := {}
const CFG_PATH := "user://settings.cfg"
var portrait := false
var world := {}   # выбранный мир (см. worlds.gd)
var plot := [0, 0, 0]   # открытый участок в режиме «Колонии»: грань, i, j

func default_cfg() -> Dictionary:
	var mobile := OS.has_feature("android") or OS.has_feature("ios")
	var res := 1.0
	var q := 2
	if mobile:
		# Подбор под телефон: ширина 3D-картинки ~820 px, слабые устройства (<=4 ядер или <3.5 ГБ) ещё ниже
		var sz := DisplayServer.screen_get_size()
		var w := float(mini(sz.x, sz.y))
		res = clampf(820.0 / maxf(w, 1.0), 0.5, 1.0)
		var mem: int = OS.get_memory_info().get("physical", -1)
		var weak := OS.get_processor_count() <= 4 or (mem > 0 and mem < 3500 * 1048576)
		if weak:
			res *= 0.8
		res = clampf(roundf(res * 20.0) / 20.0, 0.5, 1.0)
		q = 0 if weak else 1
	return {
		"quality": q, "res_scale": res, "fps": false, "grid": true, "fps30": false,
		"sens": 1.0, "invert": false, "fullscreen": false, "vsync": true, "auto_scale": true,
	}

func reset_cfg() -> void:
	cfg = default_cfg()

func _init() -> void:
	cfg = default_cfg()
	htab = _rd("htab.bin").to_float32_array()
	cdirs = _rd("cdir.bin").to_vector3_array()
	flat = _rd("flat.bin")
	chs = _rd("ch.bin").to_float32_array()
	nbs = _rd("nb.bin").to_int32_array()
	load_cfg()

func _rd(n: String) -> PackedByteArray:
	return FileAccess.get_file_as_bytes("res://data/" + n)

func load_cfg() -> void:
	var c := ConfigFile.new()
	if c.load(CFG_PATH) == OK:
		for k in cfg.keys():
			cfg[k] = c.get_value("s", k, cfg[k])

func save_cfg() -> void:
	var c := ConfigFile.new()
	for k in cfg.keys():
		c.set_value("s", k, cfg[k])
	c.save(CFG_PATH)

# ---------------- grid / terrain ----------------
func face_of(d: Vector3) -> int:
	var ax := absf(d.x); var ay := absf(d.y); var az := absf(d.z)
	if ax >= ay and ax >= az:
		return 0 if d.x > 0 else 1
	if ay >= az:
		return 2 if d.y > 0 else 3
	return 4 if d.z > 0 else 5

func hgt(d: Vector3) -> float:
	var f := face_of(d)
	var dn := d.dot(FN[f])
	var a := atan(d.dot(FU[f]) / dn) * 4.0 / PI
	var b := atan(d.dot(FV[f]) / dn) * 4.0 / PI
	var fi := clampf((a + 1.0) * 0.5 * M, 0.0, M - 0.0001)
	var fj := clampf((b + 1.0) * 0.5 * M, 0.0, M - 0.0001)
	var i0 := int(fi); var j0 := int(fj)
	var tx := fi - i0; var ty := fj - j0
	var base := f * MS * MS + i0 * MS + j0
	var h00 := htab[base]; var h01 := htab[base + 1]
	var h10 := htab[base + MS]; var h11 := htab[base + MS + 1]
	return lerpf(lerpf(h00, h01, ty), lerpf(h10, h11, ty), tx)

func surf(d: Vector3, lift: float = 0.0) -> Vector3:
	return d * (R + hgt(d) + lift)

func cell_of(d: Vector3) -> int:
	var f := face_of(d)
	var dn := d.dot(FN[f])
	var a := atan(d.dot(FU[f]) / dn) * 4.0 / PI
	var b := atan(d.dot(FV[f]) / dn) * 4.0 / PI
	var i := clampi(int(floor((a + 1.0) / 2.0 * N)), 0, N - 1)
	var j := clampi(int(floor((b + 1.0) / 2.0 * N)), 0, N - 1)
	return f * N * N + j * N + i

func fij(k: int) -> Vector3i:
	var f := k / (N * N)
	var r := k % (N * N)
	return Vector3i(f, r % N, r / N)

func cdir(f: int, fi: float, fj: float) -> Vector3:
	var a := tan((fi / N * 2.0 - 1.0) * PI / 4.0)
	var b := tan((fj / N * 2.0 - 1.0) * PI / 4.0)
	return (FN[f] + FU[f] * a + FV[f] * b).normalized()

func cell_dir(k: int) -> Vector3:
	return cdirs[k]

func cell_fwd(k: int) -> Vector3:
	var p := fij(k)
	return cdir(p.x, p.y + .5, p.z + 1.5) - cdir(p.x, p.y + .5, p.z - .5)

func neighbor(k: int, di: float, dj: float) -> int:
	var p := fij(k)
	return cell_of(cdir(p.x, p.y + .5 + di, p.z + .5 + dj))

func cell_flat(k: int) -> bool:
	return flat[k] != 0

func cell_h(k: int) -> float:
	return chs[k]

# orientation: up = dir, model forward (+Z of the glTF models) = hint projected on the surface
func basis_from(dir: Vector3, hint: Vector3, yaw: float = 0.0) -> Basis:
	var up := dir.normalized()
	var f := hint - up * hint.dot(up)
	if f.length_squared() < 1e-8:
		f = Vector3(1, 0, 0) - up * up.x
	f = f.normalized()
	var z := f
	var x := up.cross(z).normalized()
	var b := Basis(x, up, z)
	if yaw != 0.0:
		b = b * Basis(Vector3.UP, yaw)
	return b

func offset_dir(base: Vector3, ang: float, bearing: float) -> Vector3:
	var up := base
	var n := Vector3(0, 1, 0) - up * up.y
	if n.length_squared() < 1e-6:
		n = Vector3(0, 0, 1)
	n = n.normalized()
	var e := up.cross(n).normalized()
	var t := n * cos(bearing) + e * (-sin(bearing))
	var axis := up.cross(t).normalized()
	return up.rotated(axis, ang).normalized()

func fmt(n: float) -> String:
	var v := int(floor(n))
	if v >= 1000000:
		var s := "%.1f" % (v / 1e6)
		return s.trim_suffix(".0").replace(".", ",") + " млн"
	if v >= 10000:
		var s2 := ("%.0f" if v >= 100000 else "%.1f") % (v / 1e3)
		return s2.trim_suffix(".0").replace(".", ",") + " тыс"
	return fmt_full(v)

func fmt_full(n: float) -> String:
	var s := str(int(floor(n)))
	var out := ""
	var c := 0
	for i in range(s.length() - 1, -1, -1):
		out = s[i] + out
		c += 1
		if c % 3 == 0 and i > 0:
			out = " " + out
	return out
