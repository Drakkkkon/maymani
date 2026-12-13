shader_type spatial;
render_mode unshaded, cull_back;
uniform sampler2D t1 : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D t2 : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D t3 : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D t4 : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D n1 : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D n2 : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D n3 : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D n4 : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 ldir = vec3(0.55, -0.45, 0.7);
uniform float near_f = 0.0;
varying vec3 vP;
varying vec3 vN;
varying vec4 vC;
vec3 tri(sampler2D t, vec3 p, vec3 w) {
	vec3 c = vec3(0.0);
	if (w.x > 0.0) c += texture(t, p.zy).rgb * w.x;
	if (w.y > 0.0) c += texture(t, p.xz).rgb * w.y;
	if (w.z > 0.0) c += texture(t, p.xy).rgb * w.z;
	return c;
}
vec3 tn(sampler2D t, vec3 p, vec3 w, vec3 n) {
	vec3 r = vec3(0.0);
	if (w.x > 0.0) {
		vec3 x = texture(t, p.zy).xyz * 2.0 - 1.0;
		x.xy *= 1.3;
		x = vec3(x.xy + n.zy, abs(x.z) * n.x);
		r += x.zyx * w.x;
	}
	if (w.y > 0.0) {
		vec3 y = texture(t, p.xz).xyz * 2.0 - 1.0;
		y.xy *= 1.3;
		y = vec3(y.xy + n.xz, abs(y.z) * n.y);
		r += y.xzy * w.y;
	}
	if (w.z > 0.0) {
		vec3 z = texture(t, p.xy).xyz * 2.0 - 1.0;
		z.xy *= 1.3;
		z = vec3(z.xy + n.xy, abs(z.z) * n.z);
		r += z.xyz * w.z;
	}
	return r;
}
void vertex() {
	vP = VERTEX;
	vN = NORMAL;
	vC = COLOR;
}
void fragment() {
	vec3 N = normalize(vN);
	vec3 w = pow(abs(N), vec3(4.0));
	w /= (w.x + w.y + w.z);
	// оси с малым весом не читаем: в большинстве мест хватает 1-2 чтений вместо 3
	w = mix(vec3(0.0), w, step(vec3(0.07), w));
	w /= (w.x + w.y + w.z);
	vec3 p = vP * 0.42;
	vec3 p4 = p * 0.8;
	float w4 = max(0.0, 1.0 - vC.r - vC.g - vC.b);
	vec3 c = vC.r * tri(t1, p, w);
	vec3 nn = N;
	if (near_f > 0.5) nn = vC.r * tn(n1, p, w, N);
	if (vC.g > 0.01) { c += vC.g * tri(t2, p, w); if (near_f > 0.5) nn += vC.g * tn(n2, p, w, N); }
	if (vC.b > 0.01) { c += vC.b * tri(t3, p, w); if (near_f > 0.5) nn += vC.b * tn(n3, p, w, N); }
	if (w4 > 0.01) { c += w4 * tri(t4, p4, w); if (near_f > 0.5) nn += w4 * tn(n4, p4, w, N); }
	c *= vec3(1.55, 1.38, 1.3) * vC.a;
	vec3 W = normalize(mat3(MODEL_MATRIX) * normalize(nn));
	float lam = max(dot(W, -ldir), 0.0);
	vec3 col = clamp(c * (0.34 + 1.0 * lam), 0.0, 1.0);
	ALBEDO = col;
}
