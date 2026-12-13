extends Control
class_name SettingsUI
# Settings screen (same look as the design mockups: quality, 3D resolution, FPS, grid, rotation speed...)
signal closed
signal changed
signal saves_pressed
signal worlds_pressed
var in_game := false

const GOLD := Color("f0b845")
const LINE := Color("5a3425")
const CARD := Color("1c130f")
const DIM := Color("b9a595")
const SEP := Color("2a1a12")

var font: Font
var bold: Font
var panel: PanelContainer
var body: Control
var scroll: ScrollContainer
var cols: Control
var seg_btns: Array = []
var sl_res: HSlider
var sl_res_val: Label
var sl_sens: HSlider
var sl_sens_val: Label
var tg := {}
var dim: ColorRect
var built_portrait := false
var cloud: Cloud = null
var acc_box: VBoxContainer
var upd_box: VBoxContainer
var acc_status: Label
var acc_err: Label
var mail_edit: LineEdit
var pass_edit: LineEdit
var upd_checked := false

func sb(bg: Color, border: Color = Color(0, 0, 0, 0), bw: int = 0, r: int = 12, m: Array = [0, 0, 0, 0]) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = bg
	s.border_color = border
	s.set_border_width_all(bw)
	s.set_corner_radius_all(r)
	s.content_margin_left = m[0]; s.content_margin_top = m[1]; s.content_margin_right = m[2]; s.content_margin_bottom = m[3]
	return s

func lbl(t: String, size: int, col: Color, b: bool = false) -> Label:
	var l := Label.new()
	l.text = t
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	if b:
		l.add_theme_font_override("font", bold)
	return l

func setup() -> void:
	font = load("res://fonts/Roboto-Regular.ttf")
	bold = load("res://fonts/Roboto-Bold.ttf")
	visible = false
	set_anchors_preset(Control.PRESET_TOP_LEFT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	dim = ColorRect.new()
	dim.color = Color(7 / 255.0, 5 / 255.0, 10 / 255.0, .72)
	add_child(dim)
	panel = PanelContainer.new()
	panel.add_theme_stylebox_override("panel", sb(Color("120b08"), GOLD, 1, 18))
	add_child(panel)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 0)
	panel.add_child(v)
	# header
	var head := MarginContainer.new()
	head.add_theme_constant_override("margin_left", 18)
	head.add_theme_constant_override("margin_right", 18)
	head.add_theme_constant_override("margin_top", 14)
	head.add_theme_constant_override("margin_bottom", 8)
	v.add_child(head)
	var hh := HBoxContainer.new()
	head.add_child(hh)
	var t := lbl("Настройки", 20, Color("f2e3d6"), true)
	t.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	hh.add_child(t)
	var x := Button.new()
	x.text = "✕"
	x.focus_mode = Control.FOCUS_NONE
	x.custom_minimum_size = Vector2(36, 36)
	x.add_theme_stylebox_override("normal", sb(CARD, LINE, 1, 10))
	x.add_theme_stylebox_override("hover", sb(CARD, LINE, 1, 10))
	x.add_theme_stylebox_override("pressed", sb(Color("2a1a10"), GOLD, 1, 10))
	x.add_theme_color_override("font_color", Color("d8c6b8"))
	x.pressed.connect(close)
	hh.add_child(x)
	# body
	scroll = ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_SHOW_NEVER
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(scroll)
	var mc := MarginContainer.new()
	mc.add_theme_constant_override("margin_left", 18)
	mc.add_theme_constant_override("margin_right", 18)
	mc.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(mc)
	cols = BoxContainer.new()
	(cols as BoxContainer).add_theme_constant_override("separation", 28)
	cols.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	mc.add_child(cols)
	# footer
	var foot := MarginContainer.new()
	foot.add_theme_constant_override("margin_left", 18)
	foot.add_theme_constant_override("margin_right", 18)
	foot.add_theme_constant_override("margin_top", 10)
	foot.add_theme_constant_override("margin_bottom", 14)
	v.add_child(foot)
	var fh := HBoxContainer.new()
	fh.add_theme_constant_override("separation", 8)
	foot.add_child(fh)
	var rs := Button.new()
	rs.text = "Сбросить"
	rs.focus_mode = Control.FOCUS_NONE
	rs.custom_minimum_size = Vector2(110, 46)
	rs.add_theme_stylebox_override("normal", sb(CARD, LINE, 1, 12))
	rs.add_theme_stylebox_override("hover", sb(CARD, LINE, 1, 12))
	rs.add_theme_stylebox_override("pressed", sb(Color("2a1a10"), GOLD, 1, 12))
	rs.add_theme_color_override("font_color", Color("d8c6b8"))
	rs.pressed.connect(_reset)
	fh.add_child(rs)
	var ok := Button.new()
	ok.text = "Готово"
	ok.focus_mode = Control.FOCUS_NONE
	ok.custom_minimum_size = Vector2(0, 46)
	ok.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	for s in ["normal", "hover"]:
		ok.add_theme_stylebox_override(s, sb(Color("7bc95a"), Color(0, 0, 0, 0), 0, 12))
	ok.add_theme_stylebox_override("pressed", sb(Color("62a747"), Color(0, 0, 0, 0), 0, 12))
	for s in ["font_color", "font_hover_color", "font_pressed_color"]:
		ok.add_theme_color_override(s, Color("0c1a08"))
	ok.add_theme_font_override("font", bold)
	ok.add_theme_font_size_override("font_size", 15)
	ok.pressed.connect(close)
	fh.add_child(ok)
	relayout()

