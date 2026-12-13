extends Node
# Mars colony — Godot port of the Babylon.js prototype (same logic, same numbers)
const R := Flat.R
const N := Flat.P
const CELL := Flat.CELL
const PITCH := 0.6154797
const YAW := 0.7853982
const ZMIN := 6.0
const ZMAX := 150.0
const CH := 250            # rock per rover trip
const TRUCK_CAP := 1000    # rock per truck trip

var A: Assets
var ui: UI
var sv: SubViewport
var sv_tex: TextureRect
var cam: Camera3D
var root: Node3D          # planet root (rotates)
var tgt := Vector3.ZERO
var zoom := 14.0
var zoom_target := 14.0
var plot_key := ""
var light: DirectionalLight3D

var SX := 1.0
var SY := -1.0
var vx := 0.0
var vy := 0.0
var touches := {}
var last_pinch := 0.0
var mouse_drag := false
var grid_on := true
var hud_t := 0.0
var prod_t := 0.0
var fps_t := 0.0
var res_scale := 1.0
var occ_ver := 0
var oxygen := 0.0
var road_count := 0
var cull_items: Array = []
var buildings: Array = []
var rocks: Array = []
var units: Array = []
var fx: Array = []
var mat_cache := {}
var ghost_mode := false

var station: Dictionary
var S: Vector3
var HOME: Vector3
var drill: Node3D
var d1: Dictionary
var d2: Dictionary
var truck: Dictionary
var occ := {}

func _ready() -> void:
	var t_start := Time.get_ticks_msec()
	if G.world.is_empty():
		G.world = Worlds.create("Тест колоний", "colony", 3, 12345678, "wtest")
	plot_key = "%d_%d_%d" % [G.plot[0], G.plot[1], G.plot[2]]
	save_path = Worlds.plot_path(str(G.world.id), G.plot[0], G.plot[1], G.plot[2])
	rnd_state = 7 + int(G.world.get("seed", 1)) % 100000 + G.plot[0] * 977 + G.plot[1] * 131 + G.plot[2] * 17
	A = Assets.new()
	A.setup()
	_setup_view()
	_make_ground()
	_setup_astar()
	_make_decor()
	_make_station()
	_make_units()
	_make_rocks()
	_make_types()
	ui = UI.new()
	add_child(ui)
	ui.setup(self)
	ui.hint.text = "Тяните — двигать карту · щипок — масштаб"
	ui.home_pressed.connect(_on_home)
	ui.grid_pressed.connect(func(): grid_on = not grid_on)
	ui.zoom_in.connect(func(): zoom_target = clampf(zoom_target * .75, ZMIN, ZMAX))
	ui.zoom_out.connect(func(): zoom_target = clampf(zoom_target * 1.33, ZMIN, ZMAX))
	ui.pick_type.connect(enter_build)
	ui.ok_pressed.connect(_on_ok)
	ui.rot_pressed.connect(_on_rot)
	ui.no_pressed.connect(exit_build)
	ui.settings_changed.connect(apply_settings)
	ui.menu_opened.connect(func(): ui.render_menu(TYPES, ORDER, total("ore")))
	get_window().size_changed.connect(_on_resize)
	res_scale = G.cfg.res_scale
	apply_settings()
	_on_resize()
	grid_on = G.cfg.grid
	zoom_target = 14.0
	zoom = zoom_target
	_on_home()
	var ua := OS.get_cmdline_user_args()
	no_save = ("--nosave" in ua) or ("--shot" in ua and not ("--savetest" in ua))
	cloud = Cloud.new()
	add_child(cloud)
	cloud.setup(self)
	cloud.app = str(G.world.get("cloud", "marscolony")) + "_p" + plot_key
	cloud.remote_newer.connect(func(): get_tree().reload_current_scene())
	ui.bind_cloud(cloud)
	ui.worlds_pressed.connect(to_worlds)
	ui.show_back(true)
	ui.back_pressed.connect(to_planet)
	load_local()
	if not no_save:
		flush_save()
	print("colony ready in ", Time.get_ticks_msec() - t_start, " ms, rocks ", rocks.size())
	if "--shot" in ua:
		_shot_run()

# ------------------------------------------------------------------ view
func _setup_view() -> void:
	var bg := CanvasLayer.new()
	bg.layer = -10
	add_child(bg)
	var sky := ColorRect.new()
	sky.set_anchors_preset(Control.PRESET_FULL_RECT)
	sky.mouse_filter = Control.MOUSE_FILTER_IGNORE
	sky.color = Color(0.027, 0.02, 0.039)
	bg.add_child(sky)
	sv = SubViewport.new()
	sv.transparent_bg = true
	sv.disable_3d = false
	sv.size = Vector2i(800, 600)
	sv.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(sv)
	var l3 := CanvasLayer.new()
	l3.layer = -5
	add_child(l3)
	sv_tex = TextureRect.new()
	sv_tex.set_anchors_preset(Control.PRESET_FULL_RECT)
	sv_tex.texture = sv.get_texture()
	sv_tex.stretch_mode = TextureRect.STRETCH_SCALE
	sv_tex.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	sv_tex.mouse_filter = Control.MOUSE_FILTER_IGNORE
	l3.add_child(sv_tex)
	var env := Environment.new()
	env.background_mode = Environment.BG_CLEAR_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(1.0, .93, .88)
	env.ambient_light_energy = 0.55
	var we := WorldEnvironment.new()
	we.environment = env
	sv.add_child(we)
	light = DirectionalLight3D.new()
	light.light_energy = 1.2
	light.shadow_enabled = false
	sv.add_child(light)
	light.transform = Transform3D(Basis.looking_at(Vector3(-0.5, -0.75, -0.4).normalized(), Vector3.UP), Vector3.ZERO)
	cam = Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.near = 1.0
	cam.far = 900.0
	sv.add_child(cam)
	root = Node3D.new()
	sv.add_child(root)

func _on_resize() -> void:
	var win := get_window().size
	var mobile := OS.has_feature("android") or OS.has_feature("ios")
	G.portrait = (win.y > win.x) if mobile else ("--portrait" in OS.get_cmdline_user_args())
	if not mobile and not G.portrait:
		get_window().min_size = Vector2i(960, 540)
	get_window().content_scale_size = Vector2i(390, 844) if G.portrait else Vector2i(960, 540)
	var sc := res_scale
	sv.size = Vector2i(maxi(64, int(win.x * sc)), maxi(64, int(win.y * sc)))
	cam.keep_aspect = Camera3D.KEEP_WIDTH if G.portrait else Camera3D.KEEP_HEIGHT
	_cam_update()
	if ui:
		ui.relayout()

func _cam_update() -> void:
	var back := Vector3(sin(YAW) * cos(PITCH), sin(PITCH), cos(YAW) * cos(PITCH))
	cam.size = zoom * (1.0 if G.portrait else 0.78)
	cam.transform = Transform3D(Basis.looking_at(-back, Vector3.UP), tgt + back * 300.0)

func apply_settings() -> void:
	res_scale = clampf(G.cfg.res_scale, 0.4, 1.0)
	var q: int = G.cfg.quality
	sv.msaa_3d = Viewport.MSAA_2X if q >= 2 else Viewport.MSAA_DISABLED
	grid_on = G.cfg.grid
	var mobile := OS.has_feature("android") or OS.has_feature("ios")
	Engine.max_fps = 30 if G.cfg.fps30 else (60 if mobile else 0)
	if OS.has_feature("pc"):
		var win := get_window()
		var fs := Window.MODE_FULLSCREEN if G.cfg.fullscreen else Window.MODE_WINDOWED
		if win.mode != fs:
			win.mode = fs
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if G.cfg.vsync else DisplayServer.VSYNC_DISABLED)
	if ui:
		ui.fps_label.visible = G.cfg.fps
	_on_resize()

func set_res_scale(s: float) -> void:
	res_scale = clampf(s, 0.4, 1.0)
	_on_resize()

# ------------------------------------------------------------------ helpers
func mat(hex: String, alpha: float = 1.0) -> StandardMaterial3D:
	var k := hex + str(alpha)
	if mat_cache.has(k):
		return mat_cache[k]
	var m := StandardMaterial3D.new()
	m.albedo_color = Color.html(hex)
	m.metallic_specular = 0.2
	m.roughness = 0.8
	if alpha < 1.0:
		m.albedo_color.a = alpha
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat_cache[k] = m
	return m

func I(name: String, w: float) -> Node3D:
	return A.inst(name, w, ghost_mode)

func IH(name: String, h: float) -> Node3D:
	return A.inst_h(name, h)

