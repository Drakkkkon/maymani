extends RefCounted
class_name Flat
# Плоский участок 500×500 клеток (режим «Колонии»). Клетка k = j*P + i; i — по оси X, j — по оси Z.
# Функции названы так же, как в G (сфера), чтобы симуляция из main.gd переносилась почти без правок.

const P := 500
const NC := P * P
const CELL := 0.5890486
const HALF := P * CELL / 2.0
const R := 24.0

const OFF := [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1), Vector2i(1, 1), Vector2i(1, -1), Vector2i(-1, 1), Vector2i(-1, -1)]

static func cdir(_f: int, fi: float, fj: float) -> Vector3:
	return Vector3((fi - P * .5) * CELL, 0.0, (fj - P * .5) * CELL)

static func cpos(k: int) -> Vector3:
	return cdir(0, (k % P) + .5, (k / P) + .5)

static func cell_of(d: Vector3) -> int:
	var i := clampi(int(floor(d.x / CELL + P * .5)), 0, P - 1)
	var j := clampi(int(floor(d.z / CELL + P * .5)), 0, P - 1)
	return j * P + i

static func fij(k: int) -> Vector3i:
	return Vector3i(0, k % P, k / P)

static func cell_fwd(_k: int) -> Vector3:
	return Vector3(0, 0, 1)

static func nb(k: int, q: int) -> int:
	var o: Vector2i = OFF[q]
	var i: int = k % P + o.x
	var j: int = k / P + o.y
	if i < 0 or j < 0 or i >= P or j >= P:
		return k
	return j * P + i

static func neighbor(k: int, di: float, dj: float) -> int:
	var i := clampi((k % P) + int(di), 0, P - 1)
	var j := clampi((k / P) + int(dj), 0, P - 1)
	return j * P + i

static func cell_flat(_k: int) -> bool:
	return true

static func cell_h(_k: int) -> float:
	return 0.0

static func surf(d: Vector3, lift: float = 0.0) -> Vector3:
	return Vector3(d.x, lift, d.z)

static func basis_from(_d: Vector3, hint: Vector3, yaw: float = 0.0) -> Basis:
	var f := Vector3(hint.x, 0.0, hint.z)
	if f.length_squared() < 1e-8:
		f = Vector3(1, 0, 0)
	f = f.normalized()
	var b := Basis(Vector3.UP.cross(f).normalized(), Vector3.UP, f)
	if yaw != 0.0:
		b = b * Basis(Vector3.UP, yaw)
	return b

# сместиться от точки на расстояние ang*R в направлении bearing
static func offset(base: Vector3, ang: float, bearing: float) -> Vector3:
	var t := Vector3(sin(bearing), 0.0, -cos(bearing))
	return base + t * (ang * R)
