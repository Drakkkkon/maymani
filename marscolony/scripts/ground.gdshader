shader_type spatial;
render_mode unshaded, cull_disabled;
uniform sampler2D t1 : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D t2 : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D t3 : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D t4 : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float half_size = 147.0;
uniform float cell = 0.589;
uniform float grid_a = 0.0;
uniform float seed_off = 0.0;
varying vec2 vXZ;

float h21(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vn(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h21(i), h21(i + vec2(1.0, 0.0)), f.x), mix(h21(i + vec2(0.0, 1.0)), h21(i + vec2(1.0, 1.0)), f.x), f.y);
}
void vertex() {
	vXZ = VERTEX.xz;
}
void fragment() {
	vec2 p = vXZ;
	vec2 uv = p * 0.42;
	vec2 q = p * 0.045 + vec2(seed_off, seed_off * 0.37);
	float n1 = vn(q);
	float n2 = vn(q * 2.7 + 7.3);
	float n3 = vn(q * 0.6 + 3.1);
	vec3 c = texture(t1, uv).rgb;
	c = mix(c, texture(t2, uv).rgb, smoothstep(0.45, 0.75, n1));
	c = mix(c, texture(t3, uv).rgb, smoothstep(0.55, 0.8, n2) * 0.8);
	c = mix(c, texture(t4, uv * 0.8).rgb, smoothstep(0.6, 0.85, n3) * 0.7);
	c *= vec3(1.55, 1.38, 1.3);
	c *= 0.84 + 0.32 * vn(p * 0.7);
	// сетка клеток
	vec2 g = p / cell;
	vec2 fw = max(fwidth(g), vec2(1e-4));
	vec2 d = min(fract(g), 1.0 - fract(g)) / fw;
	float line = 1.0 - min(min(d.x, d.y), 1.0);
	c = mix(c, vec3(0.16, 0.05, 0.03), line * grid_a);
	// граница участка
	vec2 o = abs(p) - vec2(half_size);
	float m = max(o.x, o.y);
	c = mix(c, vec3(0.03, 0.02, 0.04), step(0.0, m));
	float edge = 1.0 - smoothstep(0.0, 0.5, abs(m));
	c = mix(c, vec3(0.94, 0.72, 0.27), edge * 0.85);
	ALBEDO = c;
}