func _section(title: String) -> Control:
	var l := lbl(title, 11, GOLD, true)
	var m := MarginContainer.new()
	m.add_theme_constant_override("margin_top", 12)
	m.add_child(l)
	return m

func _row(title: String, sub: String, ctrl: Control, stacked: bool) -> Control:
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 0)
	var m := MarginContainer.new()
	m.add_theme_constant_override("margin_top", 11)
	m.add_theme_constant_override("margin_bottom", 11)
	v.add_child(m)
	var t := VBoxContainer.new()
	t.add_theme_constant_override("separation", 1)
	t.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	t.add_child(lbl(title, 15, Color("f2e3d6"), true))
	var s := lbl(sub, 12, DIM)
	s.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	s.custom_minimum_size = Vector2(10, 0)
	t.add_child(s)
	if stacked:
		var vv := VBoxContainer.new()
		vv.add_theme_constant_override("separation", 10)
		vv.add_child(t)
		vv.add_child(ctrl)
		m.add_child(vv)
	else:
		var h := HBoxContainer.new()
		h.add_theme_constant_override("separation", 12)
		h.add_child(t)
		ctrl.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		h.add_child(ctrl)
		m.add_child(h)
	var line := ColorRect.new()
	line.color = SEP
	line.custom_minimum_size = Vector2(0, 1)
	v.add_child(line)
	return v

func _segmented(names: Array, key: String) -> Control:
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 6)
	var btns := []
	for i in names.size():
		var b := Button.new()
		b.text = names[i]
		b.focus_mode = Control.FOCUS_NONE
		b.custom_minimum_size = Vector2(0, 38)
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.add_theme_font_size_override("font_size", 13)
		b.pressed.connect(func():
			G.cfg[key] = i
			_apply_quality_preset(i)
			_refresh()
			emit_signal("changed"))
		h.add_child(b)
		btns.append(b)
	seg_btns = btns
	return h

