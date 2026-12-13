extends Control
class_name SavesUI
# Окно «Сохранения»: автосохранение, три слота, экспорт/импорт файла. Хозяин (host) даёт
# flush_save() — записать текущее состояние сейчас, и reload_world() — перезапустить сцену.

signal closed
signal to_worlds

var host
var picker: FilePick
var sheet: PanelContainer
var body: VBoxContainer
var dim: ColorRect
var modal: Control = null
var toast: Label

func setup(h) -> void:
	host = h
	visible = false
	mouse_filter = Control.MOUSE_FILTER_STOP
	dim = ColorRect.new()
	dim.color = Color(7 / 255.0, 5 / 255.0, 10 / 255.0, .72)
	add_child(dim)
	sheet = PanelContainer.new()
	sheet.add_theme_stylebox_override("panel", MSkin.sb(MSkin.BG, MSkin.GOLD, 1, 22, [18, 14, 18, 16]))
	add_child(sheet)
	var sc := ScrollContainer.new()
	sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	sc.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_SHOW_NEVER
	sc.scroll_deadzone = 12
	sheet.add_child(sc)
	body = VBoxContainer.new()
	body.add_theme_constant_override("separation", 10)
	body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	sc.add_child(body)
	picker = FilePick.new()
	add_child(picker)
	toast = MSkin.lbl("", 13, MSkin.INK, true)
	toast.add_theme_stylebox_override("normal", MSkin.sb(MSkin.GOLD, Color(0, 0, 0, 0), 0, 12, [14, 8, 14, 8]))
	toast.visible = false
	toast.z_index = 60
	add_child(toast)

func say(t: String) -> void:
	toast.text = t
	toast.visible = true
	toast.reset_size()
	var vp := get_viewport().get_visible_rect().size
	toast.position = Vector2((vp.x - toast.size.x) / 2.0, vp.y - 90)
	get_tree().create_timer(3.0).timeout.connect(func(): toast.visible = false)

func relayout() -> void:
	var vp := get_viewport().get_visible_rect().size
	position = Vector2.ZERO
	size = vp
	dim.position = Vector2.ZERO
	dim.size = vp
	var w := vp.x if G.portrait else minf(vp.x - 40, 540.0)
	var h := minf(vp.y * (.82 if G.portrait else .94), 720.0)
	sheet.custom_minimum_size = Vector2(w, h)
	sheet.size = Vector2(w, h)
	sheet.position = Vector2((vp.x - w) / 2.0, vp.y - h if G.portrait else (vp.y - h) / 2.0)

func open() -> void:
	if host.has_method("flush_save"):
		host.flush_save()
	_fill()
	relayout()
	visible = true

func close() -> void:
	visible = false
	closed.emit()

func _fill() -> void:
	for c in body.get_children():
		body.remove_child(c)
		c.queue_free()
	var id := str(G.world.id)
	var head := HBoxContainer.new()
	var t := MSkin.lbl("Сохранения", 22, MSkin.TXT, true)
	t.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	head.add_child(t)
	var x := MSkin.btn("✕", false, 38, 16)
	x.custom_minimum_size = Vector2(40, 38)
	x.size_flags_horizontal = Control.SIZE_SHRINK_END
	x.pressed.connect(close)
	head.add_child(x)
	body.add_child(head)
	body.add_child(MSkin.lbl("Мир «%s» · режим %s" % [G.world.name, Worlds.MODES.get(str(G.world.get("mode", "planet")), "")], 12, MSkin.DIM, false, true))
	# автосохранение
	var ai := Worlds.info(Worlds.auto_path(id))
	var when := int(G.world.get("updated", 0))
	if ai.has("updatedAt"):
		when = ai.updatedAt
	body.add_child(_row("⟳", "Автосохранение", "%s · %s игры" % [Worlds.fmt_when(when), Worlds.fmt_played(int(G.world.get("played", 0)))], "каждые 20 с", true, null))
	for n in range(1, Worlds.SLOTS + 1):
		var si := Worlds.slot_info(id, n)
		if si.is_empty():
			body.add_child(_row("💾", "Слот %d" % n, "Пусто · нажмите, чтобы сохранить сюда", "", false, _slot_tap.bind(n, false)))
		else:
			body.add_child(_row("💾", si.name, "%s · %s игры" % [Worlds.fmt_when(si.updatedAt), Worlds.fmt_played(si.played)], "", false, _slot_tap.bind(n, true)))
	var sec := MSkin.lbl("ФАЙЛ", 12, MSkin.GOLD, true)
	body.add_child(sec)
	var fr := HBoxContainer.new()
	fr.add_theme_constant_override("separation", 8)
	var be := MSkin.btn("Экспорт в файл")
	be.pressed.connect(_export)
	fr.add_child(be)
	var bi := MSkin.btn("Импорт из файла")
	bi.pressed.connect(_import)
	fr.add_child(bi)
	body.add_child(fr)
	body.add_child(MSkin.lbl("Файл .marsworld можно перенести на другой телефон или ПК без интернета. Импорт добавляет отдельный мир в список.", 12, MSkin.DIM, false, true))
	var bw := MSkin.btn("К списку миров", false, 48)
	bw.pressed.connect(func():
		close()
		to_worlds.emit())
	body.add_child(bw)