func place(n: Node3D, d: Vector3, hint: Vector3, lift: float = 0.0, yaw: float = 0.0) -> void:
	n.transform = Transform3D(Flat.basis_from(d, hint, yaw), Flat.surf(d, lift))

func cull_add(n: Node3D, src: Dictionary) -> void:
	cull_items.append({"n": n, "src": src, "vis": true})
	cull_dirty = true

func cell_f(a: float) -> float:
	return a / R

# ------------------------------------------------------------------ planet
# Планета и сетка нарезаны на 96 кусков (6 граней x 4 x 4): куски на обратной стороне не рисуются.
var planet_patches: Array = []
var grid_patches: Array = []
var patch_key := Vector4(9, 9, 9, 9)
var no_patch_cull := false

func _rd(n: String) -> PackedByteArray:
	return FileAccess.get_file_as_bytes("res://data/" + n)

var ground_mat: ShaderMaterial

func _make_ground() -> void:
	ground_mat = ShaderMaterial.new()
	ground_mat.shader = load("res://scripts/ground.gdshader")
	for k in ["t1", "t2", "t3", "t4"]:
		ground_mat.set_shader_parameter(k, load("res://tex/%s.jpg" % k))
	ground_mat.set_shader_parameter("half_size", Flat.HALF)
	ground_mat.set_shader_parameter("cell", CELL)
	ground_mat.set_shader_parameter("seed_off", float(int(G.world.get("seed", 1)) % 997) + G.plot[0] * 13.0 + G.plot[1] * 5.0 + G.plot[2] * 3.0)
	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(Flat.HALF * 2.0 + 240.0, Flat.HALF * 2.0 + 240.0)
	mi.mesh = pm
	mi.material_override = ground_mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(mi)

func _make_decor() -> void:
	var names := ["rock_A", "rock_B", "rocks_A", "rocks_B"]
	for i in 260:
		var d := Vector3((rnd() * 2 - 1) * (Flat.HALF - 2.0), 0.0, (rnd() * 2 - 1) * (Flat.HALF - 2.0))
		var r3 := rnd()
		var r4 := rnd()
		var r5 := rnd()
		var r6 := rnd()
		var h := I(names[int(floor(r3 * 4))], .08 + r4 * .17)
		root.add_child(h)
		place(h, d, Vector3(r5 - .5, 0, r6 - .5), -.02)
		cull_add(h, {"dir": d})

# ------------------------------------------------------------------ storage / resources
func storages() -> Array:
	var out := []
	for b in buildings:
		if b.has("cap"):
			out.append(b)
	return out

func total(r: String) -> float:
	var t := 0.0
	for b in storages():
		t += b.res[r]
	return t

func room(b: Dictionary, r: String) -> float:
	return b.cap - b.res[r]

func add_to(b: Dictionary, r: String, a: float) -> float:
	var x := maxf(0.0, minf(a, room(b, r)))
	b.res[r] += x
	return x

func add_any(r: String, a: float) -> float:
	var left := a
	var list := storages()
	list.sort_custom(func(p, q): return (p.kind == "station" and q.kind != "station"))
	for b in list:
		if left > 0:
			left -= add_to(b, r, left)
	return a - left

func spend(r: String, a: float) -> void:
	var left := a
	for b in storages():
		var x := minf(left, b.res[r])
		b.res[r] -= x
		left -= x

func process_rock(st: Dictionary) -> void:
	var can: float = st.res.rock
	if can <= 0:
		return
	var made := add_any("ore", can)
	st.res.rock -= made
	badge_update(st)

func colony() -> Dictionary:
	var pop := 0
	var q := 0.0
	for b in buildings:
		if b.has("people"):
			pop += b.people
			q += b.people * b.life
	return {"pop": pop, "life": (q / pop) if pop > 0 else 0.0}

func produce(dt: float) -> void:
	var c := colony()
	for b in buildings:
		if not b.has("rate"):
			continue
		for r in b.rate.keys():
			b.acc[r] = b.acc.get(r, 0.0) + b.rate[r] * c.life * dt
			var x := floorf(b.acc[r])
			if x >= 1.0:
				b.acc[r] -= x
				if r == "oxygen":
					oxygen += x
				else:
					add_any(r, x)

# ------------------------------------------------------------------ station + badges
func footprint(k: int, w: int, h: int, sw: bool) -> Dictionary:
	var p := Flat.fij(k)
	var ww := h if sw else w
	var hh := w if sw else h
	var a0 := -int(floor(ww / 2.0))
	var b0 := -int(floor(hh / 2.0))
	var set := {}
	for a in range(a0, a0 + ww):
		for b in range(b0, b0 + hh):
			set[Flat.cell_of(Flat.cdir(p.x, p.y + .5 + a, p.z + .5 + b))] = true
	var center := Flat.cdir(p.x, p.y + .5 + a0 + (ww - 1) / 2.0, p.z + .5 + b0 + (hh - 1) / 2.0)
	var fwd := Flat.cell_fwd(k)
	if sw:
		fwd = Vector3.UP.cross(fwd)
	return {"cells": set.keys(), "center": center, "fwd": fwd, "ww": ww, "hh": hh}

func _make_station() -> void:
	var fp := footprint((N / 2) * N + (N / 2), 2, 2, false)
	S = fp.center
	var n := I("drill_structure", CELL * 2 * .92)
	root.add_child(n)
	place(n, S, fp.fwd, -.01)
	var dr := A.find_nodes(n, "drill_module")
	drill = dr[0] if dr.size() > 0 else null
	station = {"dir": S, "node": n, "kind": "station", "cells": fp.cells, "cap": 10000,
		"res": {"rock": 0.0, "ore": 0.0, "water": 0.0, "food": 0.0}, "lift": .9}
	buildings.append(station)
	for c in fp.cells:
		occ[c] = "b"
	cull_add(n, station)
	badge_make(station)
	HOME = Flat.offset(S, cell_f(5), PI * 1.2)

func badge_make(b: Dictionary) -> void:
	var v := SubViewport.new()
	v.size = Vector2i(256, 96)
	v.transparent_bg = true
	v.render_target_update_mode = SubViewport.UPDATE_ONCE
	add_child(v)
	var p := PanelContainer.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(20 / 255.0, 12 / 255.0, 8 / 255.0, .9)
	sb.border_color = Color("f0b845")
	sb.set_border_width_all(4)
	sb.set_corner_radius_all(16)
	p.add_theme_stylebox_override("panel", sb)
	p.size = Vector2(256, 96)
	p.custom_minimum_size = Vector2(256, 96)
	var vb := VBoxContainer.new()
	vb.alignment = BoxContainer.ALIGNMENT_CENTER
	vb.add_theme_constant_override("separation", -2)
	p.add_child(vb)
	var l1 := Label.new()
	l1.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l1.add_theme_font_size_override("font_size", 22)
	l1.add_theme_color_override("font_color", Color("d8c6b8"))
	vb.add_child(l1)
	var l2 := Label.new()
	l2.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l2.add_theme_font_size_override("font_size", 38)
	l2.add_theme_color_override("font_color", Color("f0b845"))
	vb.add_child(l2)
	v.add_child(p)
	var sp := Sprite3D.new()
	sp.texture = v.get_texture()
	sp.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	sp.pixel_size = .9 / 256.0
	sp.shaded = false
	sp.double_sided = true
	sp.transparent = true
	sp.alpha_cut = SpriteBase3D.ALPHA_CUT_DISABLED
	sp.no_depth_test = true
	sp.render_priority = 5
	root.add_child(sp)
	sp.position = Flat.surf(b.dir, b.get("lift", .9))
	b["badge"] = {"v": v, "sp": sp, "l1": l1, "l2": l2}
	badge_update(b)

func badge_update(b: Dictionary) -> void:
	if not b.has("badge"):
		return
	var st: bool = b.kind == "station"
	b.badge.l1.text = "Руда" if st else "Порода на складе"
	b.badge.l2.text = G.fmt_full(b.res.ore if st else b.res.rock)
	b.badge.v.render_target_update_mode = SubViewport.UPDATE_ONCE

# ------------------------------------------------------------------ navigation (AStar3D over the cube-sphere cells)
var ap: AStar3D

func passable(k: int) -> bool:
	var o = occ.get(k, "")
	return o != "b" and o != "k"

func tight(k: int) -> bool:
	for q in 4:
		if not passable(Flat.nb(k, q)):
			return true
	return false

var ag: AStarGrid2D

func _setup_astar() -> void:
	ag = AStarGrid2D.new()
	ag.region = Rect2i(0, 0, N, N)
	ag.cell_size = Vector2(1, 1)
	ag.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
	ag.default_compute_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	ag.default_estimate_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	ag.update()

