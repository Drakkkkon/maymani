extends Node
# Стартовый экран: список миров, создание мира, импорт из файла.

const GAME_SCENES := {"planet": "res://main.tscn", "colony": "res://colony_planet.tscn"}
const COLONIES_READY := true

var root: Control
var page: MarginContainer
var toast: Label
var toast_t := 0.0
var picker: FilePick
var cloud: Cloud
var settings: SettingsUI
var modal: Control = null
var screen := "list"
var vp := Vector2(390, 844)

# форма «Новый мир»
var nw_name: LineEdit
var nw_seed: LineEdit
var nw_mode := "planet"
var nw_size := 3

func _ready() -> void:
	MSkin.fonts()
	var ua := OS.get_cmdline_user_args()
	var mobile := OS.has_feature("android") or OS.has_feature("ios")
	G.portrait = (get_window().size.y > get_window().size.x) if mobile else ("--portrait" in ua)
	if not mobile and not G.portrait:
		get_window().min_size = Vector2i(960, 540)
	get_window().content_scale_size = Vector2i(390, 844) if G.portrait else Vector2i(960, 540)
	Worlds.migrate()
	# тесты (--shot) идут сразу в игру, если не просили меню
	if "--shot" in ua and not ("--menu" in ua):
		G.world = Worlds.default_world()
		if "--cplanet" in ua:
			G.world = Worlds.create("Колонии Альфа", "colony", 3, 12345678, "wtest2")
			get_tree().change_scene_to_file.call_deferred("res://colony_planet.tscn")
			return
		if "--colony" in ua:
			G.world = Worlds.world_meta("wtest") if Worlds.world_meta("wtest").has("id") else Worlds.create("Тест колоний", "colony", 3, 12345678, "wtest")
			G.plot = [4, 1, 1]
			get_tree().change_scene_to_file.call_deferred("res://colony.tscn")
			return
		_go.call_deferred()
		return
	_build()
	if "--shot" in ua:
		_shot_run()

func _go() -> void:
	var mode := str(G.world.get("mode", "planet"))
	get_tree().change_scene_to_file(GAME_SCENES.get(mode, GAME_SCENES.planet))

# ---------------------------------------------------------------- каркас
func _build() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	root = Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.theme = MSkin.theme()
	layer.add_child(root)
	var bg := ColorRect.new()
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bg.color = Color("0d0705")
	root.add_child(bg)
	var sky := StarSky.new()
	sky.set_anchors_preset(Control.PRESET_FULL_RECT)
	sky.modulate = Color(1, 1, 1, .55)
	root.add_child(sky)
	page = MarginContainer.new()
	page.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.add_child(page)
	toast = MSkin.lbl("", 13, MSkin.INK, true)
	toast.add_theme_stylebox_override("normal", MSkin.sb(MSkin.GOLD, Color(0, 0, 0, 0), 0, 12, [14, 8, 14, 8]))
	toast.visible = false
	toast.z_index = 50
	root.add_child(toast)
	picker = FilePick.new()
	add_child(picker)
	cloud = Cloud.new()
	add_child(cloud)
	cloud.setup(null)
	settings = SettingsUI.new()
	root.add_child(settings)
	settings.setup()
	settings.bind_cloud(cloud)
	get_viewport().size_changed.connect(_relayout)
	_relayout()
	show_list()

func _relayout() -> void:
	vp = get_viewport().get_visible_rect().size
	var w := minf(vp.x - 32.0, 540.0)
	var mx := int((vp.x - w) / 2.0)
	page.add_theme_constant_override("margin_left", mx)
	page.add_theme_constant_override("margin_right", mx)
	page.add_theme_constant_override("margin_top", 26 if G.portrait else 18)
	page.add_theme_constant_override("margin_bottom", 18)
	if settings:
		settings.relayout()

func _clear() -> void:
	for c in page.get_children():
		page.remove_child(c)
		c.queue_free()

func say(t: String) -> void:
	toast.text = t
	toast.visible = true
	toast.reset_size()
	toast.position = Vector2((vp.x - toast.size.x) / 2.0, vp.y - 110)
	toast_t = 3.0

func _process(dt: float) -> void:
	if toast_t > 0.0:
		toast_t -= dt
		if toast_t <= 0.0:
			toast.visible = false

