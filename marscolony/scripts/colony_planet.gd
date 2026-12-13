extends Node
# Режим «Колонии»: планета с сеткой участков. Нажмите на участок рядом с занятым, чтобы открыть его.

const RAD := 10.0
const FN := [Vector3(1, 0, 0), Vector3(-1, 0, 0), Vector3(0, 1, 0), Vector3(0, -1, 0), Vector3(0, 0, 1), Vector3(0, 0, -1)]
const FU := [Vector3(0, 0, -1), Vector3(0, 0, 1), Vector3(1, 0, 0), Vector3(1, 0, 0), Vector3(1, 0, 0), Vector3(-1, 0, 0)]
const FV := [Vector3(0, 1, 0), Vector3(0, 1, 0), Vector3(0, 0, -1), Vector3(0, 0, 1), Vector3(0, 1, 0), Vector3(0, 1, 0)]
const DMIN := 13.0
const DMAX := 42.0

var S := 3
var cam: Camera3D
var sv: SubViewport
var root: Node3D
var mat: ShaderMaterial
var plot_img: Image
var plot_tex: ImageTexture
var dist := 28.0
var dist_t := 28.0
var touches := {}
var last_pinch := 0.0
var mouse_drag := false
var press_pos := Vector2.ZERO
var press_t := 0
var moved := 0.0
var vx := 0.0
var vy := 0.0
var settled := {}      # "f_i_j" -> true
var avail := {}
var sel := Vector3i(-1, -1, -1)
var main_plot := Vector3i(4, 1, 1)
var no_save := false

var layer: CanvasLayer
var ctl: Control
var card: PanelContainer
var card_title: Label
var card_info: Label
var card_btn: Button
var card_chip: Label
var count_lbl: Label
var side: VBoxContainer
var top: Control
var gear: Button
var settings: SettingsUI
var saves: SavesUI
var cloud: Cloud
var time_acc := 0.0
var played_acc := 0.0

func key(p: Vector3i) -> String:
	return "%d_%d_%d" % [p.x, p.y, p.z]

func pname(p: Vector3i) -> String:
	return "%s%d" % [char(65 + p.x), p.z * S + p.y + 1]

# ---------------------------------------------------------------- геометрия участков
func face_of(d: Vector3) -> int:
	var a := d.abs()
	if a.x >= a.y and a.x >= a.z:
		return 0 if d.x > 0 else 1
	if a.y >= a.z:
		return 2 if d.y > 0 else 3
	return 4 if d.z > 0 else 5

func plot_at(d: Vector3) -> Vector3i:
	var f := face_of(d)
	var dn := d.dot(FN[f])
	var u := d.dot(FU[f]) / dn
	var v := d.dot(FV[f]) / dn
	var i := clampi(int(floor((u * .5 + .5) * S)), 0, S - 1)
	var j := clampi(int(floor((v * .5 + .5) * S)), 0, S - 1)
	return Vector3i(f, i, j)

func plot_dir(p: Vector3i, di: float = 0.0, dj: float = 0.0) -> Vector3:
	var u := ((p.y + .5 + di) / S) * 2.0 - 1.0
	var v := ((p.z + .5 + dj) / S) * 2.0 - 1.0
	return (FN[p.x] + FU[p.x] * u + FV[p.x] * v).normalized()

func neighbors(p: Vector3i) -> Array:
	var out := {}
	for di in [-1, 0, 1]:
		for dj in [-1, 0, 1]:
			if di == 0 and dj == 0:
				continue
			var q := plot_at(plot_dir(p, di, dj))
			if q != p:
				out[q] = true
	return out.keys()

func total_plots() -> int:
	return 6 * S * S

# ---------------------------------------------------------------- состояние мира
func refresh_state() -> void:
	settled.clear()
	avail.clear()
	for f in Worlds.game_files(str(G.world.id)):
		if f.begins_with("plot_"):
			var parts: PackedStringArray = f.trim_prefix("plot_").trim_suffix(".json").split("_")
			if parts.size() == 3:
				settled[key(Vector3i(int(parts[0]), int(parts[1]), int(parts[2])))] = true
	if settled.is_empty():
		settled[key(main_plot)] = true
	for k in settled.keys():
		var parts: PackedStringArray = k.split("_")
		for q in neighbors(Vector3i(int(parts[0]), int(parts[1]), int(parts[2]))):
			if not settled.has(key(q)):
				avail[key(q)] = true
	_paint_tex()
	if count_lbl:
		count_lbl.text = "Занято участков: %d из %d" % [settled.size(), total_plots()]