func astar_update(cells: Array) -> void:
	var todo := {}
	for c in cells:
		todo[c] = true
		for q in 4:
			todo[Flat.nb(c, q)] = true
	for k in todo.keys():
		var id := Vector2i(k % N, k / N)
		ag.set_point_solid(id, not passable(k))
		var w := 1.0
		if occ.get(k, "") == "r":
			w = 0.7
		elif tight(k):
			w = 1.8
		ag.set_point_weight_scale(id, w)

var path_frame := -1
# не больше одного поиска пути за кадр: иначе несколько машин сразу дают подвисание
func path_slot() -> bool:
	var f := frame_no
	if path_frame == f:
		return false
	path_frame = f
	return true

var path_max_ms := 0.0
var path_n := 0

func find_path(k0: int, goals: Dictionary, _center: Vector3) -> Variant:
	if goals.has(k0):
		return [k0]
	if goals.is_empty():
		return null
	var a := Vector2i(k0 % N, k0 / N)
	var p0 := Flat.cpos(k0)
	var gl: Array = goals.keys()
	gl.sort_custom(func(x, y): return Flat.cpos(x).distance_squared_to(p0) < Flat.cpos(y).distance_squared_to(p0))
	var was := ag.is_point_solid(a)
	if was:
		ag.set_point_solid(a, false)
	var tp := Time.get_ticks_usec()
	var res: Array = []
	for t in mini(4, gl.size()):
		var g: int = gl[t]
		var path := ag.get_id_path(a, Vector2i(g % N, g / N))
		if path.size() >= 2:
			res = path
			break
	path_max_ms = maxf(path_max_ms, (Time.get_ticks_usec() - tp) / 1000.0)
	path_n += 1
	if was:
		ag.set_point_solid(a, true)
	if res.size() < 2:
		return null
	var out := []
	for v in res:
		out.append(v.y * N + v.x)
	return out

func goals_around(cells: Array) -> Dictionary:
	var goals := {}
	for c in cells:
		for q in 8:
			var n := Flat.nb(c, q)
			if passable(n):
				goals[n] = true
	return goals

func move_near(u: Dictionary, cells: Array, dt: float) -> bool:
	var sig := str(cells.size()) + ":" + str(cells[0]) + ":" + str(cells[cells.size() - 1])
	if not u.has("wps") or u.wps == null or u.sig != sig or u.ver != occ_ver:
		if not path_slot():
			return false
		var goals := goals_around(cells)
		var center := Flat.cpos(cells[0])
		var p = find_path(Flat.cell_of(u.dir), goals, center)
		u.sig = sig
		u.ver = occ_ver
		u.wi = 0
		var w := []
		if p != null:
			for i in range(1, p.size()):
				w.append(Flat.cpos(p[i]))
		else:
			w.append(center)
		u.wps = w
	if u.wi >= u.wps.size():
		u.wps = null
		return true
	if step_toward(u, u.wps[u.wi], dt):
		u.wi += 1
	if u.wi >= u.wps.size():
		u.wps = null
		return true
	return false

# ------------------------------------------------------------------ units
func make_unit(kind: String, dir: Vector3, speed: float) -> Dictionary:
	var node: Node3D
	if kind == "dozer":
		node = I("rover", CELL * 2.6)
	else:
		node = I("spacetruck", CELL * 2.1)
	root.add_child(node)
	var wheels := []
	if kind == "truck":
		wheels = A.find_nodes(node, "wheel")
	var hgt: float = A.T["rover" if kind == "dozer" else "spacetruck"].hgt * node.get_meta("k")
	var u := {"kind": kind, "node": node, "dir": dir, "speed": speed, "state": "idle", "t": 0.0,
		"wheels": wheels, "fwd": station_fwd(), "deckY": hgt * (.45 if kind == "dozer" else .7),
		"wps": null, "sig": "", "ver": -1, "wi": 0, "cool": 0.0}
	place_unit(u)
	units.append(u)
	cull_add(node, u)
	return u

func station_fwd() -> Vector3:
	return Flat.cell_fwd(Flat.cell_of(S))

func place_unit(u: Dictionary) -> void:
	place(u.node, u.dir, u.fwd, .05)

func on_road(u: Dictionary) -> bool:
	return occ.get(Flat.cell_of(u.dir), "") == "r"

func step_toward(u: Dictionary, target: Vector3, dt: float) -> bool:
	var to: Vector3 = target - u.dir
	to.y = 0.0
	var dd := to.length()
	if dd < .1:
		return true
	var sp: float = u.speed * (1.25 if (road_count > 0 and on_road(u)) else 1.0)
	var step := minf(dd, sp * dt)
	var f: Vector3 = to / dd
	u.fwd = f
	u.dir = u.dir + f * step
	place_unit(u)
	for w in u.wheels:
		w.rotate_object_local(Vector3.RIGHT, dt * sp * 4.0)
	return false

func _make_units() -> void:
	d1 = make_unit("dozer", Flat.offset(HOME, cell_f(1.5), .6), .9)
	d2 = make_unit("dozer", Flat.offset(HOME, cell_f(2), 2.4), .8)
	truck = make_unit("truck", Flat.offset(S, cell_f(3), PI * .6), 1.1)

func face_to(u: Dictionary, dir: Vector3) -> void:
	var f: Vector3 = dir - u.dir
	f.y = 0.0
	if f.length_squared() > 1e-10:
		u.fwd = f.normalized()
		place_unit(u)

# ------------------------------------------------------------------ rocks
var RT := {
	"s": {"model": "boulders_01", "amount": 1000.0, "w": .5, "fp": 1},
	"b": {"model": "boulder_03", "amount": 5000.0, "w": 1.1, "fp": 2},
	"c": {"model": "boulder_03", "amount": 25000.0, "w": 2.2, "fp": 4, "cluster": [
		[0.0, 0.0, 0.0, 1.5, 0.5, 1.5],
		[0.75, 0.0, 0.35, 1.0, 2.2, 1.1],
		[-0.7, 0.0, -0.45, 1.1, 4.1, 1.2],
		[0.1, 0.65, 0.05, 0.85, 1.0, 1.15],
		[-0.35, 0.0, 0.85, 0.8, 5.0, 1.0]]},
	"m": {"model": "boulder_03", "amount": 100000.0, "w": 4.6, "fp": 8, "cluster": [
		[0.0, 0.0, 0.0, 3.1, 0.3, 1.7],
		[0.15, 1.75, 0.1, 1.9, 2.0, 1.4],
		[1.45, 0.0, 0.3, 2.2, 1.1, 1.2],
		[-1.4, 0.0, 0.55, 2.3, 4.0, 1.25],
		[0.4, 0.0, -1.55, 2.1, 2.5, 1.15],
		[-0.6, 0.0, 1.6, 1.9, 5.2, 1.05],
		[1.25, 0.0, -1.25, 1.7, 0.7, 1.0],
		[-1.6, 0.0, -0.95, 1.7, 3.3, 1.05],
		[1.6, 0.0, 1.35, 1.5, 5.9, 0.95],
		[-0.9, 1.1, -0.2, 1.5, 3.7, 1.1]]},
}
var rnd_state := 7

func rnd() -> float:
	rnd_state = (rnd_state * 16807) % 2147483647
	return rnd_state / 2147483647.0

func add_rock(d: Vector3, t: String, r: float) -> Variant:
	var spec: Dictionary = RT[t]
	var k := Flat.cell_of(d)
	var fp := footprint(k, spec.fp, spec.fp, false)
	for c in fp.cells:
		if occ.has(c) or (c % N) < 3 or (c % N) > N - 4 or (c / N) < 3 or (c / N) > N - 4:
			return null
	var rk := {"node": null, "cells": fp.cells, "dir": fp.center, "fwd": fp.fwd, "k": .92 + r * .16, "yaw": rnd() * 6.28,
		"amount": spec.amount, "amount0": spec.amount, "type": t, "dead": false, "bad": -1}
	for c in fp.cells:
		occ[c] = "k"
	rocks.append(rk)
	cull_items.append({"n": null, "src": rk, "vis": false})
	return rk

# Модель скалы создаётся только когда она попала в поле зрения (их на участке больше тысячи)
func ensure_rock(r: Dictionary) -> Node3D:
	if r.node == null:
		var spec: Dictionary = RT[r.type]
		var h: Node3D
		if spec.has("cluster"):
			h = _rock_cluster(spec, r.k)
		else:
			h = I(spec.model, spec.w * r.k)
		root.add_child(h)
		place(h, r.dir, r.fwd, -.03, r.yaw)
		h.scale = Vector3.ONE * (.3 + .7 * maxf(0.0, r.amount) / r.amount0)
		r.node = h
	return r.node

