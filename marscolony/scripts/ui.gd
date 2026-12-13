extends CanvasLayer
class_name UI
signal home_pressed
signal grid_pressed
signal zoom_in
signal zoom_out
signal pick_type(kind: String)
signal ok_pressed
signal rot_pressed
signal no_pressed
signal menu_opened
signal settings_pressed
signal settings_changed
signal worlds_pressed
signal back_pressed


const GOLD := Color("f0b845")
const GOLD2 := Color("ffd27a")
const INK := Color("1a1006")
const TXT := Color("f2e3d6")
const DIM := Color("b9a595")
const LINE := Color("5a3425")
const PANEL := Color(20 / 255.0, 12 / 255.0, 8 / 255.0, .88)
const CARD := Color("1c130f")
const GLASS := Color(14 / 255.0, 10 / 255.0, 8 / 255.0, .66)
const GLASS_LINE := Color(1, 1, 1, .26)
# [category, title, icon]
const CATS := [["store", "Хранение", "sklad"], ["prod", "Производство", "cond"], ["home", "Жильё", "shelter"], ["food", "Еда", "farm"], ["road", "Дороги", "road"]]

var main
var font: Font
var bold: Font
var u := 1.0
var ctl: Control
var res_row: HBoxContainer
var res_vals := {}
var life_bar: LifeBar
var pop_txt: Label
var hint: Label
var cross: Control
var scrim: Control
var side: Control
var gear: Button
var back_btn: Button
var fan: Control
var card: PanelContainer
var c_name: Label
var c_info: Label
var c_hint: Label
var fab: Button
var panel: PanelContainer
var p_title: Label
var p_desc: Label
var p_ok: Button
var p_rot: Button
var p_no: Button
var fps_label: Label
var menu_open := false
var open_cat := ""
var sel_k := ""
var last_types := {}
var last_order := []
var last_ore := 0.0
var settings: SettingsUI = null
var saves: SavesUI = null
var cloud: Cloud = null
var pill: PanelContainer
var pill_txt: Label
var pill_btn: Button
var upd_dim: ColorRect
var upd_sheet: PanelContainer
var u_title: Label
var u_cur: Label
var u_notes: Label
var u_info: Label
var upd_dismissed := false

func sb(bg: Color, border: Color = Color(0, 0, 0, 0), bw: int = 0, r: int = 12, m: Array = [0, 0, 0, 0]) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = bg
	s.border_color = border
	s.set_border_width_all(bw)
	s.set_corner_radius_all(r)
	s.content_margin_left = m[0]
	s.content_margin_top = m[1]
	s.content_margin_right = m[2]
	s.content_margin_bottom = m[3]
	return s

func lbl(t: String, size: int, col: Color, b: bool = false) -> Label:
	var l := Label.new()
	l.text = t
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	if b:
		l.add_theme_font_override("font", bold)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l

func icon(n: String) -> Texture2D:
	return load("res://icons/%s.svg" % n)

func btn(text: String = "", h: int = 48) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(0, h)
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_stylebox_override("normal", sb(CARD, LINE, 1, 12))
	b.add_theme_stylebox_override("hover", sb(CARD, LINE, 1, 12))
	b.add_theme_stylebox_override("pressed", sb(Color("2a1a10"), GOLD, 1, 12))
	b.add_theme_stylebox_override("disabled", sb(Color("3a4a36"), Color(0, 0, 0, 0), 0, 12))
	b.add_theme_color_override("font_color", TXT)
	b.add_theme_color_override("font_hover_color", TXT)
	b.add_theme_color_override("font_pressed_color", TXT)
	b.add_theme_font_size_override("font_size", 15)
	return b

func shadow(l: Label) -> Label:
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, .8))
	l.add_theme_constant_override("outline_size", 4)
	return l

