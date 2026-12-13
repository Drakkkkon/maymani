extends Node
class_name FilePick
# Выбор файла для экспорта/импорта мира.
# Системный диалог (Android — окно «Файлы», Windows — обычный проводник), а если его нет — свой FileDialog.

const FILTER := "*.marsworld ; Мир Марса"

var _dlg: FileDialog = null

func native() -> bool:
	return DisplayServer.has_feature(DisplayServer.FEATURE_NATIVE_DIALOG_FILE)

# done(ok: bool, where: String)
func save_text(fname: String, text: String, done: Callable) -> void:
	var cb := func(path: String):
		if path == "":
			done.call(false, "")
			return
		var f := FileAccess.open(path, FileAccess.WRITE)
		if f == null:
			done.call(false, "")
			return
		f.store_string(text)
		f.close()
		done.call(true, path)
	_ask(true, fname, cb)

# done(text: String) — пустая строка, если отменили или не удалось прочитать
func open_text(done: Callable) -> void:
	var cb := func(path: String):
		if path == "":
			done.call("")
			return
		var f := FileAccess.open(path, FileAccess.READ)
		if f == null:
			done.call("")
			return
		var t := f.get_as_text()
		f.close()
		done.call(t)
	_ask(false, "", cb)

func _ask(save: bool, fname: String, got: Callable) -> void:
	var title := "Экспорт мира" if save else "Импорт мира"
	if native():
		var mode := DisplayServer.FILE_DIALOG_MODE_SAVE_FILE if save else DisplayServer.FILE_DIALOG_MODE_OPEN_FILE
		var start := OS.get_system_dir(OS.SYSTEM_DIR_DOCUMENTS)
		var err := DisplayServer.file_dialog_show(title, start, fname, false, mode, PackedStringArray([FILTER]),
			func(status: bool, paths: PackedStringArray, _fi: int):
				got.call.call_deferred(str(paths[0]) if (status and paths.size() > 0) else ""))
		if err == OK:
			return
	# запасной вариант: диалог внутри игры
	if _dlg == null:
		_dlg = FileDialog.new()
		_dlg.use_native_dialog = false
		_dlg.access = FileDialog.ACCESS_FILESYSTEM
		_dlg.add_filter("*.marsworld", "Мир Марса")
		_dlg.theme = MSkin.theme()
		add_child(_dlg)
	for c in _dlg.get_signal_connection_list("file_selected"):
		_dlg.file_selected.disconnect(c.callable)
	for c in _dlg.get_signal_connection_list("canceled"):
		_dlg.canceled.disconnect(c.callable)
	_dlg.title = title
	_dlg.file_mode = FileDialog.FILE_MODE_SAVE_FILE if save else FileDialog.FILE_MODE_OPEN_FILE
	_dlg.current_dir = OS.get_system_dir(OS.SYSTEM_DIR_DOCUMENTS)
	if save:
		_dlg.current_file = fname
	_dlg.file_selected.connect(func(p: String): got.call(p))
	_dlg.canceled.connect(func(): got.call(""))
	var vp := get_viewport().get_visible_rect().size
	_dlg.popup_centered(Vector2i(int(minf(vp.x - 20, 700)), int(minf(vp.y - 40, 500))))
