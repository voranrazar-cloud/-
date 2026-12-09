extends SceneTree
const Core=preload("res://scripts/portrait_texture.gd")

func _initialize()->void:
	var args:=OS.get_cmdline_user_args()
	if args.size()!=3:
		printerr("Usage: -- source.png regions.json output_directory")
		quit(2)
		return
	var source:=Image.new()
	if source.load(args[0])!=OK:
		printerr("Cannot open source image")
		quit(2)
		return
	var regions:Variant=JSON.parse_string(FileAccess.get_file_as_string(args[1]))
	if not regions is Dictionary or regions.is_empty():
		printerr("Expected nonempty JSON object of filename stems to [x,y,w,h]")
		quit(2)
		return
	var crops:Dictionary={}
	for key in regions:
		var id:=str(key)
		if not id.is_valid_identifier():
			printerr("Invalid filename stem")
			quit(2)
			return
		var crop:=Core.crop_image(source,regions[key])
		if crop==null:
			printerr("Invalid region for ",id)
			quit(2)
			return
		var path:=args[2].path_join(id+".png")
		if FileAccess.file_exists(path):
			printerr("Refusing to overwrite ",path)
			quit(2)
			return
		crops[path]=crop
	if DirAccess.make_dir_recursive_absolute(args[2])!=OK:
		printerr("Cannot create output directory")
		quit(2)
		return
	for path in crops:
		var crop:Image=crops[path]
		if crop.save_png(path)!=OK:
			printerr("Cannot save ",path)
			quit(1)
			return
	print("Wrote ",crops.size()," exact PNG crops")
	quit(0)