func _rock_cluster(spec: Dictionary, k: float) -> Node3D:
	return A.cluster(spec.model, spec.cluster, k)

func _make_rocks() -> void:
	var near := [[5, 1.25, "s"], [6.5, 1.0, "s"], [6, 1.45, "s"], [8, 1.2, "b"], [9, 1.5, "b"], [11, 1.35, "c"], [15, 1.1, "m"]]
	for e in near:
		add_rock(Flat.offset(S, cell_f(e[0]), PI * e[1]), e[2], rnd())
	var names := ["s", "s", "s", "s", "b", "b", "b", "c", "c", "m"]
	for i in 1100:
		var d := Vector3((rnd() * 2 - 1) * (Flat.HALF - 5.0), 0.0, (rnd() * 2 - 1) * (Flat.HALF - 5.0))
		var nm: String = names[int(floor(rnd() * names.size()))]
		var rr := rnd()
		if d.distance_to(S) < 8.0:
			continue
		add_rock(d, nm, rr)
	var cells: Array = []
	for r in rocks:
		cells.append_array(r.cells)
	astar_update(cells)

func spawn_chunk(u: Dictionary, rock: Dictionary) -> Dictionary:
	var d: Vector3 = (u.dir * .5 + rock.dir * .5)
	var c := I("boulders_01", .32)
	root.add_child(c)
	place(c, d, u.fwd, 0.0, randf() * 6.0)
	var f := {"node": c, "d": d, "t": 0.0}
	fx.append(f)
	return f

func break_rock(r: Dictionary) -> void:
	r.amount -= CH
	ensure_rock(r).scale = Vector3.ONE * (.3 + .7 * maxf(0.0, r.amount) / r.amount0)
	if r.amount <= 0:
		_rock_dead(r)

func _rock_dead(r: Dictionary) -> void:
	r.dead = true
	for i in cull_items.size():
		if cull_items[i].src == r:
			cull_items.remove_at(i)
			break
	if r.node != null:
		r.node.queue_free()
	for c in r.cells:
		occ.erase(c)
	occ_ver += 1
	astar_update(r.cells)

func reachable(u: Dictionary, r: Dictionary) -> bool:
	var goals := goals_around(r.cells)
	return goals.size() > 0 and find_path(Flat.cell_of(u.dir), goals, r.dir) != null

func pick_rock(u: Dictionary) -> Variant:
	var c := []
	for r in rocks:
		if not r.dead and r.bad != occ_ver:
			c.append(r)
	c.sort_custom(func(a, b): return a.dir.distance_squared_to(u.dir) < b.dir.distance_squared_to(u.dir))
	for i in mini(5, c.size()):
		if not path_slot():
			return false
		if reachable(u, c[i]):
			return c[i]
		c[i].bad = occ_ver
	return null

func drop_b(u: Dictionary) -> Variant:
	var best = null
	var bd := 1e12
	for b in storages():
		if room(b, "rock") < CH:
			continue
		var d: float = b.dir.distance_squared_to(u.dir)
		if d < bd:
			bd = d
			best = b
	return best

func attach(c: Node3D, parent: Node3D, y: float) -> void:
	if c.get_parent():
		c.get_parent().remove_child(c)
	parent.add_child(c)
	c.transform = Transform3D(Basis(), Vector3(0, y, .01))

func dozer_tick(u: Dictionary, dt: float) -> void:
	var m: Node3D = u.node.get_meta("model")
	match u.state:
		"idle":
			if u.cool > 0:
				u.cool -= dt
				return
			var pr = pick_rock(u)
			if pr is bool:
				return
			u.rock = pr
			if u.rock != null:
				u.state = "toRock"
			else:
				u.cool = 1.0
		"toRock":
			if u.rock.dead:
				u.state = "idle"
				return
			if move_near(u, u.rock.cells, dt):
				u.state = "hit"
				u.t = 0.0
				face_to(u, u.rock.dir)
		"hit":
			u.t += dt
			m.rotation.x = absf(sin(u.t * 5.5)) * .14
			if u.t > 1.7:
				m.rotation.x = 0.0
				if u.rock.dead:
					u.state = "idle"
					return
				u.chunk = spawn_chunk(u, u.rock)
				break_rock(u.rock)
				u.state = "pick"
				u.t = 0.0
		"pick":
			u.t += dt
			if u.t > .75:
				attach(u.chunk.node, u.node, u.deckY)
				fx.erase(u.chunk)
				u.state = "haul"
		"haul":
			var b = drop_b(u)
			if b == null:
				return
			if move_near(u, b.cells, dt):
				u.state = "drop"
				u.t = 0.0
				u.dest = b
		"drop":
			u.t += dt
			if u.t > .8:
				u.chunk.node.queue_free()
				u.chunk = null
				var b: Dictionary = u.dest
				add_to(b, "rock", CH)
				if b.kind == "station":
					process_rock(b)
				else:
					badge_update(b)
				u.state = "idle"

func truck_tick(u: Dictionary, dt: float) -> void:
	var st := station
	match u.state:
		"idle":
			if u.cool > 0:
				u.cool -= dt
				move_near(u, st.cells, dt)
				return
			var w = null
			for b in storages():
				if b != st and b.res.rock > 0 and (w == null or b.res.rock > w.res.rock):
					w = b
			if w != null and room(st, "rock") > 0:
				u.sk = w
				u.state = "toW"
			else:
				u.cool = 1.0
		"toW":
			if move_near(u, u.sk.cells, dt):
				u.state = "load"
				u.t = 0.0
		"load":
			u.t += dt
			if u.t > .8:
				var x := minf(TRUCK_CAP, minf(u.sk.res.rock, room(st, "rock")))
				if x > 0:
					u.sk.res.rock -= x
					u.load = x
					badge_update(u.sk)
					u.chunk = I("boulders_01", .28)
					attach(u.chunk, u.node, u.deckY)
					u.state = "toS"
				else:
					u.state = "idle"
		"toS":
			if move_near(u, st.cells, dt):
				u.state = "unload"
				u.t = 0.0
		"unload":
			u.t += dt
			if u.t > .8:
				if u.chunk:
					u.chunk.queue_free()
					u.chunk = null
				add_to(st, "rock", u.load)
				u.load = 0.0
				process_rock(st)
				u.state = "idle"

# ------------------------------------------------------------------ building types
var TYPES := {}
const ORDER := ["sklad", "sklad2", "sklad3", "och", "per", "cond", "cond2", "water", "water2", "shelter", "shelter2", "farm", "road"]

func pbox(parent: Node3D, w: float, h: float, d: float, x: float, y: float, z: float, hex: String, alpha: float = 1.0) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(w, h, d)
	m.mesh = bm
	m.position = Vector3(x, y, z)
	m.material_override = mat(hex, alpha)
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if ghost_mode:
		m.transparency = .3
	parent.add_child(m)
	return m

func half_pipe(r: float, L: float, seg: int, hex: String, alpha: float) -> MeshInstance3D:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in seg:
		var a0 := PI * i / seg
		var a1 := PI * (i + 1) / seg
		var p0 := Vector3(cos(a0) * r, sin(a0) * r, -L / 2)
		var p1 := Vector3(cos(a1) * r, sin(a1) * r, -L / 2)
		var p2 := Vector3(cos(a1) * r, sin(a1) * r, L / 2)
		var p3 := Vector3(cos(a0) * r, sin(a0) * r, L / 2)
		st.add_vertex(p0); st.add_vertex(p1); st.add_vertex(p2)
		st.add_vertex(p0); st.add_vertex(p2); st.add_vertex(p3)
	var m := MeshInstance3D.new()
	m.mesh = st.commit()
	m.material_override = mat(hex, alpha)
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return m

