class_name GlyphBar
extends Control
## A row of "button: what it does", kept in step with the device in use.
var items := []      # [[action, label], ...]
var align := 0       # 0 left, 1 right
var _pad := false
static func make(list: Array, al := 0) -> GlyphBar:
	var g := GlyphBar.new(); g.items = list; g.align = al; g.custom_minimum_size.y = 34; g.mouse_filter = MOUSE_FILTER_IGNORE; g.size_flags_horizontal = SIZE_EXPAND_FILL
	return g
func _process(_dt: float) -> void:
	if _pad != Settings.pad_active: _pad = Settings.pad_active; queue_redraw()
func _draw() -> void:
	var f := ThemeDB.fallback_font; var pad: bool = Settings.pad_active; var w := 0.0
	for q in items: w += Glyph.width(q[0], pad, 26.0) + 8.0 + f.get_string_size(q[1], HORIZONTAL_ALIGNMENT_LEFT, -1, 16).x + 24.0
	var x := 0.0 if align == 0 else size.x - w + 24.0
	for q in items:
		x += Glyph.draw(self, q[0], pad, Vector2(x, size.y * 0.5), 26.0) + 8.0
		draw_string(f, Vector2(x, size.y * 0.5 + 6.0), q[1], HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color(Glyph.CREAM, 0.85))
		x += f.get_string_size(q[1], HORIZONTAL_ALIGNMENT_LEFT, -1, 16).x + 24.0
