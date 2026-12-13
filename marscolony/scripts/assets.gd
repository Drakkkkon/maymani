extends RefCounted
class_name Assets
# Loads the .glb models and creates instances scaled by target width (same as inst() in the prototype)
const NAMES := ["basemodule_A", "basemodule_B", "basemodule_D", "cargodepot_A", "drill_structure", "spacetruck",
	"rocks_A", "rocks_B", "rock_A", "rock_B", "crate_tomatoes", "crate_carrots", "crate_potatoes", "crate_onions",
	"tree_single_A", "tree_single_B", "food_ingredient_tomato", "road_straight", "watertower", "rover",
	"cliff_02", "boulder_03", "boulders_01", "mountainside"]
var T := {}
var road_mat: StandardMaterial3D

func setup() -> void:
	road_mat = StandardMaterial3D.new()
	road_mat.albedo_color = Color(.93, .95, .97)
	road_mat.metallic_specular = 0.8
	road_mat.roughness = 0.35
	for n in NAMES:
		var ps: PackedScene = load("res://models/%s.glb" % n)
		var root := ps.instantiate() as Node3D
		var bb := _aabb(root, Transform3D.IDENTITY)
		T[n] = {"ps": ps, "w": maxf(bb.size.x, bb.size.z), "minY": bb.position.y, "hgt": bb.size.y, "cx": bb.get_center().x, "cz": bb.get_center().z}
		if n == "rover":
			_each_mesh(root, func(m: MeshInstance3D):
				for i in m.mesh.get_surface_count():
					var mt := m.mesh.surface_get_material(i)
					if mt is BaseMaterial3D:
						mt.metallic = 0.0
						mt.roughness = 0.85
						mt.emission_enabled = true
						mt.emission = Color(.12, .12, .12)
						mt.emission_energy_multiplier = 1.0)
		root.free()

func _each_mesh(n: Node, f: Callable) -> void:
	if n is MeshInstance3D:
		f.call(n)
	for c in n.get_children():
		_each_mesh(c, f)

func _aabb(n: Node, xf: Transform3D) -> AABB:
	var out := AABB()
	var has := false
	if n is MeshInstance3D and n.mesh:
		out = xf * n.mesh.get_aabb()
		has = true
	for c in n.get_children():
		if c is Node3D:
			var b := _aabb(c, xf * c.transform)
			if b.size != Vector3.ZERO or b.position != Vector3.ZERO:
				out = b if not has else out.merge(b)
				has = true
	return out

func inst(name: String, target_w: float, ghost: bool = false) -> Node3D:
	var t: Dictionary = T[name]
	var holder := Node3D.new()
	var c := (t.ps as PackedScene).instantiate() as Node3D
	holder.add_child(c)
	var k: float = target_w / t.w
	c.scale = Vector3.ONE * k
	c.position = Vector3(-t.cx * k, -t.minY * k, -t.cz * k)
	holder.set_meta("model", c)
	holder.set_meta("k", k)
	holder.set_meta("name", name)
	_each_mesh(c, func(m: MeshInstance3D):
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if name == "road_straight":
			m.material_override = road_mat
		if ghost:
			m.transparency = 0.3)
	return holder

func inst_h(name: String, h: float) -> Node3D:
	var t: Dictionary = T[name]
	return inst(name, h * t.w / t.hgt)

func find_nodes(n: Node, part: String, out: Array = []) -> Array:
	if String(n.name).findn(part) >= 0 and n is Node3D:
		out.append(n)
	for c in n.get_children():
		find_nodes(c, part, out)
	return out

func height(name: String) -> float:
	return T[name].hgt

# Куча одинаковых камней в ОДНОМ объекте (MultiMesh): 1 вызов отрисовки вместо 5-10.
# entries: [x, y, z, ширина, поворот, растяжение по высоте]; k — общий масштаб кучи.
func cluster(name: String, entries: Array, k: float) -> Node3D:
	var t: Dictionary = T[name]
	var root := (t.ps as PackedScene).instantiate() as Node3D
	var parts := []
	_collect(root, Transform3D.IDENTITY, parts)
	var holder := Node3D.new()
	for part in parts:
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = part.mesh
		mm.instance_count = entries.size()
		for i in entries.size():
			var e: Array = entries[i]
			var s: float = e[3] * k / t.w
			var te := Transform3D(Basis(Vector3.UP, e[4]) * Basis.from_scale(Vector3(1, e[5], 1)),
				Vector3(e[0] * k, e[1] * k - e[3] * k * .12, e[2] * k))
			var tm := Transform3D(Basis.from_scale(Vector3.ONE * s), Vector3(-t.cx * s, -t.minY * s, -t.cz * s))
			mm.set_instance_transform(i, te * tm * part.xf)
		var mi := MultiMeshInstance3D.new()
		mi.multimesh = mm
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		holder.add_child(mi)
	root.free()
	return holder

func _collect(n: Node, xf: Transform3D, out: Array) -> void:
	if n is MeshInstance3D and n.mesh:
		out.append({"mesh": n.mesh, "xf": xf})
	for c in n.get_children():
		if c is Node3D:
			_collect(c, xf * c.transform, out)