func make_greenhouse() -> Node3D:
	var root_n := Node3D.new()
	var h := Node3D.new()
	root_n.add_child(h)
	var L := 2.0
	var W := .8
	pbox(h, W + .06, .04, L + .06, 0, .02, 0, "#e9eef2")
	var names := ["crate_tomatoes", "crate_carrots", "crate_potatoes", "crate_onions"]
	for side in [-1, 1]:
		for i in 4:
			var c := I(names[(i + (2 if side > 0 else 0)) % 4], .34)
			h.add_child(c)
			c.position = Vector3(side * .22, .03, -.75 + i * .5)
	for i in 5:
		var z := -.8 + i * .4
		var t := IH("tree_single_A" if i % 2 == 1 else "tree_single_B", .25)
		h.add_child(t)
		t.position = Vector3(0, .03, z)
		if i % 2 == 0:
			for k in 4:
				var a := k * 1.57 + i
				var f := I("food_ingredient_tomato", .05)
				h.add_child(f)
				f.position = Vector3(cos(a) * .06, .12 + (k % 2) * .05, z + sin(a) * .06)
	var g := Node3D.new()
	g.scale = Vector3(1, 1.1, 1)
	h.add_child(g)
	g.add_child(half_pipe(W / 2, L, 28, "#bfe8ff", .28))
	for i in 6:
		var a := MeshInstance3D.new()
		var tm := TorusMesh.new()
		tm.inner_radius = W / 2 - .0125
		tm.outer_radius = W / 2 + .0125
		tm.rings = 28
		tm.ring_segments = 8
		a.mesh = tm
		a.rotation.x = PI / 2
		a.position.z = -L / 2 + i * (L / 5)
		a.material_override = mat("#f4f6f8")
		g.add_child(a)
	pbox(g, .03, .03, L, 0, W / 2, 0, "#f4f6f8")
	h.scale = Vector3.ONE * 1.15
	return root_n

func make_warehouse(w: int, h: int, H: float) -> Node3D:
	var W := w * CELL * .97
	var L := h * CELL * .97
	var g := Node3D.new()
	pbox(g, W, .06, L, 0, .03, 0, "#cfd3d6")
	pbox(g, W, H, .06, 0, H / 2, -L / 2 + .03, "#7b838c")
	pbox(g, W, H, .06, 0, H / 2, L / 2 - .03, "#7b838c")
	for sx in [-1, 1]:
		pbox(g, .06, .3, L, sx * (W / 2 - .03), .21, 0, "#5d636b")
		pbox(g, .04, H - .35, L, sx * (W / 2 - .02), .3 + (H - .35) / 2, 0, "#bfe8ff", .3)
	var np := maxi(2, int(round(L / 1.0)))
	for i in np + 1:
		var z := -L / 2 + i * L / np
		for sx in [-1, 1]:
			pbox(g, .08, H, .08, sx * (W / 2 - .04), H / 2, z, "#e9eef2")
	pbox(g, W + .25, .1, L + .25, 0, H + .05, 0, "#aab2b9")
	pbox(g, W * .5, .06, L * .9, 0, H + .13, 0, "#d9dee2")
	pbox(g, W + .27, .04, .12, 0, H + .1, L / 2 + .1, "#8a2f22")
	pbox(g, W + .27, .04, .12, 0, H + .1, -L / 2 - .1, "#8a2f22")
	var names := ["crate_tomatoes", "crate_carrots", "crate_potatoes", "crate_onions"]
	var n := 0
	var x := -W / 2 + .55
	while x < W / 2 - .4:
		var z := -L / 2 + .55
		while z < L / 2 - .4:
			if int(round((x + W / 2) / .62)) % 3 != 2:
				var c := I(names[n % 4], .34)
				n += 1
				g.add_child(c)
				c.position = Vector3(x, .06, z)
			z += .62
		x += .62
	return g

func stack(names: Array, W: float, gap: float) -> Node3D:
	var g := Node3D.new()
	var y := 0.0
	for i in names.size():
		var m := I(names[i], W * (1 - i * .08))
		g.add_child(m)
		m.position.y = y
		y += A.T[names[i]].hgt * m.get_meta("k") + gap
	return g

func with_slab(w: int, h: int, build: Callable) -> Node3D:
	var g := Node3D.new()
	pbox(g, w * CELL * .97, .05, h * CELL * .97, 0, .025, 0, "#c8ccd0")
	var m: Node3D = build.call()
	g.add_child(m)
	m.position.y = .05
	return g

func _make_types() -> void:
	TYPES = {
	"sklad": {"name": "Малый склад", "cat": "store", "w": 2, "h": 2, "cost": 100, "cap": 10000, "desc": "До 10 000 каждого ресурса", "icon": "sklad", "make": func(): return I("cargodepot_A", CELL * 2 * .92)},
	"sklad2": {"name": "Средний склад", "cat": "store", "w": 8, "h": 12, "cost": 5000, "cap": 250000, "desc": "До 250 000, крыша и стёкла", "icon": "sklad2", "lift": 1.5, "make": func(): return make_warehouse(8, 12, 1.1)},
	"sklad3": {"name": "Большой склад", "cat": "store", "w": 10, "h": 16, "cost": 100000, "cap": 2500000, "desc": "До 2 500 000, крыша и стёкла", "icon": "sklad3", "lift": 1.9, "make": func(): return make_warehouse(10, 16, 1.5)},
	"och": {"name": "Станция очистки", "cat": "prod", "w": 3, "h": 3, "cost": 10000, "desc": "Очистка", "icon": "och", "lift": 1.2, "make": func(): return I("basemodule_B", CELL * 3 * .9)},
	"per": {"name": "Переработка", "cat": "prod", "w": 3, "h": 3, "cost": 0, "desc": "Переработка", "icon": "per", "lift": 1.2, "make": func(): return I("basemodule_D", CELL * 3 * .9)},
	"cond": {"name": "Станция конденсата", "cat": "prod", "w": 2, "h": 2, "cost": 25000, "rate": {"oxygen": 2}, "desc": "Даёт кислород", "icon": "cond", "make": func(): return I("basemodule_D", CELL * 2 * .9)},
	"cond2": {"name": "Большая станция конденсата", "cat": "prod", "w": 4, "h": 4, "cost": 2500000, "rate": {"oxygen": 100}, "desc": "Даёт много кислорода", "icon": "cond2", "lift": 1.8, "make": func(): return with_slab(4, 4, func(): return stack(["basemodule_D", "basemodule_B"], CELL * 4 * .8, 0.0))},
	"shelter": {"name": "Шелтер", "cat": "home", "w": 4, "h": 4, "cost": 0, "people": 10, "life": .25, "desc": "10 колонистов · уровень жизни 25%", "icon": "shelter", "lift": 1.5, "make": func(): return with_slab(4, 4, func(): return I("basemodule_A", CELL * 4 * .8))},
	"shelter2": {"name": "Многоэтажный шелтер", "cat": "home", "w": 6, "h": 6, "cost": 0, "people": 50, "life": .25, "desc": "3 этажа · 50 колонистов · жизнь 25%", "icon": "shelter2", "lift": 3.2, "make": func(): return with_slab(6, 6, func(): return stack(["basemodule_A", "basemodule_A", "basemodule_A"], CELL * 6 * .72, .02))},
	"water": {"name": "Очистка воды", "cat": "prod", "w": 4, "h": 4, "cost": 5000, "rate": {"water": 5}, "desc": "Даёт воду", "icon": "water", "lift": 2.0, "make": func(): return with_slab(4, 4, func():
		var g := Node3D.new()
		var t := IH("watertower", 1.6)
		g.add_child(t)
		var b := I("basemodule_B", CELL * 1.6)
		g.add_child(b)
		b.position = Vector3(.7, 0, .7)
		return g)},
	"water2": {"name": "Большая станция очистки", "cat": "prod", "w": 10, "h": 10, "cost": 500000, "rate": {"water": 100}, "desc": "Даёт много воды", "icon": "water2", "lift": 3.0, "make": func(): return with_slab(10, 10, func():
		var g := Node3D.new()
		for p in [[-1.8, -1.8], [1.8, -1.8], [-1.8, 1.8], [1.8, 1.8]]:
			var t := IH("watertower", 2.6)
			g.add_child(t)
			t.position = Vector3(p[0], 0, p[1])
		var b := I("basemodule_B", CELL * 3)
		g.add_child(b)
		return g)},
	"farm": {"name": "Оранжерея", "cat": "food", "w": 2, "h": 4, "cost": 0, "rate": {"food": 4}, "desc": "Даёт еду", "icon": "farm", "lift": 1.0, "make": make_greenhouse},
	"road": {"name": "Дорога", "cat": "road", "road": true, "w": 2, "h": 2, "cost": 0, "desc": "Белый металл, +25% скорость", "icon": "road"},
	}

# ------------------------------------------------------------------ build mode
var ghost: Node3D = null
var ghost_kind := ""
var ghost_ok := true
var ghost_sw := false
var ghost_fp: Dictionary = {}
var road_start := -1
var road_path: Array = []
var ghost_dir := Vector3(0, 0, -1)
var hl_pool: Array = []
var tile_pool: Array = []
var hl_mats: Array = []