func _slider(key: String, mn: float, mx: float, step: float) -> Array:
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 12)
	var s := HSlider.new()
	s.min_value = mn
	s.max_value = mx
	s.step = step
	s.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	s.custom_minimum_size = Vector2(0, 28)
	s.focus_mode = Control.FOCUS_NONE
	var track := sb(Color("3a2a22"), Color(0, 0, 0, 0), 0, 3)
	track.content_margin_top = 3
	track.content_margin_bottom = 3
	s.add_theme_stylebox_override("slider", track)
	s.add_theme_stylebox_override("grabber_area", sb(GOLD, Color(0, 0, 0, 0), 0, 3))
	s.add_theme_stylebox_override("grabber_area_highlight", sb(GOLD, Color(0, 0, 0, 0), 0, 3))
	var knob := _knob()
	s.add_theme_icon_override("grabber", knob)
	s.add_theme_icon_override("grabber_highlight", knob)
	s.add_theme_icon_override("grabber_disabled", knob)
	h.add_child(s)
	var v := lbl("", 14, GOLD, true)
	v.custom_minimum_size = Vector2(46, 0)
	v.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	h.add_child(v)
	s.value_changed.connect(func(x):
		G.cfg[key] = x
		_refresh()
		emit_signal("changed"))
	return [h, s, v]

func _knob() -> Texture2D:
	var sz := 40
	var img := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	for y in sz:
		for x in sz:
			var d := Vector2(x + .5 - sz / 2.0, y + .5 - sz / 2.0).length()
			var c := Color(0, 0, 0, 0)
			if d <= 19.0:
				c = GOLD if d > 14.0 else Color("f2e3d6")
				if d > 18.0:
					c.a = clampf(19.0 - d, 0.0, 1.0)
			img.set_pixel(x, y, c)
	var t := ImageTexture.create_from_image(img)
	return t

func _toggle(key: String) -> Control:
	var t := Toggle.new()
	t.on = bool(G.cfg[key])
	t.flipped.connect(func(v):
		G.cfg[key] = v
		emit_signal("changed"))
	tg[key] = t
	return t

func _build_rows() -> void:
	var left := VBoxContainer.new()
	left.add_theme_constant_override("separation", 0)
	left.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var right := VBoxContainer.new()
	right.add_theme_constant_override("separation", 0)
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	if in_game:
		left.add_child(_section("МИР"))
		var wn := lbl(str(G.world.get("name", "")), 15, Color("f2e3d6"), true)
		wn.clip_text = true
		wn.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		var wm := MarginContainer.new()
		wm.add_theme_constant_override("margin_top", 6)
		wm.add_theme_constant_override("margin_bottom", 8)
		wm.add_child(wn)
		left.add_child(wm)
		var wr := HBoxContainer.new()
		wr.add_theme_constant_override("separation", 8)
		var b1 := _abtn("Сохранения", true)
		b1.pressed.connect(func(): saves_pressed.emit())
		wr.add_child(b1)
		var b2 := _abtn("К мирам", false)
		b2.pressed.connect(func(): worlds_pressed.emit())
		wr.add_child(b2)
		left.add_child(wr)
	if cloud != null:
		_build_account(left)
	left.add_child(_section("ГРАФИКА"))
	left.add_child(_row("Качество", "Влияет на детали и сглаживание", _segmented(["Низкое", "Среднее", "Высокое"], "quality"), true))
	var r := _slider("res_scale", 0.5, 1.0, 0.05)
	sl_res = r[1]
	sl_res_val = r[2]
	left.add_child(_row("Разрешение 3D", "Ниже — быстрее на слабом устройстве", r[0], true))
	if OS.has_feature("pc"):
		left.add_child(_row("Полный экран", "Переключается и клавишей F11", _toggle("fullscreen"), false))
		left.add_child(_row("Вертикальная синхронизация", "Убирает разрывы картинки", _toggle("vsync"), false))
	var sep := right
	if G.portrait:
		sep = left
		left.add_child(_row("Показывать FPS", "Счётчик в углу экрана", _toggle("fps"), false))
	sep.add_child(_section("УПРАВЛЕНИЕ"))
	sep.add_child(_row("Сетка клеток", "Показывать, когда камера близко", _toggle("grid"), false))
	var r2 := _slider("sens", 0.5, 2.0, 0.1)
	sl_sens = r2[1]
	sl_sens_val = r2[2]
	sep.add_child(_row("Скорость вращения планеты", "Чувствительность " + ("мыши" if OS.has_feature("pc") else "пальца"), r2[0], true))
	sep.add_child(_row("Инвертировать вращение", "Планета едет против " + ("мыши" if OS.has_feature("pc") else "пальца"), _toggle("invert"), false))
	sep.add_child(_row("Авто-снижение при лагах", "Если FPS упал, разрешение уменьшится", _toggle("auto_scale"), false))
	sep.add_child(_row("Экономия батареи", "Ограничить игру 30 кадрами в секунду", _toggle("fps30"), false))
	if not G.portrait:
		sep.add_child(_row("Показывать FPS", "Счётчик в углу экрана", _toggle("fps"), false))
	cols.add_child(left)
	if not G.portrait:
		cols.add_child(right)
	_refresh()