func setup(m) -> void:
	main = m
	layer = 1
	font = load("res://fonts/Roboto-Regular.ttf")
	bold = load("res://fonts/Roboto-Bold.ttf")
	var theme := Theme.new()
	theme.default_font = font
	theme.default_font_size = 14
	ctl = Control.new()
	ctl.set_anchors_preset(Control.PRESET_FULL_RECT)
	ctl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ctl.theme = theme
	add_child(ctl)
	_build_hud()
	_build_hint()
	_build_cross()
	_build_scrim()
	_build_side()
	_build_fab()
	_build_panel()
	_build_fps()
	_build_update()
	settings = SettingsUI.new()
	settings.in_game = true
	ctl.add_child(settings)
	settings.setup()
	settings.changed.connect(func(): emit_signal("settings_changed"))
	saves = SavesUI.new()
	ctl.add_child(saves)
	saves.setup(main)
	saves.to_worlds.connect(func(): worlds_pressed.emit())
	settings.saves_pressed.connect(func():
		settings.close()
		saves.open())
	settings.worlds_pressed.connect(func():
		settings.close()
		worlds_pressed.emit())
	relayout()

# ---------------------------------------------------------------- round glass buttons
func _cs(bg: Color, border: Color, d: float, m: int) -> StyleBoxFlat:
	return sb(bg, border, 1, int(d / 2.0), [m, m, m, m])

func _circ(ic: String, d: float, bg: Color, border: Color, icol: Color, ipx: float) -> Button:
	var b := Button.new()
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(d, d)
	b.size = Vector2(d, d)
	b.icon = icon(ic)
	b.expand_icon = true
	b.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	b.add_theme_constant_override("icon_max_width", int(ipx))
	var m := int((d - ipx) / 2.0)
	for s in ["normal", "hover", "focus"]:
		b.add_theme_stylebox_override(s, _cs(bg, border, d, m))
	b.add_theme_stylebox_override("pressed", _cs(bg.lightened(.22), Color.WHITE, d, m))
	for s in ["icon_normal_color", "icon_hover_color", "icon_pressed_color", "icon_hover_pressed_color", "icon_focus_color"]:
		b.add_theme_color_override(s, icol)
	return b

# ---------------------------------------------------------------- HUD: one thin line on top
func _build_hud() -> void:
	res_row = HBoxContainer.new()
	res_row.add_theme_constant_override("separation", 16)
	res_row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ctl.add_child(res_row)
	for e in [["r_rock", "rock"], ["r_ore", "ore"], ["r_water", "water"], ["r_food", "food"], ["r_o2", "ox"]]:
		var h := HBoxContainer.new()
		h.add_theme_constant_override("separation", 5)
		h.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var t := TextureRect.new()
		t.texture = icon(e[0])
		t.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		t.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		t.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		t.mouse_filter = Control.MOUSE_FILTER_IGNORE
		t.self_modulate = Color(1, 1, 1, .95)
		h.add_child(t)
		var v := shadow(lbl("0", 15, Color.WHITE, true))
		h.add_child(v)
		res_row.add_child(h)
		res_vals[e[1]] = [v, t]
	life_bar = LifeBar.new()
	life_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ctl.add_child(life_bar)
	pop_txt = shadow(lbl("", 10, Color(1, 1, 1, .9)))
	pop_txt.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	ctl.add_child(pop_txt)
	gear = _circ("gear", 34, GLASS, GLASS_LINE, Color.WHITE, 18)
	gear.pressed.connect(func(): _close_menu(); settings.open())
	ctl.add_child(gear)
	back_btn = Button.new()
	back_btn.text = "‹  К планете"
	back_btn.focus_mode = Control.FOCUS_NONE
	back_btn.visible = false
	back_btn.pressed.connect(func(): back_pressed.emit())
	ctl.add_child(back_btn)

func show_back(on: bool) -> void:
	back_btn.visible = on
	relayout()

func set_hud(rock: float, ore: float, water: float, food: float, ox: float, pop: int, life: float) -> void:
	var changed := false
	var vals := {"rock": rock, "ore": ore, "water": water, "food": food, "ox": ox}
	for k in vals:
		var l: Label = res_vals[k][0]
		var s := G.fmt(vals[k])
		if l.text != s:
			l.text = s
			changed = true
	var pt := "КОЛОНИСТЫ: %d · УРОВЕНЬ ЖИЗНИ: %d%%" % [pop, roundi(life * 100)]
	if pop_txt.text != pt:
		pop_txt.text = pt
	if absf(life_bar.v - life) > .001:
		life_bar.v = life
		life_bar.queue_redraw()
	if changed:
		_place_row()