func _row(icon: String, title: String, sub: String, tag: String, hot: bool, on_tap) -> Control:
	var b := Button.new()
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(0, 64)
	for s in ["normal", "hover"]:
		b.add_theme_stylebox_override(s, MSkin.sb(MSkin.CARD, MSkin.GOLD if hot else MSkin.LINE, 1, 14))
	b.add_theme_stylebox_override("pressed", MSkin.sb(Color("2a1a10"), MSkin.GOLD, 1, 14))
	if on_tap == null:
		b.mouse_filter = Control.MOUSE_FILTER_IGNORE
	else:
		b.pressed.connect(on_tap)
	var hb := HBoxContainer.new()
	hb.set_anchors_preset(Control.PRESET_FULL_RECT)
	hb.offset_left = 12
	hb.offset_right = -12
	hb.offset_top = 6
	hb.offset_bottom = -6
	hb.add_theme_constant_override("separation", 12)
	hb.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b.add_child(hb)
	var ic := MSkin.lbl(icon, 20, MSkin.GOLD)
	ic.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	hb.add_child(ic)
	var v := VBoxContainer.new()
	v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	v.add_theme_constant_override("separation", 2)
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var tl := MSkin.lbl(title, 15, MSkin.TXT, true)
	tl.clip_text = true
	tl.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	v.add_child(tl)
	v.add_child(MSkin.lbl(sub, 12, MSkin.DIM))
	hb.add_child(v)
	if tag != "":
		var c := MSkin.chip(tag)
		c.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		hb.add_child(c)
	return b

func _close_modal() -> void:
	if modal:
		modal.queue_free()
		modal = null

func _slot_tap(n: int, filled: bool) -> void:
	var id := str(G.world.id)
	if not filled:
		_do_save(n, "Слот %d" % n)
		return
	var si := Worlds.slot_info(id, n)
	modal = MSkin.modal(self, str(si.name), MSkin.lbl("%s · %s игры" % [Worlds.fmt_when(si.updatedAt), Worlds.fmt_played(si.played)], 13, MSkin.DIM), [
		[["Загрузить", func(): _do_load(n), true]],
		[["Сохранить сюда", func(): _do_save(n, str(si.name))], ["Переименовать", func(): _ask_rename(n, str(si.name))]],
		[["Закрыть", _close_modal]]])

func _do_save(n: int, nm: String) -> void:
	_close_modal()
	host.flush_save()
	Worlds.slot_save(str(G.world.id), n, nm, int(G.world.get("played", 0)))
	say("Сохранено в слот %d." % n)
	_fill()

func _do_load(n: int) -> void:
	_close_modal()
	host.flush_save()
	if Worlds.slot_load(str(G.world.id), n):
		visible = false
		host.reload_world()
	else:
		say("Не удалось загрузить слот.")

func _ask_rename(n: int, cur: String) -> void:
	_close_modal()
	var e := MSkin.edit("Название слота", cur)
	e.max_length = 32
	modal = MSkin.modal(self, "Название слота", e, [[["Отмена", _close_modal], ["Сохранить", func():
		var nm := e.text.strip_edges()
		if nm != "":
			Worlds.slot_rename(str(G.world.id), n, nm)
		_close_modal()
		_fill(), true]]])

func _export() -> void:
	host.flush_save()
	var id := str(G.world.id)
	var txt := Worlds.export_text(id)
	var fname := str(G.world.name).validate_filename() + ".marsworld"
	picker.save_text(fname, txt, func(ok: bool, where: String):
		say(("Мир сохранён: " + where.get_file()) if ok else "Экспорт отменён или не удался."))

func _import() -> void:
	picker.open_text(func(t: String):
		if t == "":
			say("Файл не выбран или не читается.")
			return
		var nid := Worlds.import_text(t)
		say("Мир добавлен в список миров." if nid != "" else "Это не файл мира Марса."))