func enter_build(k: String) -> void:
	exit_build()
	ghost_kind = k
	ghost_sw = false
	road_start = -1
	road_path = []
	var t: Dictionary = TYPES[k]
	if not t.has("road"):
		ghost_mode = true
		ghost = t.make.call()
		ghost_mode = false
		root.add_child(ghost)
	ui.enter_build_ui(t.name, (not t.has("road")) and t.w != t.h, "Готово" if t.has("road") else "Отмена")
	zoom_target = minf(zoom_target, maxf(14.0, 8.0 + maxf(t.w, t.h) * 1.2))

func exit_build() -> void:
	if ghost:
		ghost.queue_free()
		ghost = null
	ghost_kind = ""
	road_start = -1
	_hide_hl(0)
	_hide_tiles(0)
	if ui:
		ui.exit_build_ui()

func _hl(i: int, center: Vector3, fwd: Vector3, sx: float, sz: float, ok: bool) -> void:
	if hl_mats.is_empty():
		for okk in [false, true]:
			var m := StandardMaterial3D.new()
			m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			m.cull_mode = BaseMaterial3D.CULL_DISABLED
			m.albedo_color = Color(.3, .85, .35, .42) if okk else Color(.9, .3, .2, .42)
			hl_mats.append(m)
	while hl_pool.size() <= i:
		var mi := MeshInstance3D.new()
		var pm := PlaneMesh.new()
		pm.size = Vector2(1, 1)
		mi.mesh = pm
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		root.add_child(mi)
		hl_pool.append(mi)
	var m: MeshInstance3D = hl_pool[i]
	m.transform = Transform3D(Flat.basis_from(center, fwd).scaled_local(Vector3(sx * .96, 1, sz * .96)), Flat.surf(center, .14))
	m.material_override = hl_mats[1 if ok else 0]
	m.visible = true

func _hide_hl(from: int) -> void:
	for i in range(from, hl_pool.size()):
		hl_pool[i].visible = false

func _tile(i: int) -> Node3D:
	while tile_pool.size() <= i:
		var t := A.inst("road_straight", CELL * 1.96)
		root.add_child(t)
		tile_pool.append(t)
	return tile_pool[i]

func _hide_tiles(from: int) -> void:
	for i in range(from, tile_pool.size()):
		tile_pool[i].visible = false

func _place_tile(t: Node3D, d: Vector3, hint: Vector3) -> void:
	place(t, d, hint, .03)
	t.visible = true

# roads are always 2 x 2 cells
func block_of(k: int) -> int:
	var p := Flat.fij(k)
	return (p.z & ~1) * N + (p.y & ~1)

func block_center(b: int) -> Vector3:
	var p := Flat.fij(b)
	return Flat.cdir(0, p.y + 1, p.z + 1)

func block_cells(b: int) -> Array:
	return [b, b + 1, b + N, b + N + 1]

func block_ok(b: int) -> bool:
	for c in block_cells(b):
		var o = occ.get(c, "")
		if not (o == "r" or (o == "" and Flat.cell_flat(c))):
			return false
	return true

func block_dist(a: int, b: int) -> float:
	return block_center(a).distance_to(block_center(b)) / CELL

func line_path(b0: int, b1: int) -> Array:
	var d0 := block_center(b0)
	var d1 := block_center(b1)
	var th := d0.distance_to(d1)
	var raw := [b0]
	if th < 1e-4:
		return raw
	var n := int(ceil(th / (CELL * .8)))
	for s in range(1, n + 1):
		var t := float(s) / n
		var p := d0.lerp(d1, t)
		var b := block_of(Flat.cell_of(p))
		if b != raw[raw.size() - 1]:
			raw.append(b)
		if raw.size() >= 60:
			break
	var out := [raw[0]]
	for q in range(1, raw.size()):
		var a: int = out[out.size() - 1]
		var c: int = raw[q]
		if block_dist(a, c) > 2.5:
			var best := -1
			var bs := 1e9
			for off in [[1, 0], [-1, 0], [0, 1], [0, -1]]:
				var m := Flat.neighbor(Flat.neighbor(a, off[0], off[1]), off[0], off[1])
				m = block_of(m)
				var sc := block_dist(m, c) + block_dist(m, a)
				if block_dist(m, a) < 2.5 and block_dist(m, c) < 2.5 and sc < bs:
					bs = sc
					best = m
			if best >= 0 and best != a and best != c:
				out.append(best)
		out.append(c)
	return out

func _on_rot() -> void:
	if ghost_kind == "road":
		road_start = -1
	else:
		ghost_sw = not ghost_sw

func _on_ok() -> void:
	if ghost_kind == "" or not ghost_ok:
		return
	var k := ghost_kind
	var t: Dictionary = TYPES[k]
	if t.has("road"):
		if road_start < 0:
			road_start = block_of(Flat.cell_of(ghost_dir))
			return
		var changed: Array = []
		for i in road_path.size():
			add_road_block(road_path[i], changed)
		occ_ver += 1
		astar_update(changed)
		road_start = road_path[road_path.size() - 1]
		return
	spend("ore", t.cost)
	place_building(k, ghost_fp, ghost.transform)
	exit_build()

func add_road_block(b: int, changed: Array) -> void:
	var all_r := true
	for c in block_cells(b):
		if occ.get(c, "") != "r":
			all_r = false
	if all_r:
		return
	for c in block_cells(b):
		occ[c] = "r"
		changed.append(c)
	road_count += 1
	road_blocks.append(b)
	var n := A.inst("road_straight", CELL * 1.96)
	root.add_child(n)
	var d := block_center(b)
	place(n, d, Flat.cell_fwd(b), .03)
	cull_add(n, {"dir": d})

func place_building(k: String, fp: Dictionary, xf: Transform3D) -> Dictionary:
	var t: Dictionary = TYPES[k]
	var n: Node3D = t.make.call()
	root.add_child(n)
	n.transform = xf
	var b := {"dir": fp.center, "node": n, "kind": k, "cells": fp.cells, "lift": t.get("lift", .9)}
	if t.has("cap"):
		b["cap"] = t.cap
		b["res"] = {"rock": 0.0, "ore": 0.0, "water": 0.0, "food": 0.0}
		badge_make(b)
	if t.has("rate"):
		b["rate"] = t.rate
		b["acc"] = {}
	if t.has("people"):
		b["people"] = t.people
		b["life"] = t.life
	for c in fp.cells:
		occ[c] = "b"
	occ_ver += 1
	astar_update(fp.cells)
	buildings.append(b)
	cull_add(n, b)
	return b

func update_ghost() -> void:
	if ghost_kind == "":
		return
	ghost_dir = Vector3(tgt.x, 0.0, tgt.z)
	var k := Flat.cell_of(ghost_dir)
	var t: Dictionary = TYPES[ghost_kind]
	if t.has("road"):
		var kb := block_of(k)
		if road_start < 0:
			road_path = []
			var ok := block_ok(kb)
			_hl(0, block_center(kb), Flat.cell_fwd(kb), CELL * 2, CELL * 2, ok)
			_hide_hl(1)
			_hide_tiles(0)
			ghost_ok = ok
			ui.set_panel("Наведите прицел на первую клетку дороги (2×2) и нажмите «Начало здесь».", "Начало здесь", ok, false, "")
		else:
			road_path = line_path(road_start, kb)
			var ok := true
			for i in road_path.size():
				var b: int = road_path[i]
				var bo := block_ok(b)
				if not bo:
					ok = false
				_hl(i, block_center(b), Flat.cell_fwd(b), CELL * 2, CELL * 2, bo)
				if bo:
					_place_tile(_tile(i), block_center(b), Flat.cell_fwd(b))
				elif i < tile_pool.size():
					tile_pool[i].visible = false
			_hide_hl(road_path.size())
			_hide_tiles(road_path.size())
			var nn := 0
			for b in road_path:
				for c in block_cells(b):
					if occ.get(c, "") != "r":
						nn += 1
						break
			ghost_ok = ok and nn > 0
			ui.set_panel("Дорога 2×2, белый металл: роверы едут быстрее на 25%. Тяните планету, линия идёт за прицелом." if ok else "На линии есть занятая или неровная клетка.", "Построить (%d)" % nn, ghost_ok, true, "✕")
	else:
		var fp := footprint(k, t.w, t.h, ghost_sw)
		var mn := 1e9
		var mx := -1e9
		var ok := true
		for c in fp.cells:
			if occ.has(c) or not Flat.cell_flat(c):
				ok = false
				break
			var h := Flat.cell_h(c)
			mn = minf(mn, h)
			mx = maxf(mx, h)
		var fits := ok and (mx - mn) < .4
		var afford: bool = total("ore") >= t.cost
		ghost_ok = fits and afford
		ghost.transform = Transform3D(Flat.basis_from(fp.center, fp.fwd), Flat.surf(fp.center, -.01))
		ghost_fp = fp
		_hl(0, fp.center, fp.fwd, fp.ww * CELL, fp.hh * CELL, ghost_ok)
		_hide_hl(1)
		var ok_text := ("Построить · " + G.fmt(t.cost) + " руды") if t.cost > 0 else "Построить"
		var msg := ""
		if not fits:
			msg = "Место занято или неровное."
		elif not afford:
			msg = "Не хватает руды: нужно %s, есть %s." % [G.fmt_full(t.cost), G.fmt_full(total("ore"))]
		else:
			msg = "%d×%d клеток. %s" % [t.w, t.h, "↻ — повернуть." if t.w != t.h else ""]
		ui.set_panel(msg, ok_text, ghost_ok, t.w != t.h, "↻")