func _place_row() -> void:
	var vp := get_viewport().get_visible_rect().size
	res_row.reset_size()
	var w := res_row.size.x
	var x := minf((vp.x - w) / 2.0, gear.position.x - 8.0 * u - w)
	res_row.position = Vector2(maxf(x, 6.0 * u), 14.0 * u)

func _build_hint() -> void:
	hint = shadow(lbl("Тяните — вращать планету · щипок — масштаб", 13, Color("e8d8ca")))
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	ctl.add_child(hint)

func hide_hint() -> void:
	hint.visible = false

func _build_cross() -> void:
	cross = CrossHair.new()
	cross.visible = false
	cross.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ctl.add_child(cross)

func _build_fps() -> void:
	fps_label = lbl("", 12, Color("9fd68a"))
	fps_label.visible = false
	ctl.add_child(fps_label)

func set_fps(f: float) -> void:
	fps_label.visible = G.cfg.fps
	fps_label.text = "FPS %d" % int(f)


# ---------------------------------------------------------------- update pill + sheet
func _gbtn(t: String, primary: bool) -> Button:
	var b := Button.new()
	b.text = t
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_override("font", bold)
	var bg := GOLD if primary else CARD
	var bd := GOLD if primary else LINE
	b.add_theme_stylebox_override("normal", sb(bg, bd, 1, 12))
	b.add_theme_stylebox_override("hover", sb(bg, bd, 1, 12))
	b.add_theme_stylebox_override("pressed", sb(bg.lightened(.15), GOLD, 1, 12))
	for c in ["font_color", "font_hover_color", "font_pressed_color"]:
		b.add_theme_color_override(c, Color("1a0f06") if primary else TXT)
	return b

func _build_update() -> void:
	pill = PanelContainer.new()
	pill.visible = false
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 10)
	h.mouse_filter = Control.MOUSE_FILTER_IGNORE
	pill.add_child(h)
	var dot := lbl("●", 12, GOLD)
	dot.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	h.add_child(dot)
	pill_txt = lbl("", 13, TXT)
	pill_txt.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	h.add_child(pill_txt)
	pill_btn = _gbtn("Подробнее", true)
	pill_btn.pressed.connect(_open_sheet)
	h.add_child(pill_btn)
	ctl.add_child(pill)
	upd_dim = ColorRect.new()
	upd_dim.color = Color(0, 0, 0, .55)
	upd_dim.visible = false
	upd_dim.mouse_filter = Control.MOUSE_FILTER_STOP
	ctl.add_child(upd_dim)
	upd_sheet = PanelContainer.new()
	upd_sheet.visible = false
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	upd_sheet.add_child(v)
	var hh := HBoxContainer.new()
	u_title = lbl("", 19, Color.WHITE, true)
	u_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	hh.add_child(u_title)
	u_cur = lbl("", 12, DIM)
	hh.add_child(u_cur)
	v.add_child(hh)
	u_notes = lbl("", 13, Color("d8c6b8"))
	u_notes.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	u_notes.custom_minimum_size = Vector2(10, 0)
	v.add_child(u_notes)
	u_info = lbl("", 11, DIM)
	u_info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	u_info.custom_minimum_size = Vector2(10, 0)
	v.add_child(u_info)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	var later := _gbtn("Позже", false)
	later.custom_minimum_size = Vector2(0, 48)
	later.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	later.pressed.connect(func():
		upd_dismissed = true
		_close_sheet()
		pill.visible = false
		relayout())
	var dl := _gbtn("Скачать", true)
	dl.custom_minimum_size = Vector2(0, 48)
	dl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	dl.size_flags_stretch_ratio = 1.6
	dl.pressed.connect(func():
		if cloud != null:
			cloud.open_update())
	row.add_child(later)
	row.add_child(dl)
	v.add_child(row)
	ctl.add_child(upd_sheet)

func bind_cloud(c: Cloud) -> void:
	cloud = c
	settings.bind_cloud(c)
	cloud.update_found.connect(func(_i): _show_pill())
	if not cloud.update_info.is_empty():
		_show_pill()

