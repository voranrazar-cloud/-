extends RefCounted

static func resolve_profile_id(actor:Dictionary, profiles:Dictionary, protagonist_id:String="", protagonist_uid:int=0, protagonist_kind:String="")->String:
	var explicit:=str(actor.get("profile_id",""))
	if not explicit.is_empty():
		return explicit if profiles.has(explicit) else ""
	# An object type is not an individual identity. Only the authoritative
	# protagonist reference can supply a default profile.
	if protagonist_uid<=0 or protagonist_kind.is_empty():return ""
	if actor.get("uid",0)!=protagonist_uid or actor.get("kind","")!=protagonist_kind:return ""
	return protagonist_id if not protagonist_id.is_empty() and profiles.has(protagonist_id) else ""

static func checked_region(region:Variant, bounds:Vector2i)->Rect2i:
	if not region is Array or region.size()!=4:return Rect2i()
	var values:Array[int]=[]
	for value in region:
		if typeof(value) not in [TYPE_INT,TYPE_FLOAT]:return Rect2i()
		var number:=float(value)
		if not is_finite(number) or number<0.0 or number>2147483647.0 or floor(number)!=number:return Rect2i()
		values.append(int(number))
	var rect:=Rect2i(values[0],values[1],values[2],values[3])
	if rect.size.x<=0 or rect.size.y<=0:return Rect2i()
	# Avoid signed overflow in an untrusted region.
	if rect.position.x>bounds.x or rect.position.y>bounds.y:return Rect2i()
	if rect.size.x>bounds.x-rect.position.x or rect.size.y>bounds.y-rect.position.y:return Rect2i()
	return rect

static func crop_image(source:Image, region:Variant)->Image:
	if source==null or source.is_empty() or source.is_compressed():return null
	var rect:=checked_region(region,source.get_size())
	if not rect.has_area():return null
	return source.get_region(rect)

static func texture_for(row:Dictionary)->Texture2D:
	var mode:=str(row.get("portrait_mode",""))
	if mode not in ["texture","atlas"]:return null
	var path:=str(row.get("portrait",""))
	if path.is_empty():return null
	if path.get_extension().to_lower() not in ["png","jpg","jpeg","webp"]:return null
	var source:Texture2D
	# Imported textures are required in exported projects; raw source files
	# also work for unimported/local portrait resources.
	if path.begins_with("res://") and ResourceLoader.exists(path,"Texture2D"):
		source=ResourceLoader.load(path,"Texture2D") as Texture2D
	elif FileAccess.file_exists(path):
		var pixels:=Image.new()
		if pixels.load(path)==OK and not pixels.is_empty():
			source=ImageTexture.create_from_image(pixels)
	if source==null:return null
	if mode=="texture":return source
	var rect:=checked_region(row.get("portrait_region",[]),Vector2i(source.get_size()))
	if not rect.has_area():return null
	var atlas:=AtlasTexture.new()
	atlas.atlas=source
	atlas.region=Rect2(rect)
	atlas.filter_clip=true
	return atlas

static func fit_rect(source_size:Vector2, area:Rect2)->Rect2:
	if source_size.x<=0.0 or source_size.y<=0.0 or area.size.x<=0.0 or area.size.y<=0.0:return Rect2()
	var scale_factor:=minf(area.size.x/source_size.x,area.size.y/source_size.y)
	var fitted:=source_size*scale_factor
	return Rect2(area.position+(area.size-fitted)*0.5,fitted)
