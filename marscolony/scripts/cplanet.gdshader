shader_type spatial;
render_mode unshaded;
uniform sampler2D t1 : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D t4 : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D plots : filter_nearest, repeat_disable;
uniform int S = 3;
uniform vec3 sel = vec3(-1.0);
uniform float time = 0.0;
uniform float seed_off = 0.0;
varying vec3 vO;

const vec3 FN[6] = vec3[6](vec3(1,0,0), vec3(-1,0,0), vec3(0,1,0), vec3(0,-1,0), vec3(0,0,1), vec3(0,0,-1));
const vec3 FU[6] = vec3[6](vec3(0,0,-1), vec3(0,0,1), vec3(1,0,0), vec3(1,0,0), vec3(1,0,0), vec3(-1,0,0));
const vec3 FV[6] = vec3[6](vec3(0,1,0), vec3(0,1,0), vec3(0,0,-1), vec3(0,0,1), vec3(0,1,0), vec3(0,1,0));

float h31(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
float vn3(vec3 p) {
	vec3 i = floor(p);
	vec3 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(h31(i), h31(i + vec3(1,0,0)), f.x), mix(h31(i + vec3(0,1,0)), h31(i + vec3(1,1,0)), f.x), f.y),
		mix(mix(h31(i + vec3(0,0,1)), h31(i + vec3(1,0,1)), f.x), mix(h31(i + vec3(0,1,1)), h31(i + vec3(1,1,1)), f.x), f.y), f.z);
}
vec3 tri(sampler2D t, vec3 p, vec3 w) {
	return texture(t, p.zy).rgb * w.x + texture(t, p.xz).rgb * w.y + texture(t, p.xy).rgb * w.z;
}
void vertex() {
	vO = VERTEX;
}
void fragment() {
	vec3 d = normalize(vO);
	vec3 a = abs(d);
	int f = 0;
	if (a.x >= a.y && a.x >= a.z) { f = d.x > 0.0 ? 0 : 1; }
	else if (a.y >= a.z) { f = d.y > 0.0 ? 2 : 3; }
	else { f = d.z > 0.0 ? 4 : 5; }
	float dn = dot(d, FN[f]);
	vec2 uv = vec2(dot(d, FU[f]), dot(d, FV[f])) / dn;
	vec2 pu = (uv * 0.5 + 0.5) * float(S);
	ivec2 pc = clamp(ivec2(floor(pu)), ivec2(0), ivec2(S - 1));
	vec2 fr = fract(pu);
	float st = texelFetch(plots, ivec2(f * 8 + pc.x, pc.y), 0).r * 255.0;
	// поверхность
	vec3 w = pow(a, vec3(4.0));
	w /= (w.x + w.y + w.z);
	vec3 p = vO * 0.9;
	vec3 c = tri(t1, p, w);
	float n = vn3(d * 3.0 + vec3(seed_off));
	c = mix(c, tri(t4, p * 0.8, w), smoothstep(0.5, 0.8, n) * 0.7);
	c *= vec3(1.3, 1.02, 0.92) * (0.85 + 0.3 * vn3(d * 9.0 + vec3(seed_off)));
	// границы участков
	float edge = min(min(fr.x, 1.0 - fr.x), min(fr.y, 1.0 - fr.y));
	float fw = (fwidth(pu.x) + fwidth(pu.y)) * 0.5;
	float line = 1.0 - smoothstep(0.0, max(fw * 1.4, 0.003), edge);
	c = mix(c, vec3(0.94, 0.72, 0.27), line * 0.5);
	if (st > 1.5) {
		c = mix(c, vec3(0.35, 0.9, 0.4), 0.28);
		c = mix(c, vec3(0.35, 0.95, 0.45), (1.0 - smoothstep(0.0, max(fw * 2.0, 0.01), edge)) * 0.8);
	} else if (st > 0.5) {
		float pulse = 0.55 + 0.45 * sin(time * 3.0);
		c = mix(c, vec3(1.0, 0.85, 0.35), (1.0 - smoothstep(0.0, max(fw * 2.2, 0.025), edge)) * pulse);
		c = mix(c, vec3(1.0, 0.85, 0.35), 0.08 * pulse);
	}
	if (int(sel.x) == f && int(sel.y) == pc.x && int(sel.z) == pc.y) {
		c = mix(c, vec3(1.0, 0.85, 0.3), 0.38);
		c = mix(c, vec3(1.0, 0.95, 0.6), (1.0 - smoothstep(0.0, max(fw * 3.0, 0.03), edge)));
	}
	float lam = clamp(dot(normalize(NORMAL), normalize(vec3(-0.35, 0.45, 0.8))), 0.0, 1.0);
	ALBEDO = clamp(c * (0.32 + 0.8 * lam), 0.0, 1.0);
}
