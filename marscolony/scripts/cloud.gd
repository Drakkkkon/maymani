extends Node
class_name Cloud
# Аккаунт и облако. Тот же проект Firebase (money99774), что у «Мое_Сайты»: вход по почте и паролю общий,
# данные игры лежат в users/<uid>/apps/marscolony = { json: строка, updatedAt: мс, v: 1 }.
# Всё через REST (без плагинов), поэтому работает одинаково на Android и Windows.
signal auth_changed
signal status_changed(text: String)
signal update_found(info: Dictionary)
signal remote_newer

const API_KEY := "AIzaSyB27Rqisiz2OyavjImphW-M0PBg5hbIdiE"
const DB_URL := "https://money99774-default-rtdb.firebaseio.com"
var app := "marscolony"
const UPDATE_URL := "https://raw.githubusercontent.com/Drakkkkon/maymani/main/updates/marscolony.json"
const ACCOUNT_PATH := "user://account.cfg"
const PERIOD := 60.0

var main
var auth_base := "https://identitytoolkit.googleapis.com"
var token_base := "https://securetoken.googleapis.com"
var db_base := DB_URL
var update_url := UPDATE_URL

var email := ""
var uid := ""
var id_token := ""
var refresh_token := ""
var exp_at := 0.0
var status := ""
var busy := false
var update_info: Dictionary = {}
var last_sync_ok := 0
var t_sync := 0.0
var t_upd := 0.0
var started := false

func setup(m) -> void:
	main = m
	app = str(G.world.get("cloud", "marscolony"))
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--fb-mock="):
			var u := a.substr(10)
			auth_base = u
			token_base = u
			db_base = u
		elif a.begins_with("--update-url="):
			update_url = a.substr(13)
	var c := ConfigFile.new()
	if c.load(ACCOUNT_PATH) == OK:
		email = c.get_value("a", "email", "")
		uid = c.get_value("a", "uid", "")
		refresh_token = c.get_value("a", "refresh", "")
	if signed_in():
		_set_status("Вход выполнен: " + email)

func signed_in() -> bool:
	return uid != "" and refresh_token != ""

func _set_status(t: String) -> void:
	status = t
	status_changed.emit(t)

func _save_account() -> void:
	var c := ConfigFile.new()
	c.set_value("a", "email", email)
	c.set_value("a", "uid", uid)
	c.set_value("a", "refresh", refresh_token)
	c.save(ACCOUNT_PATH)

# ---------------------------------------------------------------- HTTP
func _http(url: String, method: int, body: Variant = null, ctype: String = "application/json") -> Dictionary:
	var r := HTTPRequest.new()
	r.timeout = 20.0
	add_child(r)
	var payload := ""
	if body != null:
		payload = body if body is String else JSON.stringify(body)
	var err := r.request(url, PackedStringArray(["Content-Type: " + ctype]), method, payload)
	if err != OK:
		r.queue_free()
		return {"code": 0, "data": null}
	var res: Array = await r.request_completed
	r.queue_free()
	var txt := (res[3] as PackedByteArray).get_string_from_utf8()
	var parsed = JSON.parse_string(txt) if txt != "" else null
	return {"code": int(res[1]), "data": parsed}

func _err_text(d: Variant, code: int) -> String:
	if code == 0:
		return "Нет связи с интернетом."
	var m := ""
	if d is Dictionary and d.has("error") and d.error is Dictionary:
		m = str(d.error.get("message", ""))
	if m.begins_with("EMAIL_NOT_FOUND") or m.begins_with("INVALID_PASSWORD") or m.begins_with("INVALID_LOGIN_CREDENTIALS"):
		return "Неверная почта или пароль."
	if m.begins_with("EMAIL_EXISTS"):
		return "Эта почта уже зарегистрирована. Нажмите «Войти»."
	if m.begins_with("WEAK_PASSWORD"):
		return "Пароль слишком простой: нужно минимум 6 символов."
	if m.begins_with("INVALID_EMAIL") or m.begins_with("MISSING_EMAIL"):
		return "Проверьте адрес почты."
	if m.begins_with("TOO_MANY_ATTEMPTS"):
		return "Слишком много попыток. Подождите немного."
	if m.begins_with("USER_DISABLED"):
		return "Аккаунт отключён."
	return "Ошибка сервера (%d). Попробуйте позже." % code

# ---------------------------------------------------------------- account
# Возвращает "" при успехе или текст ошибки по-русски.
func sign_in(mail: String, pw: String, create: bool = false) -> String:
	if busy:
		return "Подождите, идёт запрос."
	busy = true
	mail = mail.strip_edges()
	var url := "%s/v1/accounts:%s?key=%s" % [auth_base, "signUp" if create else "signInWithPassword", API_KEY]
	var r := await _http(url, HTTPClient.METHOD_POST, {"email": mail, "password": pw, "returnSecureToken": true})
	busy = false
	if r.code != 200 or not (r.data is Dictionary) or not r.data.has("idToken"):
		return _err_text(r.data, r.code)
	email = mail
	uid = str(r.data.localId)
	id_token = str(r.data.idToken)
	refresh_token = str(r.data.refreshToken)
	exp_at = Time.get_unix_time_from_system() + float(r.data.get("expiresIn", "3600")) - 60.0
	_save_account()
	_set_status("Вход выполнен: " + email)
	auth_changed.emit()
	sync()
	return ""