# ------------------------------------------------------------------ input
func _unhandled_input(e: InputEvent) -> void:
	if ui and ui.settings_visible():
		return
	if e is InputEventScreenTouch:
		if e.pressed:
			if ui.blocks(e.position):
				return
			touches[e.index] = e.position
			vx = 0.0; vy = 0.0
			ui.hide_hint()
			if touches.size() == 2:
				var v := touches.values()
				last_pinch = (v[0] - v[1]).length()
		else:
			touches.erase(e.index)
			last_pinch = 0.0
	elif e is InputEventScreenDrag:
		if not touches.has(e.index):
			return
		touches[e.index] = e.position
		if touches.size() == 1:
			pan(e.relative.x, e.relative.y)
			vx = e.relative.x
			vy = e.relative.y
		elif touches.size() == 2:
			var v := touches.values()
			var dd: float = (v[0] - v[1]).length()
			if last_pinch > 0 and dd > 1.0:
				zoom_target = clampf(zoom_target * (last_pinch / dd), ZMIN, ZMAX)
				zoom = zoom_target
			last_pinch = dd
	elif e is InputEventMouseButton and e.device != InputEvent.DEVICE_ID_EMULATION:
		if e.button_index == MOUSE_BUTTON_LEFT or e.button_index == MOUSE_BUTTON_RIGHT:
			if e.pressed:
				if ui.blocks(e.position):
					return
				mouse_drag = true
				vx = 0.0; vy = 0.0
				ui.hide_hint()
			else:
				mouse_drag = false
		elif e.pressed and e.button_index == MOUSE_BUTTON_WHEEL_UP:
			zoom_target = clampf(zoom_target * .9, ZMIN, ZMAX)
		elif e.pressed and e.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			zoom_target = clampf(zoom_target * 1.1, ZMIN, ZMAX)
	elif e is InputEventMouseMotion and e.device != InputEvent.DEVICE_ID_EMULATION:
		if mouse_drag:
			pan(e.relative.x, e.relative.y)
			vx = e.relative.x
			vy = e.relative.y

# Сдвиг карты пальцем: пиксели экрана -> метры на земле (картинка наклонена, поэтому по вертикали делим на sin)
func pan(dx: float, dy: float) -> void:
	var vp := get_viewport().get_visible_rect().size
	var ref_px := vp.x if cam.keep_aspect == Camera3D.KEEP_WIDTH else vp.y
	var per := cam.size / ref_px
	var inv := -1.0 if G.cfg.invert else 1.0
	var sens: float = G.cfg.sens
	var right := Vector3(cos(YAW), 0, -sin(YAW))
	var fwdg := Vector3(-sin(YAW), 0, -cos(YAW))
	tgt -= right * (dx * per * sens * inv)
	tgt += fwdg * (dy * per * sens * inv / sin(PITCH))
	tgt.x = clampf(tgt.x, -Flat.HALF, Flat.HALF)
	tgt.z = clampf(tgt.z, -Flat.HALF, Flat.HALF)
	tgt.y = 0.0

func _on_home() -> void:
	tgt = Vector3(S.x, 0.0, S.z)
	vx = 0.0; vy = 0.0

# ------------------------------------------------------------------ save / cloud
var save_path := ""
var played_acc := 0.0
var cloud: Cloud
var no_save := false
var save_time := 0
var save_hash := 0
var save_t := 0.0
var road_blocks: Array = []

func _v3(v: Vector3) -> Array:
	return [v.x, v.y, v.z]

func _to_v3(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])

func state_dict() -> Dictionary:
	var bl := []
	for b in buildings:
		if b.kind == "station":
			continue
		var xf: Transform3D = b.node.transform
		bl.append({"k": b.kind, "c": _v3(b.dir), "cells": b.cells, "o": _v3(xf.origin), "x": _v3(xf.basis.x), "y": _v3(xf.basis.y), "z": _v3(xf.basis.z), "res": b.get("res", {}), "acc": b.get("acc", {})})
	var rk := []
	for r in rocks:
		rk.append([int(r.amount), 1 if r.dead else 0])
	return {"v": 1, "buildings": bl, "station": station.res, "roads": road_blocks, "rocks": rk, "oxygen": oxygen}

func state_json() -> String:
	return JSON.stringify(state_dict())

func is_pristine() -> bool:
	return buildings.size() <= 1 and road_blocks.is_empty()

func apply_state(d: Dictionary) -> void:
	var rk: Array = d.get("rocks", [])
	if rk.size() == rocks.size():
		for i in rocks.size():
			var r: Dictionary = rocks[i]
			var am := float(rk[i][0])
			if int(rk[i][1]) == 1:
				r.amount = 0.0
				_rock_dead(r)
			else:
				r.amount = am
				if r.node != null:
					r.node.scale = Vector3.ONE * (.3 + .7 * maxf(0.0, am) / r.amount0)
	var st: Dictionary = d.get("station", {})
	for k in st:
		if station.res.has(k):
			station.res[k] = float(st[k])
	badge_update(station)
	for e in d.get("buildings", []):
		if not TYPES.has(e.k):
			continue
		var cells := []
		for c in e.cells:
			cells.append(int(c))
		var xf := Transform3D(Basis(_to_v3(e.x), _to_v3(e.y), _to_v3(e.z)), _to_v3(e.o))
		var b := place_building(e.k, {"center": _to_v3(e.c), "cells": cells}, xf)
		if b.has("res"):
			for k in e.res:
				if b.res.has(k):
					b.res[k] = float(e.res[k])
			badge_update(b)
		if b.has("acc"):
			for k in e.acc:
				b.acc[k] = float(e.acc[k])
	var changed: Array = []
	for rb in d.get("roads", []):
		add_road_block(int(rb), changed)
	if not changed.is_empty():
		occ_ver += 1
		astar_update(changed)
	oxygen = float(d.get("oxygen", 0.0))

func load_local() -> void:
	if no_save or not FileAccess.file_exists(save_path):
		return
	var w = JSON.parse_string(FileAccess.get_file_as_string(save_path))
	if not (w is Dictionary) or not w.has("json"):
		return
	var d = JSON.parse_string(str(w.json))
	if d is Dictionary:
		apply_state(d)
		save_time = int(w.get("updatedAt", 0))
		save_hash = state_json().hash()

func save_local() -> void:
	if no_save:
		return
	var js := state_json()
	var h := js.hash()
	if h == save_hash:
		return
	save_hash = h
	save_time = int(Time.get_unix_time_from_system() * 1000.0)
	Worlds.write_wrapper(save_path, js, save_time, int(G.world.get("played", 0)))

# записать текущее состояние сейчас (для окна сохранений / выхода)
func flush_save() -> void:
	if no_save:
		return
	save_hash = 0
	save_local()
	_touch_world()

func _touch_world() -> void:
	if no_save:
		return
	Worlds.touch(G.world, played_acc)
	played_acc = 0.0

func reload_world() -> void:
	# после загрузки слота набор участков мог измениться — возвращаемся на планету
	get_tree().change_scene_to_file("res://colony_planet.tscn")

func to_planet() -> void:
	if not no_save:
		save_local()
		_touch_world()
		if cloud != null and cloud.signed_in():
			cloud.sync()
	get_tree().change_scene_to_file("res://colony_planet.tscn")

func to_worlds() -> void:
	if not no_save:
		save_local()
		_touch_world()
		if cloud != null and cloud.signed_in():
			cloud.sync()
	get_tree().change_scene_to_file("res://menu.tscn")

# Сохранение из облака новее: кладём его на место локального (старое — в save_prev.json) и перезапускаем сцену
func stash_remote(js: String, ts: int) -> void:
	if FileAccess.file_exists(save_path):
		Worlds.copy_file(save_path, Worlds.dir(str(G.world.id)) + "/auto_prev.json")
	Worlds.write_wrapper(save_path, js, ts, int(G.world.get("played", 0)))