# ---------------------------------------------------------------- account + updates
func _edit(ph: String, secret: bool) -> LineEdit:
	var e := LineEdit.new()
	e.placeholder_text = ph
	e.secret = secret
	e.custom_minimum_size = Vector2(0, 46)
	e.add_theme_font_size_override("font_size", 15)
	e.add_theme_color_override("font_color", Color("f2e3d6"))
	e.add_theme_color_override("font_placeholder_color", Color("7d6a5c"))
	e.add_theme_color_override("caret_color", GOLD)
	e.add_theme_stylebox_override("normal", sb(Color("120b08"), LINE, 1, 12, [14, 8, 14, 8]))
	e.add_theme_stylebox_override("focus", sb(Color("120b08"), GOLD, 1, 12, [14, 8, 14, 8]))
	e.context_menu_enabled = false
	return e

func _abtn(t: String, primary: bool, flex: float = 1.0) -> Button:
	var b := Button.new()
	b.text = t
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(0, 46)
	b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	b.size_flags_stretch_ratio = flex
	b.add_theme_font_size_override("font_size", 14)
	b.add_theme_font_override("font", bold)
	var bg := GOLD if primary else CARD
	var bd := GOLD if primary else LINE
	b.add_theme_stylebox_override("normal", sb(bg, bd, 1, 12))
	b.add_theme_stylebox_override("hover", sb(bg, bd, 1, 12))
	b.add_theme_stylebox_override("pressed", sb(bg.lightened(.15), GOLD, 1, 12))
	for c in ["font_color", "font_hover_color", "font_pressed_color"]:
		b.add_theme_color_override(c, Color("1a0f06") if primary else Color("f2e3d6"))
	return b

func _note(t: String) -> Label:
	var l := lbl(t, 12, DIM)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.custom_minimum_size = Vector2(10, 0)
	return l

func _status_color(t: String) -> Color:
	if t.begins_with("Нет связи") or t.begins_with("Не удалось") or t.begins_with("Войдите"):
		return Color("ff9a5a")
	if t.begins_with("Синхронизация") or t.begins_with("В облаке"):
		return DIM
	return Color("7bc95a")

func _build_account(parent: VBoxContainer) -> void:
	parent.add_child(_section("АККАУНТ"))
	acc_box = VBoxContainer.new()
	acc_box.add_theme_constant_override("separation", 10)
	parent.add_child(acc_box)
	parent.add_child(_section("ОБНОВЛЕНИЯ"))
	upd_box = VBoxContainer.new()
	upd_box.add_theme_constant_override("separation", 0)
	parent.add_child(upd_box)
	_refresh_account()
	_refresh_updates()