func _paint_tex() -> void:
	plot_img.fill(Color(0, 0, 0))
	for k in settled.keys():
		var p: PackedStringArray = k.split("_")
		plot_img.set_pixel(int(p[0]) * 8 + int(p[1]), int(p[2]), Color(2.0 / 255.0, 0, 0))
	for k in avail.keys():
		var p: PackedStringArray = k.split("_")
		plot_img.set_pixel(int(p[0]) * 8 + int(p[1]), int(p[2]), Color(1.0 / 255.0, 0, 0))
	plot_tex.update(plot_img)

# ---------------------------------------------------------------- сцена
func _ready() -> void:
	MSkin.fonts()
	if G.world.is_empty():
		G.world = Worlds.world_meta("wtest") if Worlds.world_meta("wtest").has("id") else Worlds.create("Тест колоний", "colony", 3, 12345678, "wtest")
	S = maxi(2, int(G.world.get("size", 3)))
	main_plot = Vector3i(4, S / 2, S / 2)
	var ua := OS.get_cmdline_user_args()
	no_save = ("--nosave" in ua) or ("--shot" in ua and not ("--savetest" in ua))
	var mobile := OS.has_feature("android") or OS.has_feature("ios")
	G.portrait = (get_window().size.y > get_window().size.x) if mobile else ("--portrait" in ua)
	if not mobile and not G.portrait:
		get_window().min_size = Vector2i(960, 540)
	get_window().content_scale_size = Vector2i(390, 844) if G.portrait else Vector2i(960, 540)
	var bg := CanvasLayer.new()
	bg.layer = -10
	add_child(bg)
	var back := ColorRect.new()
	back.set_anchors_preset(Control.PRESET_FULL_RECT)
	back.mouse_filter = Control.MOUSE_FILTER_IGNORE
	back.color = Color(0.027, 0.02, 0.039)
	bg.add_child(back)
	var sky := StarSky.new()
	sky.set_anchors_preset(Control.PRESET_FULL_RECT)
	bg.add_child(sky)
	sv = SubViewport.new()
	sv.transparent_bg = true
	sv.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	sv.size = Vector2i(800, 600)
	add_child(sv)
	var l3 := CanvasLayer.new()
	l3.layer = -5
	add_child(l3)
	var tr := TextureRect.new()
	tr.set_anchors_preset(Control.PRESET_FULL_RECT)
	tr.texture = sv.get_texture()
	tr.stretch_mode = TextureRect.STRETCH_SCALE
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	l3.add_child(tr)
	var env := Environment.new()
	env.background_mode = Environment.BG_CLEAR_COLOR
	var we := WorldEnvironment.new()
	we.environment = env
	sv.add_child(we)
	cam = Camera3D.new()
	cam.fov = 40.0
	cam.near = 1.0
	cam.far = 200.0
	cam.position = Vector3(0, 0, dist)
	sv.add_child(cam)
	root = Node3D.new()
	sv.add_child(root)
	plot_img = Image.create(48, 8, false, Image.FORMAT_R8)
	plot_tex = ImageTexture.create_from_image(plot_img)
	mat = ShaderMaterial.new()
	mat.shader = load("res://scripts/cplanet.gdshader")
	mat.set_shader_parameter("t1", load("res://tex/t1.jpg"))
	mat.set_shader_parameter("t4", load("res://tex/t4.jpg"))
	mat.set_shader_parameter("plots", plot_tex)
	mat.set_shader_parameter("S", S)
	mat.set_shader_parameter("seed_off", float(int(G.world.get("seed", 1)) % 997))
	var sm := SphereMesh.new()
	sm.radius = RAD
	sm.height = RAD * 2.0
	sm.radial_segments = 128
	sm.rings = 64
	var mi := MeshInstance3D.new()
	mi.mesh = sm
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(mi)
	_build_ui()
	get_window().size_changed.connect(_relayout)
	_relayout()
	dist = 28.0 if G.portrait else 37.0
	dist_t = dist
	apply_settings()
	refresh_state()
	_home()
	if "--shot" in ua:
		_shot_run()

func apply_settings() -> void:
	var q: int = G.cfg.quality
	sv.msaa_3d = Viewport.MSAA_2X if q >= 2 else Viewport.MSAA_DISABLED
	var mobile := OS.has_feature("android") or OS.has_feature("ios")
	Engine.max_fps = 30 if G.cfg.fps30 else (60 if mobile else 0)
	if OS.has_feature("pc"):
		var win := get_window()
		var fs := Window.MODE_FULLSCREEN if G.cfg.fullscreen else Window.MODE_WINDOWED
		if win.mode != fs:
			win.mode = fs
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if G.cfg.vsync else DisplayServer.VSYNC_DISABLED)

