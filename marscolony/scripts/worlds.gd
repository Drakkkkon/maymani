extends RefCounted
class_name Worlds
# Миры: каждый мир — папка user://worlds/<id>/ с meta.json, auto.json (автосохранение),
# slot1..slot3.json (ручные слоты) и (для режима «Колонии») plot_<грань>_<i>_<j>.json.

const ROOT := "user://worlds"
const SLOTS := 3
const MODES := {"planet": "Планета", "colony": "Колонии"}

static func _abs(p: String) -> String:
	return ProjectSettings.globalize_path(p)

static func dir(id: String) -> String:
	return ROOT + "/" + id

static func auto_path(id: String) -> String:
	return dir(id) + "/auto.json"

static func slot_path(id: String, n: int) -> String:
	return dir(id) + "/slot%d.json" % n

static func plot_path(id: String, f: int, i: int, j: int) -> String:
	return dir(id) + "/plot_%d_%d_%d.json" % [f, i, j]

static func read_json(path: String) -> Variant:
	if not FileAccess.file_exists(path):
		return null
	return JSON.parse_string(FileAccess.get_file_as_string(path))

static func write_text(path: String, t: String) -> bool:
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f == null:
		return false
	f.store_string(t)
	f.close()
	return true

static func new_id() -> String:
	var t := int(Time.get_unix_time_from_system())
	return "w%x%04x" % [t, randi() % 65536]

# ---- список / создание / удаление
static func list() -> Array:
	var out := []
	DirAccess.make_dir_recursive_absolute(_abs(ROOT))
	var d := DirAccess.open(ROOT)
	if d == null:
		return out
	for n in d.get_directories():
		var m = read_json(ROOT + "/" + n + "/meta.json")
		if m is Dictionary and m.has("id"):
			out.append(m)
	out.sort_custom(func(a, b): return int(a.get("updated", 0)) > int(b.get("updated", 0)))
	return out

static func world_meta(id: String) -> Dictionary:
	var m = read_json(dir(id) + "/meta.json")
	return m if m is Dictionary else {}

static func save_meta(m: Dictionary) -> void:
	DirAccess.make_dir_recursive_absolute(_abs(dir(m.id)))
	write_text(dir(m.id) + "/meta.json", JSON.stringify(m))

static func create(wname: String, mode: String, size: int = 3, seed_v: int = 0, id: String = "") -> Dictionary:
	if id == "":
		id = new_id()
	var now := int(Time.get_unix_time_from_system() * 1000.0)
	var m := {"id": id, "name": wname.strip_edges() if wname.strip_edges() != "" else "Новый мир", "mode": mode,
		"size": size, "seed": seed_v if seed_v != 0 else (randi() % 90000000 + 10000000),
		"created": now, "updated": now, "played": 0, "cloud": "marscolony_" + id}
	save_meta(m)
	return m

static func remove(id: String) -> void:
	var p := dir(id)
	var d := DirAccess.open(p)
	if d == null:
		return
	for f in d.get_files():
		DirAccess.remove_absolute(_abs(p + "/" + f))
	DirAccess.remove_absolute(_abs(p))

static func touch(m: Dictionary, played_add: float = 0.0) -> void:
	m["updated"] = int(Time.get_unix_time_from_system() * 1000.0)
	m["played"] = int(m.get("played", 0)) + int(played_add)
	save_meta(m)

# ---- перенос старого одиночного сохранения (версии 0.2.x) в первый мир
static func migrate() -> void:
	if not FileAccess.file_exists("user://save.json"):
		return
	if not list().is_empty():
		return
	var m := create("Красная долина", "planet", 0)
	m["cloud"] = "marscolony"   # тот же узел в облаке, что и раньше
	save_meta(m)
	DirAccess.copy_absolute(_abs("user://save.json"), _abs(auto_path(m.id)))
	DirAccess.rename_absolute(_abs("user://save.json"), _abs("user://save_old.json"))

# первый запуск / тесты: берём последний мир или создаём «Красную долину»
static func default_world() -> Dictionary:
	migrate()
	var l := list()
	if not l.is_empty():
		return l[0]
	var m := create("Красная долина", "planet", 0)
	m["cloud"] = "marscolony"
	save_meta(m)
	return m

# ---- сведения о файле сохранения (для списков)
static func info(path: String) -> Dictionary:
	var w = read_json(path)
	if not (w is Dictionary) or not w.has("json"):
		return {}
	return {"updatedAt": int(w.get("updatedAt", 0)), "played": int(w.get("played", 0)), "name": str(w.get("name", ""))}

static func write_wrapper(path: String, js: String, ts: int, played: int, sname: String = "") -> bool:
	return write_text(path, JSON.stringify({"v": 1, "updatedAt": ts, "played": played, "name": sname, "json": js}))