func _refresh_account() -> void:
	if acc_box == null or cloud == null:
		return
	for c in acc_box.get_children():
		acc_box.remove_child(c)
		c.queue_free()
	acc_status = null
	acc_err = null
	if cloud.signed_in():
		var card := PanelContainer.new()
		card.add_theme_stylebox_override("panel", sb(CARD, LINE, 1, 14, [14, 14, 14, 14]))
		var h := HBoxContainer.new()
		h.add_theme_constant_override("separation", 12)
		card.add_child(h)
		var av := Label.new()
		av.text = cloud.email.substr(0, 1).to_upper()
		av.custom_minimum_size = Vector2(40, 40)
		av.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		av.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		av.add_theme_font_size_override("font_size", 17)
		av.add_theme_font_override("font", bold)
		av.add_theme_color_override("font_color", Color("1a0f06"))
		av.add_theme_stylebox_override("normal", sb(GOLD, Color(0, 0, 0, 0), 0, 20))
		h.add_child(av)
		var v := VBoxContainer.new()
		v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		v.add_theme_constant_override("separation", 2)
		var em := lbl(cloud.email, 15, Color("f2e3d6"), true)
		em.clip_text = true
		em.custom_minimum_size = Vector2(10, 0)
		v.add_child(em)
		acc_status = lbl("", 12, Color("7bc95a"))
		acc_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		acc_status.custom_minimum_size = Vector2(10, 0)
		v.add_child(acc_status)
		h.add_child(v)
		acc_box.add_child(card)
		_on_status(cloud.status)
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 8)
		var sy := _abtn("Синхронизировать", true, 1.5)
		sy.pressed.connect(func():
			cloud.main.save_local()
			cloud.sync())
		var so := _abtn("Выйти", false)
		so.pressed.connect(func(): cloud.sign_out())
		row.add_child(sy)
		row.add_child(so)
		acc_box.add_child(row)
		acc_box.add_child(_note("Колония сохраняется сама каждые 20 секунд и при выходе из игры. Если в облаке сохранение новее, игра загрузит его."))
	else:
		acc_box.add_child(_note("Войдите, чтобы колония сохранялась в облаке и открывалась на телефоне и компьютере. Это тот же аккаунт, что на сайтах Мое_Сайты."))
		mail_edit = _edit("Почта", false)
		mail_edit.virtual_keyboard_type = LineEdit.KEYBOARD_TYPE_EMAIL_ADDRESS
		pass_edit = _edit("Пароль (от 6 символов)", true)
		acc_box.add_child(mail_edit)
		acc_box.add_child(pass_edit)
		acc_err = lbl("", 12, Color("ff9a5a"))
		acc_err.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		acc_err.custom_minimum_size = Vector2(10, 0)
		acc_box.add_child(acc_err)
		var row2 := HBoxContainer.new()
		row2.add_theme_constant_override("separation", 8)
		var b1 := _abtn("Войти", true)
		var b2 := _abtn("Регистрация", false)
		b1.pressed.connect(_do_auth.bind(false))
		b2.pressed.connect(_do_auth.bind(true))
		row2.add_child(b1)
		row2.add_child(b2)
		acc_box.add_child(row2)

func _do_auth(create: bool) -> void:
	if cloud == null or mail_edit == null:
		return
	var m := mail_edit.text
	var p := pass_edit.text
	if m.strip_edges() == "" or p == "":
		acc_err.text = "Введите почту и пароль."
		return
	acc_err.add_theme_color_override("font_color", DIM)
	acc_err.text = "Подождите…"
	var e := await cloud.sign_in(m, p, create)
	if e != "" and is_instance_valid(acc_err):
		acc_err.add_theme_color_override("font_color", Color("ff9a5a"))
		acc_err.text = e

func _on_status(t: String) -> void:
	if acc_status != null and is_instance_valid(acc_status):
		acc_status.text = "● " + t
		acc_status.add_theme_color_override("font_color", _status_color(t))

func _refresh_updates() -> void:
	if upd_box == null or cloud == null:
		return
	for c in upd_box.get_children():
		upd_box.remove_child(c)
		c.queue_free()
	var has := not cloud.update_info.is_empty()
	var sub := "Доступна версия " + str(cloud.update_info.get("version", "")) if has else ("У вас последняя версия" if upd_checked else "Проверяется при запуске игры")
	var val := lbl(G.VERSION, 15, GOLD, true)
	upd_box.add_child(_row("Версия", sub, val, false))
	var m := MarginContainer.new()
	m.add_theme_constant_override("margin_top", 10)
	var b := _abtn(("Скачать " + str(cloud.update_info.get("version", ""))) if has else "Проверить обновления", has)
	b.pressed.connect(func():
		if cloud.update_info.is_empty():
			b.text = "Проверяю…"
			var ok := await cloud.check_update()
			upd_checked = ok
			if not ok and is_instance_valid(b):
				b.text = "Нет связи, повторить"
				return
			_refresh_updates()
		else:
			cloud.open_update())
	m.add_child(b)
	upd_box.add_child(m)

