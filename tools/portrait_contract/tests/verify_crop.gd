extends SceneTree

func _initialize()->void:
	var args:=OS.get_cmdline_user_args()
	if args.size()!=2:
		quit(2)
		return
	var source:=Image.new()
	var crop:=Image.new()
	if source.load(args[0])!=OK or crop.load(args[1])!=OK:
		printerr("FAIL: cannot load crop fixture")
		quit(1)
		return
	if crop.get_size()!=Vector2i(3,4):
		printerr("FAIL: incorrect crop size")
		quit(1)
		return
	for y in range(4):
		for x in range(3):
			if crop.get_pixel(x,y)!=source.get_pixel(x+2,y+1):
				printerr("FAIL: changed pixel or alpha")
				quit(1)
				return
	print("PNG crop command: PASS (12 exact RGBA pixels)")
	quit(0)
