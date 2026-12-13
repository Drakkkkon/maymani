extends Control
class_name StarSky
# starry background (same gradient and stars as the prototype page)
var grad: GradientTexture2D
const STARS := [[.12, .18, 1.5, .53], [.82, .12, 1.0, .6], [.30, .78, 1.5, .47], [.70, .66, 1.0, .53],
	[.92, .88, 1.0, .47], [.08, .52, 1.0, .47], [.56, .08, 1.5, .53], [.44, .92, 1.0, .47]]

func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	var g := Gradient.new()
	g.offsets = PackedFloat32Array([0.0, 0.6, 1.0])
	g.colors = PackedColorArray([Color("2a120b"), Color("0e0708"), Color("050307")])
	grad = GradientTexture2D.new()
	grad.gradient = g
	grad.fill = GradientTexture2D.FILL_RADIAL
	grad.fill_from = Vector2(.5, .5)
	grad.fill_to = Vector2(1.0, .5)
	grad.width = 256
	grad.height = 256

func _draw() -> void:
	draw_texture_rect(grad, Rect2(Vector2.ZERO, size), false)
	for s in STARS:
		draw_circle(Vector2(size.x * s[0], size.y * s[1]), s[2], Color(1, 1, 1, s[3]))