func sign_out() -> void:
	email = ""
	uid = ""
	id_token = ""
	refresh_token = ""
	exp_at = 0.0
	_save_account()
	_set_status("Вы вышли из аккаунта.")
	auth_changed.emit()

func _ensure_token() -> bool:
	if not signed_in():
		return false
	if id_token != "" and Time.get_unix_time_from_system() < exp_at:
		return true
	var url := "%s/v1/token?key=%s" % [token_base, API_KEY]
	var r := await _http(url, HTTPClient.METHOD_POST, "grant_type=refresh_token&refresh_token=" + refresh_token.uri_encode(), "application/x-www-form-urlencoded")
	if r.code == 200 and r.data is Dictionary and r.data.has("id_token"):
		id_token = str(r.data.id_token)
		if r.data.has("refresh_token"):
			refresh_token = str(r.data.refresh_token)
			_save_account()
		exp_at = Time.get_unix_time_from_system() + float(r.data.get("expires_in", "3600")) - 60.0
		return true
	if r.code == 400:
		# токен отозван (сменили пароль и т.п.) — просим войти заново
		sign_out()
		_set_status("Войдите в аккаунт заново.")
	return false

# ---------------------------------------------------------------- cloud save
func _node_url() -> String:
	return "%s/users/%s/apps/%s.json?auth=%s" % [db_base, uid, app, id_token]

func pull() -> Variant:
	# null — в облаке ничего нет; false — ошибка связи
	if not await _ensure_token():
		return false
	var r := await _http(_node_url(), HTTPClient.METHOD_GET)
	if r.code != 200:
		return false
	if r.data is Dictionary and r.data.has("json"):
		return r.data
	return null

func push(json: String, ts: int) -> bool:
	if not await _ensure_token():
		return false
	var r := await _http(_node_url(), HTTPClient.METHOD_PUT, {"json": json, "updatedAt": ts, "v": 1})
	return r.code == 200

# Одна синхронизация: что новее — то и побеждает.
func sync() -> void:
	if not signed_in() or main == null or busy_sync:
		return
	busy_sync = true
	_set_status("Синхронизация…")
	var remote = await pull()
	if remote is bool:
		busy_sync = false
		_set_status("Нет связи с облаком. Игра сохраняется на устройстве.")
		return
	var local_t: int = main.save_time
	var pristine: bool = main.is_pristine()
	if remote != null:
		var rt := int(remote.get("updatedAt", 0))
		if rt > local_t + 1000 or (pristine and rt > 0):
			main.stash_remote(str(remote.json), rt)
			busy_sync = false
			_set_status("В облаке сохранение новее — загружаю.")
			remote_newer.emit()
			return
		if rt == local_t:
			busy_sync = false
			last_sync_ok = Time.get_unix_time_from_system()
			_set_status("Всё синхронизировано.")
			return
	if pristine and remote == null:
		busy_sync = false
		_set_status("Вход выполнен: " + email)
		return
	var ok := await push(main.state_json(), local_t)
	busy_sync = false
	if ok:
		last_sync_ok = Time.get_unix_time_from_system()
		_set_status("Сохранено в облаке.")
	else:
		_set_status("Не удалось сохранить в облаке. Попробую позже.")

var busy_sync := false

# ---------------------------------------------------------------- updates
func check_update() -> bool:
	var r := await _http(update_url, HTTPClient.METHOD_GET)
	if r.code != 200 or not (r.data is Dictionary):
		return false
	var d: Dictionary = r.data
	var win := OS.has_feature("windows")
	var info: Dictionary = d.get("windows", {}) if win else d
	if info.is_empty() or not info.has("url"):
		return true
	var code := int(info.get("versionCode", d.get("versionCode", 0)))
	if code > G.VERSION_CODE:
		update_info = {"version": str(info.get("version", d.get("version", ""))), "url": str(info.url), "notes": str(d.get("notes", "")), "size": int(info.get("size", 0))}
		update_found.emit(update_info)
	return true

func open_update() -> void:
	if update_info.has("url"):
		OS.shell_open(update_info.url)

func _process(dt: float) -> void:
	if main == null:
		return
	t_sync += dt
	t_upd += dt
	if not started and t_upd > 3.0:
		started = true
		t_upd = 0.0
		check_update()
		sync()
	if started and t_upd > 6.0 * 3600.0:
		t_upd = 0.0
		check_update()
	if started and t_sync >= PERIOD:
		t_sync = 0.0
		sync()