func _show_pill() -> void:
	if upd_dismissed or cloud == null or cloud.update_info.is_empty():
		return
	pill_txt.text = "Доступна версия " + str(cloud.update_info.version)
	pill.visible = true
	relayout()

func _open_sheet() -> void:
	if cloud == null or cloud.update_info.is_empty():
		return
	var i: Dictionary = cloud.update_info
	u_title.text = "Новая версия " + str(i.version)
	u_cur.text = "у вас " + G.VERSION
	u_notes.text = "Что нового:\n" + str(i.notes) if str(i.notes) != "" else ""
	u_notes.visible = str(i.notes) != ""
	var sz := ""
	if int(i.get("size", 0)) > 0:
		sz = " (около %d МБ)" % ceili(int(i.size) / 1048576.0)
	var where := "в облаке и на устройстве" if cloud.signed_in() else "на устройстве"
	u_info.text = "Файл скачается через браузер%s. Колония сохранена %s, после установки всё останется на месте." % [sz, where]
	_close_menu()
	upd_dim.visible = true
	upd_sheet.visible = true
	relayout()

func _place_sheet() -> void:
	var vp := get_viewport().get_visible_rect().size
	var sw := vp.x if G.portrait else minf(vp.x, 560.0)
	upd_sheet.modulate.a = 0.0
	upd_sheet.custom_minimum_size = Vector2(sw, 0)
	upd_sheet.size = Vector2(sw, 10)
	await get_tree().process_frame
	upd_sheet.size = Vector2(sw, upd_sheet.get_combined_minimum_size().y)
	upd_sheet.position = Vector2((vp.x - sw) / 2.0, vp.y - upd_sheet.size.y)
	upd_sheet.modulate.a = 1.0

func _close_sheet() -> void:
	upd_dim.visible = false
	upd_sheet.visible = false

# ---------------------------------------------------------------- left side buttons
func _build_side() -> void:
	side = Control.new()
	side.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ctl.add_child(side)
	for e in [["home", "home_pressed"], ["grid", "grid_pressed"], ["zin", "zoom_in"], ["zout", "zoom_out"]]:
		var b := _circ(e[0], 42, GLASS, GLASS_LINE, Color.WHITE, 20)
		b.pressed.connect(func(): emit_signal(e[1]))
		side.add_child(b)

func _build_scrim() -> void:
	scrim = Control.new()
	scrim.visible = false
	scrim.mouse_filter = Control.MOUSE_FILTER_STOP
	scrim.gui_input.connect(func(e: InputEvent):
		if e is InputEventMouseButton and e.pressed:
			_close_menu())
	ctl.add_child(scrim)

# ---------------------------------------------------------------- build button + radial fan
func _fab_center() -> Vector2:
	var vp := get_viewport().get_visible_rect().size
	var safe_b := 0.0 if not OS.has_feature("android") else 12.0
	return Vector2(vp.x - 60.0 * u, vp.y - 74.0 * u - safe_b)

func _build_fab() -> void:
	fan = Control.new()
	fan.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ctl.add_child(fan)
	card = PanelContainer.new()
	card.visible = false
	card.mouse_filter = Control.MOUSE_FILTER_STOP
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 1)
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	card.add_child(v)
	c_name = lbl("", 14, Color.WHITE, true)
	c_info = lbl("", 11, GOLD2)
	c_hint = lbl("", 10, Color(1, 1, 1, .6))
	v.add_child(c_name)
	v.add_child(c_info)
	v.add_child(c_hint)
	card.gui_input.connect(func(e: InputEvent):
		if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT and sel_k != "":
			_pick(sel_k))
	ctl.add_child(card)
	fab = Button.new()
	fab.focus_mode = Control.FOCUS_NONE
	fab.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	fab.expand_icon = true
	fab.pressed.connect(_toggle_menu)
	ctl.add_child(fab)
	_fab_style()