func _home() -> void:
	root.basis = Basis(Quaternion(plot_dir(main_plot), Vector3(0, 0, 1)))
	vx = 0.0
	vy = 0.0

# ---------------------------------------------------------------- интерфейс
func _build_ui() -> void:
	layer = CanvasLayer.new()
	layer.layer = 1
	add_child(layer)
	ctl = Control.new()
	ctl.set_anchors_preset(Control.PRESET_FULL_RECT)
	ctl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ctl.theme = MSkin.theme()
	layer.add_child(ctl)
	top = VBoxContainer.new()
	top.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ctl.add_child(top)
	var t := MSkin.lbl("Колонии · " + str(G.world.get("name", "")), 16, Color.WHITE, true)
	t.add_theme_color_override("font_shadow_color", Color(0, 0, 0, .7))
	t.add_theme_constant_override("shadow_offset_x", 1)
	t.add_theme_constant_override("shadow_offset_y", 1)
	top.add_child(t)
	count_lbl = MSkin.lbl("", 12, Color(1, 1, 1, .85))
	top.add_child(count_lbl)
	gear = MSkin.btn("⚙", false, 40, 18)
	gear.custom_minimum_size = Vector2(40, 40)
	for st in ["normal", "hover"]:
		gear.add_theme_stylebox_override(st, MSkin.sb(Color(14 / 255.0, 10 / 255.0, 8 / 255.0, .66), Color(1, 1, 1, .26), 1, 20))
	gear.pressed.connect(func(): settings.open())
	ctl.add_child(gear)
	side = VBoxContainer.new()
	side.add_theme_constant_override("separation", 10)
	ctl.add_child(side)
	for e in [["⌖", func(): _home()], ["+", func(): dist_t = clampf(dist_t * .8, DMIN, DMAX)], ["−", func(): dist_t = clampf(dist_t * 1.25, DMIN, DMAX)]]:
		var b := MSkin.btn(e[0], false, 42, 20)
		b.custom_minimum_size = Vector2(42, 42)
		b.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
		for st in ["normal", "hover"]:
			b.add_theme_stylebox_override(st, MSkin.sb(Color(14 / 255.0, 10 / 255.0, 8 / 255.0, .66), Color(1, 1, 1, .26), 1, 21))
		b.pressed.connect(e[1])
		side.add_child(b)
	# карточка участка
	card = PanelContainer.new()
	card.add_theme_stylebox_override("panel", MSkin.sb(Color("140c08"), MSkin.GOLD, 1, 20, [16, 14, 16, 14]))
	card.visible = false
	ctl.add_child(card)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 8)
	card.add_child(v)
	var hb := HBoxContainer.new()
	card_title = MSkin.lbl("", 20, MSkin.TXT, true)
	card_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	hb.add_child(card_title)
	card_chip = MSkin.lbl("500×500 клеток", 11, MSkin.GOLD)
	hb.add_child(card_chip)
	v.add_child(hb)
	card_info = MSkin.lbl("", 13, MSkin.DIM, false, true)
	v.add_child(card_info)
	var br := HBoxContainer.new()
	br.add_theme_constant_override("separation", 8)
	card_btn = MSkin.btn("Открыть участок", true, 48)
	card_btn.pressed.connect(_open_plot)
	br.add_child(card_btn)
	var bx := MSkin.btn("Закрыть", false, 48)
	bx.size_flags_stretch_ratio = .6
	bx.pressed.connect(func(): _select(Vector3i(-1, -1, -1)))
	br.add_child(bx)
	v.add_child(br)
	# окна
	cloud = Cloud.new()
	add_child(cloud)
	cloud.setup(null)
	settings = SettingsUI.new()
	settings.in_game = true
	ctl.add_child(settings)
	settings.setup()
	settings.bind_cloud(cloud)
	settings.changed.connect(apply_settings)
	saves = SavesUI.new()
	ctl.add_child(saves)
	saves.setup(self)
	saves.to_worlds.connect(to_worlds)
	settings.saves_pressed.connect(func():
		settings.close()
		saves.open())
	settings.worlds_pressed.connect(func():
		settings.close()
		to_worlds())

