extends RefCounted
class_name MSkin
# Общие стили для экранов меню / сохранений

const GOLD := Color("f0b845")
const INK := Color("1a0f06")
const TXT := Color("f2e3d6")
const DIM := Color("b9a595")
const LINE := Color("5a3425")
const CARD := Color("1c130f")
const BG := Color("120b08")
const GREEN := Color("7bc95a")

static var font: Font
static var bold: Font

static func fonts() -> void:
	if font == null:
		font = load("res://fonts/Roboto-Regular.ttf")
		bold = load("res://fonts/Roboto-Bold.ttf")

static func theme() -> Theme:
	fonts()
	var t := Theme.new()
	t.default_font = font
	t.default_font_size = 14
	return t

static func sb(bg: Color, border: Color = Color(0, 0, 0, 0), bw: int = 0, r: int = 12, m: Array = [0, 0, 0, 0]) -> StyleBoxFlat:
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

static func lbl(t: String, size: int, col: Color = TXT, b: bool = false, wrap: bool = false) -> Label:
	fonts()
	var l := Label.new()
	l.text = t
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	if b:
		l.add_theme_font_override("font", bold)
	if wrap:
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.custom_minimum_size = Vector2(10, 0)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l

static func btn(t: String, primary: bool = false, h: int = 46, fs: int = 14) -> Button:
	fonts()
	var b := Button.new()
	b.text = t
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(0, h)
	b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	b.add_theme_font_size_override("font_size", fs)
	b.add_theme_font_override("font", bold)
	var bg := GOLD if primary else CARD
	var bd := GOLD if primary else LINE
	b.add_theme_stylebox_override("normal", sb(bg, bd, 1, 12))
	b.add_theme_stylebox_override("hover", sb(bg, bd, 1, 12))
	b.add_theme_stylebox_override("pressed", sb(bg.lightened(.15), GOLD, 1, 12))
	b.add_theme_stylebox_override("disabled", sb(CARD, SEP(), 1, 12))
	for c in ["font_color", "font_hover_color", "font_pressed_color"]:
		b.add_theme_color_override(c, INK if primary else TXT)
	b.add_theme_color_override("font_disabled_color", Color("6e5c50"))
	return b

static func SEP() -> Color:
	return Color("2a1a12")

static func edit(ph: String, text: String = "") -> LineEdit:
	fonts()
	var e := LineEdit.new()
	e.placeholder_text = ph
	e.text = text
	e.custom_minimum_size = Vector2(0, 48)
	e.add_theme_font_size_override("font_size", 16)
	e.add_theme_color_override("font_color", TXT)
	e.add_theme_color_override("font_placeholder_color", Color("7d6a5c"))
	e.add_theme_color_override("caret_color", GOLD)
	e.add_theme_stylebox_override("normal", sb(BG, LINE, 1, 12, [14, 8, 14, 8]))
	e.add_theme_stylebox_override("focus", sb(BG, GOLD, 1, 12, [14, 8, 14, 8]))
	e.context_menu_enabled = false
	return e

static func chip(t: String, col: Color = GOLD) -> PanelContainer:
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel", sb(Color(col.r, col.g, col.b, .1), Color(col.r, col.g, col.b, .6), 1, 10, [8, 2, 8, 2]))
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_child(lbl(t, 11, col))
	return p

static func planet_dot(sz: float) -> Control:
	# круглая «планета» из готовой текстуры поверхности Марса (tex/t1.jpg)
	var c := Panel.new()
	c.custom_minimum_size = Vector2(sz, sz)
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	c.clip_children = CanvasItem.CLIP_CHILDREN_ONLY
	c.add_theme_stylebox_override("panel", sb(Color.WHITE, Color(0, 0, 0, 0), 0, int(sz / 2)))
	var t := TextureRect.new()
	t.texture = load("res://tex/t1.jpg")
	t.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	t.stretch_mode = TextureRect.STRETCH_SCALE
	t.set_anchors_preset(Control.PRESET_FULL_RECT)
	t.modulate = Color(1.5, 1.25, 1.15)
	t.mouse_filter = Control.MOUSE_FILTER_IGNORE
	c.add_child(t)
	return c

# Окошко по центру. buttons: массив рядов, ряд — массив [текст, Callable, primary?]. Возвращает корневой Control окна.
static func modal(parent: Control, title: String, body: Control, buttons: Array) -> Control:
	var vp := parent.get_viewport().get_visible_rect().size
	var m := Control.new()
	m.set_anchors_preset(Control.PRESET_FULL_RECT)
	m.z_index = 40
	parent.add_child(m)
	var dim := ColorRect.new()
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	dim.color = Color(0, 0, 0, .66)
	m.add_child(dim)
	var cc := CenterContainer.new()
	cc.set_anchors_preset(Control.PRESET_FULL_RECT)
	cc.mouse_filter = Control.MOUSE_FILTER_IGNORE
	m.add_child(cc)
	var p := PanelContainer.new()
	p.custom_minimum_size = Vector2(minf(vp.x - 40, 420), 0)
	p.add_theme_stylebox_override("panel", sb(BG, GOLD, 1, 18, [18, 16, 18, 16]))
	cc.add_child(p)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 12)
	p.add_child(v)
	v.add_child(lbl(title, 18, TXT, true, true))
	if body:
		v.add_child(body)
	for row in buttons:
		var hb := HBoxContainer.new()
		hb.add_theme_constant_override("separation", 8)
		for bd in row:
			var bt := btn(bd[0], bd.size() > 2 and bd[2])
			bt.pressed.connect(bd[1])
			hb.add_child(bt)
		v.add_child(hb)
	return m