func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_PAUSED or what == NOTIFICATION_WM_CLOSE_REQUEST or what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		if cloud != null and not no_save:
			save_local()
			_touch_world()
			if cloud.signed_in():
				cloud.sync()

# ------------------------------------------------------------------ frame

var cpu_ms := 0.0
var t_cull := 0.0
var t_units := 0.0

func _process(delta: float) -> void:
	var t0 := Time.get_ticks_usec()
	_process_body(delta)
	cpu_ms = lerpf(cpu_ms, (Time.get_ticks_usec() - t0) / 1000.0, .1)

var frame_no := 0

func _process_body(delta: float) -> void:
	frame_no += 1
	var dt := minf(.05, delta)
	if touches.is_empty() and not mouse_drag and (absf(vx) > .05 or absf(vy) > .05):
		pan(vx, vy)
		vx *= .93
		vy *= .93
	zoom += (zoom_target - zoom) * minf(1.0, dt * 6.0)
	_cam_update()
	var ga := clampf((40.0 - zoom) / 14.0, 0.0, .32) if grid_on else 0.0
	ground_mat.set_shader_parameter("grid_a", ga)
	var ta := Time.get_ticks_usec()
	_perf(dt)
	t_cull = lerpf(t_cull, (Time.get_ticks_usec() - ta) / 1000.0, .1)
	ta = Time.get_ticks_usec()
	if drill:
		drill.rotate_y(dt * 2.2)
	dozer_tick(d1, dt)
	dozer_tick(d2, dt)
	truck_tick(truck, dt)
	t_units = lerpf(t_units, (Time.get_ticks_usec() - ta) / 1000.0, .1)
	for i in range(fx.size() - 1, -1, -1):
		var f: Dictionary = fx[i]
		f.t += dt
		var q := minf(1.0, f.t / .4)
		var lift := .02 + .35 * (1 - q) * (1 - q)
		if q >= 1.0:
			lift += absf(sin((f.t - .4) * 14.0)) * maxf(0.0, .1 - (f.t - .4) * .3)
		f.node.position = Flat.surf(f.d, lift)
	var show_b := zoom < 44.0
	for b in buildings:
		if b.has("badge"):
			b.badge.sp.visible = show_b and b.get("vis", true)
	update_ghost()
	save_t += dt
	played_acc += dt
	if save_t > 20.0:
		save_t = 0.0
		save_local()
		_touch_world()

var cull_dirty := true
var cull_key := Vector3()

func _perf(_dt: float) -> void:
	# Видимость считаем только когда камера сдвинулась
	var key := Vector3(tgt.x, tgt.z, zoom)
	if cull_dirty or (key - cull_key).length() > .35:
		cull_key = key
		cull_dirty = false
		var rad := zoom * 2.1 + 14.0
		var r2 := rad * rad
		var tg := Vector3(tgt.x, 0.0, tgt.z)
		for c in cull_items:
			var d: Vector3 = c.src.dir - tg
			var v: bool = (d.x * d.x + d.z * d.z) < r2
			if v and c.n == null:
				c.n = ensure_rock(c.src)
				c.vis = false
			if v != c.vis:
				c.vis = v
				if c.n != null:
					c.n.visible = v
			c.src["vis"] = v

var good_n := 0

# ------------------------------------------------------------------ test helper (used only by --shot runs)
func _shot_run() -> void:
	var path := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--steps="):
			path = a.substr(8)
	var lines := FileAccess.get_file_as_string(path).split("\n", false)
	for ln in lines:
		var parts := ln.strip_edges().split(" ", false, 1)
		if parts.is_empty():
			continue
		match parts[0]:
			"wait":
				for i in int(parts[1]):
					await get_tree().process_frame
			"waits":
				await get_tree().create_timer(float(parts[1])).timeout
			"shot":
				await RenderingServer.frame_post_draw
				get_viewport().get_texture().get_image().save_png(parts[1])
			"do":
				var ex := Expression.new()
				if ex.parse(parts[1]) == OK:
					var r = ex.execute([], self, true)
					if ex.has_execute_failed():
						print("EXPR FAIL: ", parts[1], " ", ex.get_error_text())
					elif r != null:
						print("= ", r)
				else:
					print("PARSE FAIL: ", parts[1], " ", ex.get_error_text())
			"quit":
				get_tree().quit()
	get_tree().quit()

func sim(sec: float) -> String:
	var t0 := Time.get_ticks_msec()
	for i in int(sec / .05):
		_process(.05)
	return "sim %.0fs took %dms | rock %d ore %d | %s | rocks hit: %d" % [sec, Time.get_ticks_msec() - t0, total("rock"), total("ore"), ",".join(units.map(func(u): return u.state)), rocks.filter(func(r): return r.amount < r.amount0).size()]

func dbg_build(k: String, d: Vector3, sw: bool = false) -> String:
	var t: Dictionary = TYPES[k]
	var fp := footprint(Flat.cell_of(d), t.w, t.h, sw)
	for c in fp.cells:
		if occ.has(c) or not Flat.cell_flat(c):
			return "blocked"
	place_building(k, fp, Transform3D(Flat.basis_from(fp.center, fp.fwd), Flat.surf(fp.center, -.01)))
	return "ok"

func dbg_at(k: String, ang: float, bearing: float, sw: bool = false) -> String:
	for i in 60:
		var r := dbg_build(k, Flat.offset(S, ang + i * .02, bearing + i * .1), sw)
		if r == "ok":
			return "ok " + str(i)
	return "blocked"

func dbg_rover() -> String:
	var out := ""
	var m: Node3D = d1.node.get_meta("model")
	var q := [m]
	while not q.is_empty():
		var n: Node = q.pop_back()
		for c in n.get_children():
			q.append(c)
		if n is MeshInstance3D:
			for i in n.mesh.get_surface_count():
				var mt = n.mesh.surface_get_material(i)
				if mt is BaseMaterial3D:
					out += "%s[%d] tex=%s col=%s met=%s rough=%s emis=%s\n" % [n.name, i, mt.albedo_texture, mt.albedo_color, mt.metallic, mt.roughness, mt.emission]
	return out

func dbg_drive(u: Dictionary, n: int) -> void:
	var target: Vector3 = u.dir.rotated(Vector3(0, 1, 0).cross(u.dir).normalized(), .06)
	for i in n:
		step_toward(u, target, .05)

func dbg_unit_to(u: Dictionary, ang: float, bearing: float) -> void:
	u.dir = Flat.offset(S, ang, bearing)
	place_unit(u)

func dbg_arrow(u: Dictionary) -> void:
	var n := Node3D.new()
	var m := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(.06, .06, 2.0)
	m.mesh = bm
	var mt := StandardMaterial3D.new()
	mt.albedo_color = Color(1, 0, 0)
	mt.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.material_override = mt
	m.position = Vector3(0, .6, 1.0)
	n.add_child(m)
	root.add_child(n)
	place(n, u.dir, u.fwd, .0)

func dbg_rocks(dst: float = 7.0) -> void:
	var i := 0
	for t in ["s", "b", "c", "m"]:
		var spec: Dictionary = RT[t]
		var h: Node3D = _rock_cluster(spec, 1.0) if spec.has("cluster") else I(spec.model, spec.w)
		root.add_child(h)
		var d := Flat.offset(S, dst / R, i * PI / 2.0 + .3)
		place(h, d, Flat.cell_fwd(Flat.cell_of(d)), -.03, 0.0)
		i += 1

func dbg_cpu() -> String:
	return "paths %d max %.1fms | script %.2fms (perf/cull %.2f, units %.2f)" % [path_n, path_max_ms, cpu_ms, t_cull, t_units]

func dbg_stats() -> String:
	var p := Performance
	return "FPS %d | draw %d | prim %dk | objs %d | proc %.1fms | nodes %d | vmem %.0fMB" % [
		Engine.get_frames_per_second(),
		p.get_monitor(p.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
		p.get_monitor(p.RENDER_TOTAL_PRIMITIVES_IN_FRAME) / 1000,
		p.get_monitor(p.RENDER_TOTAL_OBJECTS_IN_FRAME),
		p.get_monitor(p.TIME_PROCESS) * 1000.0,
		p.get_monitor(p.OBJECT_NODE_COUNT),
		p.get_monitor(p.RENDER_VIDEO_MEM_USED) / 1048576.0]

func load_slot_test() -> bool:
	return Worlds.slot_load(str(G.world.id), 1)

func dbg_counts() -> String:
	return "buildings %d roads %d rocks_hit %d ore %d" % [buildings.size(), road_blocks.size(), rocks.filter(func(r): return r.amount < r.amount0).size(), total("ore")]