func _fab_style() -> void:
	var d := 68.0 * u
	var ip := 32.0 * u
	var m := int((d - ip) / 2.0)
	var s := _cs(GOLD2, Color(0, 0, 0, 0), d, m)
	s.shadow_color = Color(1, .82, .48, .28)
	s.shadow_size = int(6 * u)
	var sp := _cs(Color("e8b95c"), Color(0, 0, 0, 0), d, m)
	sp.shadow_color = s.shadow_color
	sp.shadow_size = s.shadow_size
	for n in ["normal", "hover", "focus"]:
		fab.add_theme_stylebox_override(n, s)
	fab.add_theme_stylebox_override("pressed", sp)
	for n in ["icon_normal_color", "icon_hover_color", "icon_pressed_color", "icon_hover_pressed_color", "icon_focus_color"]:
		fab.add_theme_color_override(n, INK)
	fab.add_theme_constant_override("icon_max_width", int(ip))
	fab.icon = icon("close" if menu_open else "build")
	fab.size = Vector2(d, d)
	fab.custom_minimum_size = Vector2(d, d)
	fab.position = _fab_center() - fab.size / 2.0

func _toggle_menu() -> void:
	if menu_open:
		_close_menu()
	else:
		menu_open = true
		open_cat = ""
		sel_k = ""
		scrim.visible = true
		emit_signal("menu_opened")
		_refresh(true, false)

func _close_menu() -> void:
	if fan == null:
		return
	menu_open = false
	open_cat = ""
	sel_k = ""
	scrim.visible = false
	_refresh(false, false)

func render_menu(types: Dictionary, order: Array, ore: float) -> void:
	last_types = types
	last_order = order
	last_ore = ore
	if menu_open:
		_refresh(false, false)

func _put(b: Button, p: Vector2, o: Vector2, anim: bool, delay: float) -> void:
	b.position = p - b.size / 2.0
	fan.add_child(b)
	if anim:
		var tgt := b.position
		b.position = o - b.size / 2.0
		b.modulate.a = 0.0
		var tw := create_tween().set_parallel(true)
		tw.tween_property(b, "position", tgt, .2).set_delay(delay).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		tw.tween_property(b, "modulate:a", 1.0, .12).set_delay(delay)

func _refresh(anim1: bool, anim2: bool) -> void:
	for c in fan.get_children():
		fan.remove_child(c)
		c.queue_free()
	_fab_style()
	if not menu_open:
		card.visible = false
		return
	var o := _fab_center()
	var r1 := 146.0 * u
	var r2 := 246.0 * u
	var ca := 270.0
	for i in CATS.size():
		var a := deg_to_rad(184.0 + i * 21.5)
		var on: bool = CATS[i][0] == open_cat
		if on:
			ca = 184.0 + i * 21.5
		var b := _circ(CATS[i][2], 46.0 * u, GOLD2 if on else GLASS, Color.WHITE if on else GLASS_LINE, INK if on else Color.WHITE, 22.0 * u)
		b.pressed.connect(_on_cat.bind(CATS[i][0]))
		_put(b, o + Vector2(cos(a), sin(a)) * r1, o, anim1, i * .025)
	if open_cat != "":
		var keys := []
		for k in last_order:
			if last_types[k].cat == open_cat:
				keys.append(k)
		var step := 14.5
		var span := (keys.size() - 1) * step
		var start := clampf(ca - span / 2.0, 182.0, maxf(182.0, 272.0 - span))
		for j in keys.size():
			var k: String = keys[j]
			var a2 := deg_to_rad(start + j * step)
			var on2: bool = k == sel_k
			var b2 := _circ(last_types[k].icon, 50.0 * u, GOLD2 if on2 else GLASS, Color.WHITE if on2 else GLASS_LINE, INK if on2 else Color.WHITE, 26.0 * u)
			b2.pressed.connect(_on_item.bind(k))
			_put(b2, o + Vector2(cos(a2), sin(a2)) * r2, o, anim2, j * .03)
	_update_card(o, r2 if open_cat != "" else r1)

func _on_cat(k: String) -> void:
	open_cat = "" if open_cat == k else k
	sel_k = ""
	_refresh(false, true)

func _on_item(k: String) -> void:
	if sel_k == k:
		_pick(k)
	else:
		sel_k = k
		_refresh(false, false)

func _pick(k: String) -> void:
	_close_menu()
	emit_signal("pick_type", k)

