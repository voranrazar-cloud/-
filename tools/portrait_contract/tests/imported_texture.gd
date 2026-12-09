extends SceneTree
const Core=preload("res://scripts/portrait_texture.gd")
const PATH:="res://numeric_fixture.png"
const WEBP:="res://numeric_fixture.webp"
const MANIFEST:="res://numeric_fixture.json"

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
		if im.save_png(PATH)!=OK or im.save_webp(WEBP,false)!=OK:
			printerr("FAIL: fixture preparation")
			quit(1)
			return
		var file:=FileAccess.open(MANIFEST,FileAccess.WRITE)
		if file==null:
			quit(1)
			return
		file.store_string(JSON.stringify({"portrait_mode":"texture","portrait":WEBP}))
		file.close()
		quit(0)
	elif args[0] in ["verify","pack"]:
		var row:Variant=JSON.parse_string(FileAccess.get_file_as_string(MANIFEST))
		if not row is Dictionary or row.get("portrait")!=WEBP:
			printerr("FAIL: manifest not available")
			quit(1)
			return
		if args[0]=="pack" and FileAccess.file_exists(WEBP):
			printerr("FAIL: pack test has raw source texture; cannot verify imported-only path")
			quit(1)
			return
		for path in [PATH,WEBP]:
			if not ResourceLoader.exists(path,"Texture2D"):
				printerr("FAIL: imported resource missing: ",path)
				quit(1)
				return
			var standalone:=Core.texture_for({"portrait_mode":"texture","portrait":path})
			var atlas:=Core.texture_for({"portrait_mode":"atlas","portrait":path,"portrait_region":[2,1,3,4]}) as AtlasTexture
			if not standalone is CompressedTexture2D or standalone.get_size()!=Vector2(8,6) or atlas==null or atlas.region!=Rect2(2,1,3,4) or not atlas.filter_clip:
				printerr("FAIL: imported texture contract: ",path)
				quit(1)
				return
			var image:=standalone.get_image()
			if image==null or image.is_empty():
				printerr("FAIL: no imported pixels")
				quit(1)
				return
			if image.is_compressed() and image.decompress()!=OK:
				printerr("FAIL: cannot decompress texture")
				quit(1)
				return
			for y in range(6):
				for x in range(8):
					if not image.get_pixel(x,y).is_equal_approx(Color8(x*30,y*40,90,255 if x%2==0 else 128)):
						printerr("FAIL: imported pixels changed: ",path," ",x," ",y)
						quit(1)
						return
		print("Imported portrait texture: PASS")
		print("Lossless PNG and WebP pixels: PASS (96 RGBA pixels)")
		if args[0]=="pack":print("Exported portrait pack: PASS (manifest and imported textures)")
		quit(0)
	else:
		quit(2)
