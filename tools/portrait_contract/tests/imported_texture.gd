extends SceneTree
const Core=preload("res://scripts/portrait_texture.gd")
const PATH:="res://numeric_fixture.png"

func _initialize()->void:
	var args:=OS.get_cmdline_user_args()
	if args.size()!=1:
		quit(2)
		return
	if args[0]=="prepare":
		var im:=Image.create_empty(8,6,false,Image.FORMAT_RGBA8)
		for y in range(6):
			for x in range(8):
				im.set_pixel(x,y,Color8(x*30,y*40,90,255 if x%2==0 else 128))
		var err:=im.save_png(PATH)
		quit(0 if err==OK else 1)
	elif args[0]=="verify":
		if not ResourceLoader.exists(PATH,"Texture2D"):
			printerr("FAIL: imported resource missing")
			quit(1)
			return
		var standalone:=Core.texture_for({"portrait_mode":"texture","portrait":PATH})
		var atlas:=Core.texture_for({"portrait_mode":"atlas","portrait":PATH,"portrait_region":[2,1,3,4]}) as AtlasTexture
		if not standalone is CompressedTexture2D or standalone.get_size()!=Vector2(8,6) or atlas==null or atlas.region!=Rect2(2,1,3,4) or not atlas.filter_clip:
			printerr("FAIL: imported texture contract")
			quit(1)
			return
		print("Imported portrait texture: PASS")
		quit(0)
	else:
		quit(2)
