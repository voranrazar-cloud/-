extends SceneTree
const Frame=preload("res://scripts/ui/portrait_frame.gd")
const PATH:="user://portrait_render_numeric.png"

func _initialize()->void:
	run.call_deferred()

func fail(reason:String)->void:
	printerr("FAIL: ",reason)
	quit(1)

func run()->void:
	# Two numeric color regions; no authored images in the public fixture.
	var source:=Image.create_empty(8,4,false,Image.FORMAT_RGBA8)
	source.fill(Color.GREEN)
	source.fill_rect(Rect2i(0,0,4,4),Color.RED)
	if source.save_png(PATH)!=OK:
		fail("cannot save fixture")
		return
	var vp:=SubViewport.new()
	vp.size=Vector2i(160,180)
	vp.transparent_bg=true
	vp.render_target_update_mode=SubViewport.UPDATE_ALWAYS
	root.add_child(vp)
	var frame:=Frame.new()
	vp.add_child(frame)
	frame.position=Vector2(5,2)
	frame.configure_row({"portrait_mode":"atlas","portrait":PATH,"portrait_region":[0,0,4,4],"texture_filter":"nearest"})
	frame.size=Vector2(150,176)
	for i in range(3):
		await process_frame
		await RenderingServer.frame_post_draw
	var actual:=vp.get_texture().get_image()
	if actual==null or actual.is_empty():
		fail("no rendered framebuffer")
		return
	var center:=actual.get_pixel(80,90)
	var letterbox:=actual.get_pixel(80,10)
	if center.r<0.8 or center.g>0.15 or center.b>0.15:
		fail("wrong atlas content: "+str(center))
		return
	if letterbox.r>0.3 or letterbox.g>0.4 or letterbox.b>0.3 or letterbox.a<0.9:
		fail("wrong aspect-fit background: "+str(letterbox))
		return
	frame.configure_row({"portrait_mode":"pending"})
	for i in range(3):
		await process_frame
		await RenderingServer.frame_post_draw
	if vp.get_texture().get_image().get_pixel(80,90).a>0.05:
		fail("stale portrait remains visible")
		return
	vp.queue_free()
	await process_frame
	DirAccess.remove_absolute(ProjectSettings.globalize_path(PATH))
	print("Portrait framebuffer: PASS (atlas, aspect fit, pending)")
	quit(0)
