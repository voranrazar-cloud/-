extends Control
const PortraitTexture=preload("res://scripts/portrait_texture.gd")
var portrait_texture:Texture2D

func configure_row(row:Dictionary,compact:bool=false)->void:
	portrait_texture=PortraitTexture.texture_for(row)
	custom_minimum_size=Vector2(112,132) if compact else Vector2(150,176)
	mouse_filter=Control.MOUSE_FILTER_IGNORE
	texture_filter=CanvasItem.TEXTURE_FILTER_NEAREST if str(row.get("texture_filter","linear"))=="nearest" else CanvasItem.TEXTURE_FILTER_LINEAR
	# Missing artwork is omitted, never replaced with an unrelated picture.
	visible=portrait_texture!=null
	queue_redraw()

func _notification(what:int)->void:
	if what==NOTIFICATION_RESIZED:queue_redraw()

func _draw()->void:
	if portrait_texture==null or size.x<=12.0 or size.y<=12.0:return
	var bounds:=Rect2(Vector2.ZERO,size)
	draw_rect(bounds,Color("#14221f"),true)
	var target:=PortraitTexture.fit_rect(portrait_texture.get_size(),Rect2(Vector2(6,6),size-Vector2(12,12)))
	if target.has_area():draw_texture_rect(portrait_texture,target,false,Color.WHITE)
	draw_rect(bounds,Color("#c1a36e"),false,1.0)