func _relayout() -> void:
	var vp := get_viewport().get_visible_rect().size
	cam.keep_aspect = Camera3D.KEEP_WIDTH if G.portrait else Camera3D.KEEP_HEIGHT
	sv.size = Vector2i(maxi(64, get_window().size.x), maxi(64, get_window().size.y))
	top.position = Vector2(16, 14)
	gear.position = Vector2(vp.x - 16 - 40, 12)
	side.position = Vector2(14, vp.y * (.42 if G.portrait else .3))
	var cw := minf(vp.x - 24, 440.0)
	card.custom_minimum_size = Vector2(cw, 0)
	card.size = Vector2(cw, 0)
	_place_card()
	settings.relayout()
	saves.relayout()

func _place_card() -> void:
	var vp := get_viewport().get_visible_rect().size
	card.reset_size()
	var cw := minf(vp.x - 24, 440.0)
	card.size = Vector2(cw, card.get_combined_minimum_size().y)
	card.position = Vector2((vp.x - cw) / 2.0, vp.y - card.size.y - (24.0 if OS.has_feature("android") else 12.0))

func _select(p: Vector3i) -> void:
	sel = p
	mat.set_shader_parameter("sel", Vector3(p.x, p.y, p.z))
	if p.x < 0:
		card.visible = false
		return
	var k := key(p)
	card_title.text = "Участок " + pname(p)
	if settled.has(k):
		var info := plot_summary(p)
		card_info.text = info
		card_btn.text = "Открыть участок"
		card_btn.disabled = false
	elif avail.has(k):
		card_info.text = "Свободный участок рядом с вашей колонией. Здесь можно основать новую колонию: всё начинается заново, склады и ресурсы у участков свои."
		card_btn.text = "Основать колонию"
		card_btn.disabled = false
	else:
		card_info.text = "Слишком далеко. Сначала займите участки по соседству с вашей колонией."
		card_btn.text = "Недоступно"
		card_btn.disabled = true
	card.visible = true
	await get_tree().process_frame
	_place_card()

func plot_summary(p: Vector3i) -> String:
	var path := Worlds.plot_path(str(G.world.id), p.x, p.y, p.z)
	if not FileAccess.file_exists(path):
		return "Стартовый участок. Колония ещё не начата."
	var w = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not (w is Dictionary):
		return "Колония основана."
	var d = JSON.parse_string(str(w.get("json", "{}")))
	var nb := 0
	var rd := 0
	if d is Dictionary:
		nb = (d.get("buildings", []) as Array).size()
		rd = (d.get("roads", []) as Array).size()
	var sides := neighbors(p).filter(func(q): return settled.has(key(q))).map(func(q): return pname(q))
	return "Колония: зданий %d, дорог %d. Сохранено: %s.%s" % [nb, rd, Worlds.fmt_when(int(w.get("updatedAt", 0))),
		(" Соседи: " + ", ".join(sides) + ".") if not sides.is_empty() else ""]

func _open_plot() -> void:
	if sel.x < 0:
		return
	var k := key(sel)
	if not (settled.has(k) or avail.has(k)):
		return
	G.plot = [sel.x, sel.y, sel.z]
	get_tree().change_scene_to_file("res://colony.tscn")

# хозяин для окна «Сохранения»
func flush_save() -> void:
	_touch()

func _touch() -> void:
	if not no_save:
		Worlds.touch(G.world, played_acc)
	played_acc = 0.0

func reload_world() -> void:
	get_tree().reload_current_scene()

func to_worlds() -> void:
	_touch()
	get_tree().change_scene_to_file("res://menu.tscn")

func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_PAUSED or what == NOTIFICATION_WM_CLOSE_REQUEST:
		_touch()

# ---------------------------------------------------------------- ввод
func _ui_blocks(pos: Vector2) -> bool:
	if settings.visible or saves.visible:
		return true
	for c in [gear, side, card]:
		if c.visible and c.get_global_rect().has_point(pos):
			return true
	return false