func _update_card(o: Vector2, r: float) -> void:
	if open_cat == "":
		card.visible = false
		return
	if sel_k != "" and last_types.has(sel_k):
		var t: Dictionary = last_types[sel_k]
		var lack: bool = t.cost > last_ore
		c_name.text = t.name
		var cost_txt := ("%s руды" % G.fmt_full(t.cost)) if t.cost > 0 else "бесплатно"
		c_info.text = "%s · %d×%d · %s" % [cost_txt, t.w, t.h, t.desc]
		c_info.add_theme_color_override("font_color", Color("ff8a70") if lack else GOLD2)
		c_hint.text = "Нажмите ещё раз, чтобы выбрать"
		c_hint.visible = true
	else:
		for c in CATS:
			if c[0] == open_cat:
				c_name.text = c[1]
		c_info.text = "Выберите здание"
		c_info.add_theme_color_override("font_color", GOLD2)
		c_hint.visible = false
	var m := int(10.0 * u)
	card.add_theme_stylebox_override("panel", sb(GLASS, GLASS_LINE, 1, int(14.0 * u), [m + 2, m - 2, m + 2, m - 2]))
	c_name.add_theme_font_size_override("font_size", int(14.0 * u))
	c_info.add_theme_font_size_override("font_size", int(11.5 * u))
	c_hint.add_theme_font_size_override("font_size", int(10.0 * u))
	card.reset_size()
	var vp := get_viewport().get_visible_rect().size
	var sz := card.get_combined_minimum_size()
	card.size = sz
	card.position = Vector2(vp.x - 12.0 * u - sz.x, o.y - r - 28.0 * u - sz.y - 10.0 * u)
	card.visible = true

func _build_panel() -> void:
	panel = PanelContainer.new()
	panel.visible = false
	var ps := sb(Color(14 / 255.0, 9 / 255.0, 7 / 255.0, .96), Color("7bc95a"), 0, 0, [16, 14, 16, 18])
	ps.border_width_top = 1
	panel.add_theme_stylebox_override("panel", ps)
	ctl.add_child(panel)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	panel.add_child(v)
	p_title = lbl("", 20, TXT, true)
	v.add_child(p_title)
	p_desc = lbl("", 13, Color("c9b5a6"))
	p_desc.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	p_desc.custom_minimum_size = Vector2(10, 0)
	v.add_child(p_desc)
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 8)
	v.add_child(h)
	p_ok = btn("Построить", 48)
	p_ok.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	p_ok.add_theme_stylebox_override("normal", sb(Color("7bc95a"), Color(0, 0, 0, 0), 0, 12))
	p_ok.add_theme_stylebox_override("hover", sb(Color("7bc95a"), Color(0, 0, 0, 0), 0, 12))
	p_ok.add_theme_stylebox_override("pressed", sb(Color("62a747"), Color(0, 0, 0, 0), 0, 12))
	p_ok.add_theme_stylebox_override("disabled", sb(Color("3a4a36"), Color(0, 0, 0, 0), 0, 12))
	for s in ["font_color", "font_hover_color", "font_pressed_color"]:
		p_ok.add_theme_color_override(s, Color("0c1a08"))
	p_ok.add_theme_color_override("font_disabled_color", Color("8a9a86"))
	p_ok.add_theme_font_override("font", bold)
	p_ok.pressed.connect(func(): emit_signal("ok_pressed"))
	h.add_child(p_ok)
	p_rot = btn("↻", 48)
	p_rot.custom_minimum_size = Vector2(56, 48)
	p_rot.add_theme_font_size_override("font_size", 20)
	p_rot.pressed.connect(func(): emit_signal("rot_pressed"))
	h.add_child(p_rot)
	p_no = btn("Отмена", 48)
	p_no.custom_minimum_size = Vector2(96, 48)
	p_no.pressed.connect(func(): emit_signal("no_pressed"))
	h.add_child(p_no)

func enter_build_ui(title: String, show_rot: bool, no_text: String) -> void:
	_close_menu()
	fab.visible = false
	side.visible = false
	gear.visible = false
	panel.visible = true
	cross.visible = true
	p_title.text = title
	p_rot.visible = show_rot
	p_rot.text = "↻"
	p_no.text = no_text

func exit_build_ui() -> void:
	if panel == null:
		return
	panel.visible = false
	cross.visible = false
	fab.visible = true
	side.visible = true
	gear.visible = true