func bind_cloud(c: Cloud) -> void:
	cloud = c
	cloud.auth_changed.connect(_refresh_account)
	cloud.status_changed.connect(_on_status)
	cloud.update_found.connect(func(_i): _refresh_updates())

func _refresh() -> void:
	for i in seg_btns.size():
		var on: bool = int(G.cfg.quality) == i
		var b: Button = seg_btns[i]
		for st in ["normal", "hover", "pressed"]:
			b.add_theme_stylebox_override(st, sb(GOLD if on else CARD, GOLD if on else LINE, 1, 10))
		var col := Color("1a0f06") if on else Color("d8c6b8")
		for c in ["font_color", "font_hover_color", "font_pressed_color"]:
			b.add_theme_color_override(c, col)
		b.add_theme_font_override("font", bold if on else font)
	sl_res.set_value_no_signal(G.cfg.res_scale)
	sl_res_val.text = "%d%%" % roundi(G.cfg.res_scale * 100)
	sl_sens.set_value_no_signal(G.cfg.sens)
	sl_sens_val.text = "%.1f×" % G.cfg.sens
	for k in tg:
		tg[k].on = bool(G.cfg[k])
		tg[k].queue_redraw()

func _apply_quality_preset(q: int) -> void:
	var base: float = G.default_cfg().res_scale
	G.cfg.res_scale = clampf(roundf([base * .8, base, minf(1.0, base * 1.25)][q] * 20.0) / 20.0, 0.5, 1.0) if OS.has_feature("android") else [0.6, 0.8, 1.0][q]

func _reset() -> void:
	G.reset_cfg()
	_refresh()
	emit_signal("changed")

func open() -> void:
	if cols.get_child_count() == 0 or built_portrait != G.portrait:
		for c in cols.get_children():
			c.queue_free()
			cols.remove_child(c)
		seg_btns = []
		tg = {}
		_build_rows()
		built_portrait = G.portrait
	relayout()
	_refresh()
	visible = true

func close() -> void:
	visible = false
	G.save_cfg()
	emit_signal("closed")

func relayout() -> void:
	var vp := get_viewport().get_visible_rect().size
	position = Vector2.ZERO
	size = vp
	dim.position = Vector2.ZERO
	dim.size = vp
	var portrait := G.portrait
	var w := vp.x - 24 if portrait else minf(vp.x - 60, 860.0)
	var h := minf(vp.y - 40, 760.0) if portrait else minf(vp.y - 20, 520.0)
	panel.custom_minimum_size = Vector2(w, h)
	panel.size = Vector2(w, h)
	panel.clip_contents = true
	panel.position = (vp - Vector2(w, h)) / 2

class Toggle extends Control:
	signal flipped(v: bool)
	var on := false
	func _init() -> void:
		custom_minimum_size = Vector2(46, 26)
		mouse_filter = Control.MOUSE_FILTER_STOP
	func _gui_input(e: InputEvent) -> void:
		if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
			on = not on
			queue_redraw()
			flipped.emit(on)
	func _draw() -> void:
		var gold := Color("f0b845")
		var r := Rect2(Vector2.ZERO, Vector2(46, 26))
		var s := StyleBoxFlat.new()
		s.bg_color = gold if on else Color("3a2a22")
		s.border_color = gold if on else Color("5a3425")
		s.set_border_width_all(1)
		s.set_corner_radius_all(13)
		draw_style_box(s, r)
		draw_circle(Vector2(46 - 13, 13) if on else Vector2(13, 13), 10, Color("1a0f06") if on else Color("b9a595"))