func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and e.keycode == KEY_ESCAPE:
		if settings.visible:
			settings.close()
		elif saves.visible:
			saves.close()
		elif card.visible:
			_select(Vector3i(-1, -1, -1))
		else:
			settings.open()
		return
	if settings.visible or saves.visible:
		return
	if e is InputEventScreenTouch:
		if e.pressed:
			touches[e.index] = e.position
			if touches.size() == 1:
				press_pos = e.position
				press_t = Time.get_ticks_msec()
				moved = 0.0
			vx = 0.0
			vy = 0.0
			if touches.size() == 2:
				var v := touches.values()
				last_pinch = (v[0] - v[1]).length()
		else:
			if touches.size() == 1 and moved < 14.0 and Time.get_ticks_msec() - press_t < 600:
				_tap(e.position)
			touches.erase(e.index)
			last_pinch = 0.0
	elif e is InputEventScreenDrag:
		if not touches.has(e.index):
			return
		touches[e.index] = e.position
		if touches.size() == 1:
			moved += e.relative.length()
			spin(e.relative.x, e.relative.y)
			vx = e.relative.x
			vy = e.relative.y
		elif touches.size() == 2:
			moved += 100.0
			var v := touches.values()
			var dd: float = (v[0] - v[1]).length()
			if last_pinch > 0 and dd > 1.0:
				dist_t = clampf(dist_t * (last_pinch / dd), DMIN, DMAX)
				dist = dist_t
			last_pinch = dd
	elif e is InputEventMouseButton and e.device != InputEvent.DEVICE_ID_EMULATION:
		if e.button_index == MOUSE_BUTTON_LEFT:
			if e.pressed:
				mouse_drag = true
				press_pos = e.position
				press_t = Time.get_ticks_msec()
				moved = 0.0
				vx = 0.0
				vy = 0.0
			else:
				if mouse_drag and moved < 8.0:
					_tap(e.position)
				mouse_drag = false
		elif e.pressed and e.button_index == MOUSE_BUTTON_WHEEL_UP:
			dist_t = clampf(dist_t * .9, DMIN, DMAX)
		elif e.pressed and e.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			dist_t = clampf(dist_t * 1.1, DMIN, DMAX)
	elif e is InputEventMouseMotion and e.device != InputEvent.DEVICE_ID_EMULATION:
		if mouse_drag:
			moved += e.relative.length()
			spin(e.relative.x, e.relative.y)
			vx = e.relative.x
			vy = e.relative.y

func spin(dx: float, dy: float) -> void:
	var vp := get_viewport().get_visible_rect().size
	var ref_px := vp.x if cam.keep_aspect == Camera3D.KEEP_WIDTH else vp.y
	var per := 2.0 * (dist - RAD) * tan(deg_to_rad(cam.fov) / 2.0) / ref_px / RAD
	var inv := -1.0 if G.cfg.invert else 1.0
	var sens: float = G.cfg.sens
	root.basis = Basis(Vector3.UP, dx * per * sens * inv) * root.basis
	root.basis = Basis(Vector3.RIGHT, dy * per * sens * inv) * root.basis
	root.basis = root.basis.orthonormalized()

func _tap(pos: Vector2) -> void:
	if _ui_blocks(pos):
		return
	var hit = pick_dir(pos)
	if hit == null:
		_select(Vector3i(-1, -1, -1))
		return
	_select(plot_at(hit))

# Луч от камеры через точку экрана -> точка на сфере -> направление в системе планеты
func pick_dir(pos: Vector2) -> Variant:
	var o := cam.global_position
	var d := cam.project_ray_normal(pos * Vector2(sv.size) / get_viewport().get_visible_rect().size)
	var b := o.dot(d)
	var c := o.dot(o) - RAD * RAD
	var disc := b * b - c
	if disc < 0.0:
		return null
	var t := -b - sqrt(disc)
	if t < 0.0:
		return null
	var hp := o + d * t
	return (root.basis.transposed() * hp).normalized()

func _process(delta: float) -> void:
	var dt := minf(.05, delta)
	time_acc += dt
	played_acc += dt
	mat.set_shader_parameter("time", time_acc)
	if touches.is_empty() and not mouse_drag and (absf(vx) > .05 or absf(vy) > .05):
		spin(vx, vy)
		vx *= .93
		vy *= .93
	dist += (dist_t - dist) * minf(1.0, dt * 6.0)
	cam.position = Vector3(0, 0, dist)

# ---------------------------------------------------------------- тесты (--shot)
func _shot_run() -> void:
	var path := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--steps="):
			path = a.substr(8)
	for ln in FileAccess.get_file_as_string(path).split("\n", false):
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

func dbg_pick(x: float, y: float) -> void:
	_tap(Vector2(x, y))

func dbg_click(x: float, y: float) -> void:
	for pr in [true, false]:
		var ev := InputEventMouseButton.new()
		ev.button_index = MOUSE_BUTTON_LEFT
		ev.pressed = pr
		ev.position = Vector2(x, y)
		ev.global_position = Vector2(x, y)
		Input.parse_input_event(ev)
		await get_tree().process_frame