func set_panel(desc: String, ok_text: String, ok_enabled: bool, show_rot: bool, rot_text: String) -> void:
	if p_desc.text != desc:
		p_desc.text = desc
	if p_ok.text != ok_text:
		p_ok.text = ok_text
	p_ok.disabled = not ok_enabled
	p_rot.visible = show_rot
	if rot_text != "":
		p_rot.text = rot_text
	(cross as CrossHair).bad = not ok_enabled
	cross.queue_redraw()


# ---------------------------------------------------------------- layout & input blocking
func relayout() -> void:
	if ctl == null:
		return
	var vp := get_viewport().get_visible_rect().size
	var portrait := G.portrait
	u = (vp.x / 390.0) if portrait else 1.1
	var safe_b := 6.0 if not OS.has_feature("android") else 18.0
	# top: one line of resources + thin life bar
	gear.position = Vector2(vp.x - 12.0 * u - gear.size.x, 12.0 * u)
	for k in res_vals:
		var t: TextureRect = res_vals[k][1]
		t.custom_minimum_size = Vector2(16.0 * u, 16.0 * u)
		(res_vals[k][0] as Label).add_theme_font_size_override("font_size", int(15.0 * u))
	res_row.add_theme_constant_override("separation", int(16.0 * u))
	_place_row()
	var bw_top := minf(vp.x - 120.0 * u, 300.0 * u)
	life_bar.size = Vector2(bw_top, 3.0 * u)
	life_bar.position = Vector2((vp.x - bw_top) / 2.0, 42.0 * u)
	life_bar.queue_redraw()
	pop_txt.add_theme_font_size_override("font_size", int(10.5 * u))
	pop_txt.position = Vector2(0, 50.0 * u)
	pop_txt.size = Vector2(vp.x, 16.0 * u)
	hint.add_theme_font_size_override("font_size", int(12.0 * u))
	hint.position = Vector2(0, ((122.0 if pill.visible else 78.0) + (38.0 if back_btn.visible else 0.0)) * u)
	back_btn.add_theme_font_size_override("font_size", int(13.0 * u))
	back_btn.add_theme_font_override("font", bold)
	for st in ["normal", "hover", "focus"]:
		back_btn.add_theme_stylebox_override(st, sb(GLASS, GLASS_LINE, 1, 999, [int(14.0 * u), int(6.0 * u), int(14.0 * u), int(6.0 * u)]))
	back_btn.add_theme_stylebox_override("pressed", sb(GLASS.lightened(.22), Color.WHITE, 1, 999, [int(14.0 * u), int(6.0 * u), int(14.0 * u), int(6.0 * u)]))
	for cn in ["font_color", "font_hover_color", "font_pressed_color"]:
		back_btn.add_theme_color_override(cn, Color.WHITE)
	back_btn.reset_size()
	back_btn.position = Vector2(12.0 * u, 70.0 * u)
	hint.size = Vector2(vp.x, 20)
	# left side buttons
	var bs := 42.0 * u
	var gap := 10.0 * u
	side.size = Vector2(bs, 4 * bs + 3 * gap)
	side.position = Vector2(12.0 * u, vp.y * (.39 if portrait else .3))
	for i in side.get_child_count():
		var b := side.get_child(i) as Button
		b.add_theme_constant_override("icon_max_width", int(20.0 * u))
		var m := int((bs - 20.0 * u) / 2.0)
		for s in ["normal", "hover", "focus"]:
			b.add_theme_stylebox_override(s, _cs(GLASS, GLASS_LINE, bs, m))
		b.add_theme_stylebox_override("pressed", _cs(GLASS.lightened(.22), Color.WHITE, bs, m))
		b.size = Vector2(bs, bs)
		b.custom_minimum_size = Vector2(bs, bs)
		b.position = Vector2(0, i * (bs + gap))
	var gd := 34.0 * u
	var gm := int((gd - 18.0 * u) / 2.0)
	gear.add_theme_constant_override("icon_max_width", int(18.0 * u))
	for s in ["normal", "hover", "focus"]:
		gear.add_theme_stylebox_override(s, _cs(GLASS, GLASS_LINE, gd, gm))
	gear.add_theme_stylebox_override("pressed", _cs(GLASS.lightened(.22), Color.WHITE, gd, gm))
	gear.size = Vector2(gd, gd)
	gear.custom_minimum_size = Vector2(gd, gd)
	gear.position = Vector2(vp.x - 12.0 * u - gd, 12.0 * u)
	scrim.position = Vector2.ZERO
	scrim.size = vp
	# update pill + sheet
	pill.add_theme_stylebox_override("panel", sb(Color(14 / 255.0, 10 / 255.0, 8 / 255.0, .86), GOLD, 1, 999, [int(14.0 * u), int(5.0 * u), int(6.0 * u), int(5.0 * u)]))
	pill_txt.add_theme_font_size_override("font_size", int(13.0 * u))
	pill_btn.add_theme_font_size_override("font_size", int(13.0 * u))
	pill_btn.custom_minimum_size = Vector2(0, 28.0 * u)
	pill_btn.add_theme_stylebox_override("normal", sb(GOLD, GOLD, 1, 999, [int(14.0 * u), 2, int(14.0 * u), 2]))
	pill_btn.add_theme_stylebox_override("hover", sb(GOLD, GOLD, 1, 999, [int(14.0 * u), 2, int(14.0 * u), 2]))
	pill_btn.add_theme_stylebox_override("pressed", sb(GOLD.lightened(.15), GOLD, 1, 999, [int(14.0 * u), 2, int(14.0 * u), 2]))
	pill.reset_size()
	var ps := pill.get_combined_minimum_size()
	pill.size = ps
	pill.position = Vector2((vp.x - ps.x) / 2.0, 70.0 * u)
	upd_dim.position = Vector2.ZERO
	upd_dim.size = vp
	upd_sheet.add_theme_stylebox_override("panel", sb(Color("140c08"), GOLD, 1, int(20.0 * u), [int(18.0 * u), int(20.0 * u), int(18.0 * u), int(22.0 * u + safe_b)]))
	u_title.add_theme_font_size_override("font_size", int(19.0 * u))
	u_cur.add_theme_font_size_override("font_size", int(12.0 * u))
	u_notes.add_theme_font_size_override("font_size", int(13.0 * u))
	u_info.add_theme_font_size_override("font_size", int(11.0 * u))
	_place_sheet()
	# fab + fan
	_refresh(false, false)
	# build panel
	var bw := vp.x if portrait else minf(vp.x, 600.0)
	panel.custom_minimum_size = Vector2(bw, 0)
	panel.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE if portrait else Control.PRESET_CENTER_BOTTOM, Control.PRESET_MODE_MINSIZE)
	panel.grow_vertical = Control.GROW_DIRECTION_BEGIN
	panel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	cross.size = Vector2(34, 34)
	cross.position = vp / 2 - Vector2(17, 17)
	fps_label.position = Vector2(10, vp.y - 24) if portrait else Vector2(10, vp.y - 26)
	if settings != null:
		settings.relayout()
	if saves != null:
		saves.relayout()

func blocks(pos: Vector2) -> bool:
	if settings != null and (settings.visible or saves.visible):
		return true
	if menu_open or upd_sheet.visible:
		return true
	for c in [side, fab, gear, panel, pill, back_btn]:
		if c.visible and c.get_global_rect().has_point(pos):
			return true
	return false

func settings_visible() -> bool:
	return settings != null and (settings.visible or saves.visible)

class LifeBar extends Control:
	var v := 0.0
	func _draw() -> void:
		draw_rect(Rect2(Vector2.ZERO, size), Color(1, 1, 1, .24))
		var w := size.x * clampf(v, 0.0, 1.0)
		draw_rect(Rect2(-1, -2, w + 2, size.y + 4), Color(1, .82, .48, .22))
		draw_rect(Rect2(0, 0, w, size.y), Color("ffd27a"))

class CrossHair extends Control:
	var bad := false
	func _draw() -> void:
		var col := Color("e0553a") if bad else Color("7bc95a")
		draw_arc(size / 2, 16, 0, TAU, 40, Color(0, 0, 0, .4), 4.0, true)
		draw_arc(size / 2, 16, 0, TAU, 40, col, 2.0, true)
		draw_circle(size / 2, 3, col)