# ---------------------------------------------------------------- список миров
func show_list() -> void:
	screen = "list"
	_clear()
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 12)
	page.add_child(v)
	var head := HBoxContainer.new()
	var t := MSkin.lbl("Миры", 26, MSkin.TXT, true)
	t.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	head.add_child(t)
	var gear := MSkin.btn("⚙", false, 42, 18)
	gear.custom_minimum_size = Vector2(46, 42)
	gear.size_flags_horizontal = Control.SIZE_SHRINK_END
	gear.pressed.connect(func(): settings.open())
	head.add_child(gear)
	v.add_child(head)
	var sc := ScrollContainer.new()
	sc.size_flags_vertical = Control.SIZE_EXPAND_FILL
	sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	sc.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_SHOW_NEVER
	sc.scroll_deadzone = 12
	v.add_child(sc)
	var lst := VBoxContainer.new()
	lst.add_theme_constant_override("separation", 10)
	lst.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	sc.add_child(lst)
	var worlds := Worlds.list()
	if worlds.is_empty():
		lst.add_child(MSkin.lbl("Пока нет миров. Создайте первый — кнопка «Новый мир».", 14, MSkin.DIM, false, true))
	for m in worlds:
		lst.add_child(_card(m))
	lst.add_child(MSkin.lbl("Каждый мир сохраняется на устройстве без интернета. Облако нужно только чтобы продолжить на другом устройстве.", 12, MSkin.DIM, false, true))
	var foot := HBoxContainer.new()
	foot.add_theme_constant_override("separation", 10)
	var bf := MSkin.btn("Из файла", false, 50)
	bf.size_flags_stretch_ratio = .8
	bf.pressed.connect(_import)
	foot.add_child(bf)
	var bn := MSkin.btn("+ Новый мир", true, 50, 15)
	bn.size_flags_stretch_ratio = 1.2
	bn.pressed.connect(show_new)
	foot.add_child(bn)
	v.add_child(foot)

func _card(m: Dictionary) -> Control:
	var b := Button.new()
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(0, 92)
	var first := not worlds_is_first_done
	for s in ["normal", "hover"]:
		b.add_theme_stylebox_override(s, MSkin.sb(MSkin.CARD, MSkin.GOLD if first else MSkin.LINE, 1, 16))
	b.add_theme_stylebox_override("pressed", MSkin.sb(Color("2a1a10"), MSkin.GOLD, 1, 16))
	worlds_is_first_done = true
	b.pressed.connect(_open.bind(m))
	var hb := HBoxContainer.new()
	hb.set_anchors_preset(Control.PRESET_FULL_RECT)
	hb.offset_left = 12
	hb.offset_right = -10
	hb.offset_top = 8
	hb.offset_bottom = -8
	hb.add_theme_constant_override("separation", 12)
	hb.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b.add_child(hb)
	var dot := MSkin.planet_dot(52)
	dot.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	hb.add_child(dot)
	var info := VBoxContainer.new()
	info.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	info.alignment = BoxContainer.ALIGNMENT_CENTER
	info.add_theme_constant_override("separation", 4)
	info.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hb.add_child(info)
	var nm := MSkin.lbl(str(m.name), 17, MSkin.TXT, true)
	nm.clip_text = true
	nm.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	info.add_child(nm)
	var chips := HBoxContainer.new()
	chips.add_theme_constant_override("separation", 6)
	chips.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var mode := str(m.get("mode", "planet"))
	chips.add_child(MSkin.chip(Worlds.MODES.get(mode, "Планета") + ((" %d×%d" % [int(m.size), int(m.size)]) if mode == "colony" else "")))
	info.add_child(chips)
	info.add_child(MSkin.lbl("Играли %s · %s" % [Worlds.fmt_played(int(m.get("played", 0))), Worlds.fmt_when(int(m.get("updated", 0)))], 12, MSkin.DIM))
	var more := MSkin.btn("⋯", false, 40, 18)
	more.custom_minimum_size = Vector2(40, 40)
	more.size_flags_horizontal = Control.SIZE_SHRINK_END
	more.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	more.pressed.connect(_more.bind(m))
	hb.add_child(more)
	return b

var worlds_is_first_done := false

func _open(m: Dictionary) -> void:
	if str(m.get("mode", "planet")) == "colony" and not COLONIES_READY:
		say("Режим «Колонии» ещё не готов.")
		return
	G.world = m
	_go()