static func copy_file(a: String, b: String) -> void:
	DirAccess.copy_absolute(_abs(a), _abs(b))


# ---- слоты: снимок всех файлов игры мира (auto.json и plot_*.json)
static func game_files(id: String) -> Array:
	var out := []
	var d := DirAccess.open(dir(id))
	if d:
		for f in d.get_files():
			if f == "auto.json" or (f.begins_with("plot_") and f.ends_with(".json")):
				out.append(f)
	return out

static func slot_info(id: String, n: int) -> Dictionary:
	var w = read_json(slot_path(id, n))
	if not (w is Dictionary) or not w.has("files"):
		return {}
	return {"updatedAt": int(w.get("updatedAt", 0)), "played": int(w.get("played", 0)), "name": str(w.get("name", "Слот %d" % n))}

static func slot_save(id: String, n: int, sname: String, played: int) -> bool:
	var files := {}
	for f in game_files(id):
		files[f] = FileAccess.get_file_as_string(dir(id) + "/" + f)
	var now := int(Time.get_unix_time_from_system() * 1000.0)
	return write_text(slot_path(id, n), JSON.stringify({"v": 2, "updatedAt": now, "played": played, "name": sname, "files": files}))

static func slot_rename(id: String, n: int, sname: String) -> void:
	var w = read_json(slot_path(id, n))
	if w is Dictionary:
		w["name"] = sname
		write_text(slot_path(id, n), JSON.stringify(w))

static func slot_load(id: String, n: int) -> bool:
	var w = read_json(slot_path(id, n))
	if not (w is Dictionary) or not (w.get("files") is Dictionary):
		return false
	# текущее состояние на всякий случай сохраняем в prev.json
	var prev := {}
	for f in game_files(id):
		prev[f] = FileAccess.get_file_as_string(dir(id) + "/" + f)
		DirAccess.remove_absolute(_abs(dir(id) + "/" + f))
	write_text(dir(id) + "/prev.json", JSON.stringify({"v": 2, "files": prev}))
	var now := int(Time.get_unix_time_from_system() * 1000.0)
	for f in w.files:
		var fn := str(f)
		if fn.contains("/") or fn.contains(".."):
			continue
		var c = JSON.parse_string(str(w.files[f]))
		if c is Dictionary:
			c["updatedAt"] = now   # иначе облако «новее» вернёт старое состояние
			write_text(dir(id) + "/" + fn, JSON.stringify(c))
	return true

# ---- экспорт / импорт одним файлом .marsworld
static func export_text(id: String) -> String:
	var m := world_meta(id)
	var pack := {"marsworld": 1, "meta": m, "files": {}}
	var d := DirAccess.open(dir(id))
	if d:
		for f in d.get_files():
			if f != "meta.json" and f != "prev.json" and f != "auto_prev.json" and f.ends_with(".json"):
				pack.files[f] = FileAccess.get_file_as_string(dir(id) + "/" + f)
	return JSON.stringify(pack)

# Возвращает id нового мира или "" при ошибке
static func import_text(t: String) -> String:
	var p = JSON.parse_string(t)
	if not (p is Dictionary) or int(p.get("marsworld", 0)) != 1 or not (p.get("meta") is Dictionary):
		return ""
	var m: Dictionary = p.meta
	if not m.has("id"):
		return ""
	var id := str(m.id)
	# уже есть такой мир — делаем копию с новым id
	if DirAccess.dir_exists_absolute(_abs(dir(id))):
		id = new_id()
		m["name"] = str(m.get("name", "Мир")) + " (копия)"
		m["cloud"] = "marscolony_" + id
	m["id"] = id
	DirAccess.make_dir_recursive_absolute(_abs(dir(id)))
	for f in p.get("files", {}):
		var fn := str(f)
		if fn.contains("/") or fn.contains("..") or not fn.ends_with(".json"):
			continue
		write_text(dir(id) + "/" + fn, str(p.files[f]))
	save_meta(m)
	return id

static func fmt_played(sec: int) -> String:
	var h := sec / 3600
	var mn := (sec % 3600) / 60
	if h > 0:
		return "%d ч %02d мин" % [h, mn]
	return "%d мин" % mn

static func fmt_when(ms: int) -> String:
	if ms <= 0:
		return "—"
	var t := Time.get_datetime_dict_from_unix_time(int(ms / 1000.0) + _tz_bias())
	var now := Time.get_datetime_dict_from_unix_time(int(Time.get_unix_time_from_system()) + _tz_bias())
	var hm := "%02d:%02d" % [t.hour, t.minute]
	if t.year == now.year and t.month == now.month and t.day == now.day:
		return "сегодня " + hm
	return "%02d.%02d %s" % [t.day, t.month, hm]

static func _tz_bias() -> int:
	return int(Time.get_time_zone_from_system().get("bias", 0)) * 60
