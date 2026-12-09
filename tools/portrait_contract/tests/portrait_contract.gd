extends SceneTree
const Core=preload("res://scripts/portrait_texture.gd")
const Frame=preload("res://scripts/ui/portrait_frame.gd")
var checks:=0
var failures:=0
const TEMP:="user://portrait_contract_numeric_test.png"

func check(ok:bool,label:String)->void:
	checks+=1
	if not ok:
		failures+=1
		printerr("FAIL: ",label)

func _initialize()->void:
	run.call_deferred()

func run()->void:
	# Numerical pixel fixture, not character artwork.
	var source:=Image.create_empty(8,6,false,Image.FORMAT_RGBA8)
	for y in range(6):
		for x in range(8):
			source.set_pixel(x,y,Color8(x*30,y*40,90,255 if x%2==0 else 128))
	check(source.save_png(TEMP)==OK,"fixture PNG")
	var profiles:Dictionary={"subject_a":{},"subject_b":{}}
	var actor:Dictionary={"uid":12,"kind":"shared_species"}
	var original:=actor.duplicate(true)
	check(Core.resolve_profile_id(actor,profiles,"subject_a",12,"shared_species")=="subject_a","authoritative individual binding")
	check(Core.resolve_profile_id({"uid":13,"kind":"shared_species"},profiles,"subject_a",12,"shared_species").is_empty(),"same species companion has no protagonist portrait")
	check(Core.resolve_profile_id(actor,profiles,"subject_a",12,"other_species").is_empty(),"mismatched type rejected")
	check(Core.resolve_profile_id({"uid":12,"kind":"subject_a"},profiles).is_empty(),"type is not identity")
	check(Core.resolve_profile_id({"uid":13,"kind":"shared_species","profile_id":"subject_b"},profiles)=="subject_b","explicit individual binding")
	check(Core.resolve_profile_id({"uid":12,"kind":"shared_species","profile_id":"unknown"},profiles,"subject_a",12,"shared_species").is_empty(),"unknown explicit binding fails closed")
	check(Core.resolve_profile_id(actor,profiles,"unknown",12,"shared_species").is_empty(),"unknown protagonist rejected")
	check(Core.resolve_profile_id(actor,profiles,"subject_a",0,"shared_species").is_empty(),"invalid UID rejected")
	check(actor==original,"identity resolution is read only")
	var region:=[2,1,3,4]
	var result:=Core.crop_image(source,region)
	check(result!=null and result.get_size()==Vector2i(3,4),"exact crop dimensions")
	if result!=null:
		for y in range(4):
			for x in range(3):
				check(result.get_pixel(x,y)==source.get_pixel(x+2,y+1),"pixel and alpha preserved")
	for invalid in [[],[0,0,0,4],[-1,0,1,1],[0,0,9,1],[7,5,2,2],[0.5,0,1,1],["0",0,1,1],[2147483647,0,2147483647,1]]:
		check(Core.crop_image(source,invalid)==null,"reject invalid crop "+str(invalid))
	var row:Dictionary={"portrait_mode":"atlas","portrait":TEMP,"portrait_region":region,"texture_filter":"nearest"}
	var snapshot:=row.duplicate(true)
	var atlas:=Core.texture_for(row) as AtlasTexture
	check(atlas!=null and atlas.region==Rect2(2,1,3,4) and atlas.filter_clip,"atlas rectangle and edge isolation")
	check(row==snapshot,"no metadata mutation")
	check(Core.texture_for({"portrait_mode":"pending","portrait":TEMP})==null,"pending never substitutes")
	check(Core.texture_for({"portrait_mode":"texture","portrait":"user://missing_portrait_contract.png"})==null,"missing file omitted")
	check(Core.texture_for({"portrait_mode":"atlas","portrait":TEMP,"portrait_region":[7,5,2,2]})==null,"invalid atlas omitted")
	var full:=Core.texture_for({"portrait_mode":"texture","portrait":TEMP})
	check(full!=null and full.get_size()==Vector2(8,6),"standalone portrait")
	check(Core.fit_rect(Vector2(3,4),Rect2(0,0,100,100))==Rect2(12.5,0,75,100),"aspect-fit preserves proportions")
	check(not Core.fit_rect(Vector2.ZERO,Rect2(0,0,100,100)).has_area(),"empty source")
	var control:=Frame.new()
	root.add_child(control)
	control.configure_row(row)
	control.size=Vector2(150,176)
	check(control.visible and control.portrait_texture!=null,"full card visible")
	check(control.custom_minimum_size==Vector2(150,176),"full card size")
	control.configure_row(row,true)
	check(control.custom_minimum_size==Vector2(112,132),"compact card size")
	check(control.texture_filter==CanvasItem.TEXTURE_FILTER_NEAREST,"pixel-art filtering")
	await process_frame
	control.configure_row({"portrait_mode":"pending"},true)
	check(not control.visible and control.portrait_texture==null,"pending clears previous portrait")
	control.configure_row(row)
	check(control.visible,"valid portrait can be restored")
	control.queue_free()
	await process_frame
	DirAccess.remove_absolute(ProjectSettings.globalize_path(TEMP))
	print("Portrait contract checks: ",checks," failures: ",failures)
	quit(1 if failures>0 else 0)