# ---------------------------------------------------------------- всплывающие окна
func _modal(title: String, body: Control, buttons: Array) -> void:
	_close_modal()
	modal = Control.new()
	modal.set_anchors_preset(Control.PRESET_FULL_RECT)
	modal.z_index = 40
	root.add_child(modal)
	var dim := ColorRect.new()
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	dim.color = Color(0, 0, 0, .66)
	modal.add_child(dim)
	var cc := CenterContainer.new()
	cc.set_anchors_preset(Control.PRESET_FULL_RECT)
	cc.mouse_filter = Control.MOUSE_FILTER_IGNORE
	modal.add_child(cc)
	var p := PanelContainer.new()
	p.custom_minimum_size = Vector2(minf(vp.x - 40, 420), 0)
	p.add_theme_stylebox_override("panel", MSkin.sb(MSkin.BG, MSkin.GOLD, 1, 18, [18, 16, 18, 16]))
	cc.add_child(p)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 12)
	p.add_child(v)
	v.add_child(MSkin.lbl(title, 18, MSkin.TXT, true, true))
	if body:
		v.add_child(body)
	for row in buttons:
		var hb := HBoxContainer.new()
		hb.add_theme_constant_override("separation", 8)
		for bd in row:
			var bt := MSkin.btn(bd[0], bd.size() > 2 and bd[2])
			bt.pressed.connect(bd[1])
			hb.add_child(bt)
		v.add_child(hb)

func _close_modal() -> void:
	if modal:
		modal.queue_free()
		modal = null

func _more(m: Dictionary) -> void:
	_modal(str(m.name), null, [
		[["Переименовать", func(): _rename(m)]],
		[["Экспорт в файл", func(): _export(m)]],
		[["Удалить", func(): _ask_delete(m)]],
		[["Закрыть", _close_modal]]])

func _rename(m: Dictionary) -> void:
	var e := MSkin.edit("Название мира", str(m.name))
	e.max_length = 40
	_modal("Переименовать", e, [[["Отмена", _close_modal], ["Сохранить", func():
		var nm := e.text.strip_edges()
		if nm != "":
			m["name"] = nm
			Worlds.save_meta(m)
		_close_modal()
		show_list(), true]]])

func _ask_delete(m: Dictionary) -> void:
	_modal("Удалить мир «%s»?" % m.name, MSkin.lbl("Все сохранения этого мира на устройстве будут стёрты. Облачная копия, если есть, останется.", 13, MSkin.DIM, false, true), [[["Отмена", _close_modal], ["Удалить", func():
		Worlds.remove(str(m.id))
		_close_modal()
		show_list(), true]]])

func _export(m: Dictionary) -> void:
	_close_modal()
	var txt := Worlds.export_text(str(m.id))
	var fname := str(m.name).validate_filename() + ".marsworld"
	picker.save_text(fname, txt, func(ok: bool, where: String):
		say(("Мир сохранён: " + where.get_file()) if ok else "Экспорт отменён или не удался."))

func _import() -> void:
	picker.open_text(func(t: String):
		if t == "":
			say("Файл не выбран или не читается.")
			return
		var id := Worlds.import_text(t)
		if id == "":
			say("Это не файл мира Марса.")
			return
		say("Мир добавлен.")
		show_list())

