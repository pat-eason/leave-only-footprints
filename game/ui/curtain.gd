class_name Curtain
extends CanvasLayer
## Black fade between scenes, with a quiet loading line.
static var live: Curtain
var r: ColorRect
var l: Label
const LINES := ["Leave it the way you found it.", "Stay on the steel. Or over the joists.", "Two lights each, and spare batteries.", "If the floor feels like a sponge, it is one.", "Tell someone where you're going.", "Take pictures. Leave footprints."]
static func cover(f: Callable) -> void:
	if live and is_instance_valid(live): live.queue_free()
	var c := Curtain.new(); live = c; Engine.get_main_loop().root.add_child(c); await c.run(f)
func _init() -> void:
	layer = 100; process_mode = PROCESS_MODE_ALWAYS; r = ColorRect.new(); r.color = Color(0.012, 0.011, 0.010, 0.0); r.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); add_child(r)
	l = Label.new(); l.text = LINES[randi() % LINES.size()]; l.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER; l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER; l.modulate = Color(0.78, 0.74, 0.66, 0.0); l.add_theme_font_size_override("font_size", 22); add_child(l)
func run(f: Callable) -> void:
	var t := create_tween().set_parallel(); t.tween_property(r, "color:a", 1.0, 0.35); t.tween_property(l, "modulate:a", 1.0, 0.35); await t.finished
	await f.call()
	for i in 6: await get_tree().process_frame
	t = create_tween().set_parallel(); t.tween_property(r, "color:a", 0.0, 0.9); t.tween_property(l, "modulate:a", 0.0, 0.5); await t.finished; queue_free()