# ---------------------------------------------------------------- новый мир
func show_new() -> void:
	screen = "new"
	_clear()
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	page.add_child(v)
	var head := HBoxContainer.new()
	head.add_theme_constant_override("separation", 10)
	var back := MSkin.btn("‹", false, 42, 20)
	back.custom_minimum_size = Vector2(46, 42)
	back.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	back.pressed.connect(show_list)
	head.add_child(back)
	head.add_child(MSkin.lbl("Новый мир", 24, MSkin.TXT, true))
	v.add_child(head)
	var sc := ScrollContainer.new()
	sc.size_flags_vertical = Control.SIZE_EXPAND_FILL
	sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	sc.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_SHOW_NEVER
	sc.scroll_deadzone = 12
	v.add_child(sc)
	var f := VBoxContainer.new()
	f.add_theme_constant_override("separation", 8)
	f.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	sc.add_child(f)
	f.add_child(MSkin.lbl("Название", 12, MSkin.DIM))
	var n := Worlds.list().size() + 1
	nw_name = MSkin.edit("Название мира", "Красная долина" if n == 1 else "Красная долина %d" % n)
	nw_name.max_length = 40
	f.add_child(nw_name)
	f.add_child(MSkin.lbl("Режим игры", 12, MSkin.DIM))
	var mb := HBoxContainer.new()
	mb.add_theme_constant_override("separation", 8)
	var b1 := MSkin.btn("Планета")
	var b2 := MSkin.btn("Колонии")
	mb.add_child(b1)
	mb.add_child(b2)
	f.add_child(mb)
	var mode_note := MSkin.lbl("", 12, MSkin.DIM, false, true)
	f.add_child(mode_note)
	var colony_box := VBoxContainer.new()
	colony_box.add_theme_constant_override("separation", 8)
	f.add_child(colony_box)
	colony_box.add_child(MSkin.lbl("Размер планеты", 12, MSkin.DIM))
	var sb_row := HBoxContainer.new()
	sb_row.add_theme_constant_override("separation", 8)
	var size_btns := []
	for s in [3, 5, 8]:
		var bb := MSkin.btn("%d×%d" % [s, s])
		bb.pressed.connect(func():
			nw_size = s
			_paint.call())
		sb_row.add_child(bb)
		size_btns.append(bb)
	colony_box.add_child(sb_row)
	var size_note := MSkin.lbl("", 12, MSkin.DIM)
	colony_box.add_child(size_note)
	colony_box.add_child(MSkin.lbl("Зерно рельефа", 12, MSkin.DIM))
	var sr := HBoxContainer.new()
	sr.add_theme_constant_override("separation", 8)
	nw_seed = MSkin.edit("Число", str(randi() % 90000000 + 10000000))
	nw_seed.virtual_keyboard_type = LineEdit.KEYBOARD_TYPE_NUMBER
	nw_seed.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	sr.add_child(nw_seed)
	var dice := MSkin.btn("🎲", false, 48, 18)
	dice.custom_minimum_size = Vector2(56, 48)
	dice.size_flags_horizontal = Control.SIZE_SHRINK_END
	dice.pressed.connect(func(): nw_seed.text = str(randi() % 90000000 + 10000000))
	sr.add_child(dice)
	colony_box.add_child(sr)
	colony_box.add_child(MSkin.lbl("Одно зерно даёт одну и ту же планету.", 12, MSkin.DIM))
	_paint = func():
		var col := nw_mode == "colony"
		colony_box.visible = col
		mode_note.text = ("Колонии: большая планета, на ней участки по 500×500 клеток. Каждый участок открывается в изометрии. Открывать можно только соседние с уже занятыми." if col
			else "Планета: одна небольшая планета целиком, как раньше.")
		_style_sel(b1, nw_mode == "planet")
		_style_sel(b2, col)
		for i in size_btns.size():
			_style_sel(size_btns[i], [3, 5, 8][i] == nw_size)
		var s := nw_size
		size_note.text = "%d участков · %s млн клеток" % [6 * s * s, ("%.1f" % (6 * s * s * .25)).replace(".", ",")]
	b1.pressed.connect(func():
		nw_mode = "planet"
		_paint.call())
	b2.pressed.connect(func():
		nw_mode = "colony"
		_paint.call())
	nw_mode = "planet"
	_paint.call()
	var foot := HBoxContainer.new()
	foot.add_theme_constant_override("separation", 10)
	var bc := MSkin.btn("Отмена", false, 50)
	bc.size_flags_stretch_ratio = .8
	bc.pressed.connect(show_list)
	foot.add_child(bc)
	var bo := MSkin.btn("Создать и играть", true, 50, 15)
	bo.size_flags_stretch_ratio = 1.2
	bo.pressed.connect(_create)
	foot.add_child(bo)
	v.add_child(foot)

var _paint: Callable

func _style_sel(b: Button, on: bool) -> void:
	var bg := MSkin.GOLD if on else MSkin.CARD
	var bd := MSkin.GOLD if on else MSkin.LINE
	b.add_theme_stylebox_override("normal", MSkin.sb(bg, bd, 1, 12))
	b.add_theme_stylebox_override("hover", MSkin.sb(bg, bd, 1, 12))
	for c in ["font_color", "font_hover_color", "font_pressed_color"]:
		b.add_theme_color_override(c, MSkin.INK if on else MSkin.TXT)

func _create() -> void:
	var sd := int(nw_seed.text) if nw_seed.text.is_valid_int() else 0
	var m := Worlds.create(nw_name.text, nw_mode, nw_size, sd)
	if nw_mode == "planet":
		m["size"] = 0
		Worlds.save_meta(m)
	_open(m)

# ---------------------------------------------------------------- тест-раннер (--shot --menu)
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

# помощники для тестов
func dbg_mk(nm: String, mode: String, sz: int) -> void:
	Worlds.create(nm, mode, sz)

func dbg_more() -> void:
	_more(Worlds.list()[0])

func dbg_rt() -> String:
	var id := str(Worlds.list()[0].id)
	var t := Worlds.export_text(id)
	var n := Worlds.import_text(t)
	var n2 := Worlds.import_text("не json")
	return "len=%d new=%s bad=%s total=%d" % [t.length(), n, n2, Worlds.list().size()]
