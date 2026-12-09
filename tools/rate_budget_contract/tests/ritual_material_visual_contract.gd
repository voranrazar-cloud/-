extends SceneTree
# View contract test: synthetic confirmed events, not a simulation test.
const Visual = preload("res://scripts/ritual_material_visual.gd")

class Recorder:
	var arcs: Array[Vector2] = []
	var circles: Array[Vector2] = []
	var links: Array[PackedVector2Array] = []
	var lines: int = 0

	func draw_arc(center: Vector2, _radius: float, _start: float, _end: float, _count: int, _color: Color, _width: float) -> void:
		arcs.append(center)

	func draw_circle(center: Vector2, _radius: float, _color: Color) -> void:
		circles.append(center)

	func draw_polyline(points: PackedVector2Array, _color: Color, _width: float) -> void:
		links.append(points)

	func draw_line(_a: Vector2, _b: Vector2, _color: Color, _width: float) -> void:
		lines += 1

var checks := 0
var failures := 0

func _expect(condition: bool, label: String) -> void:
	checks += 1
	if not condition:
		failures += 1
		printerr("RITUAL VIEW FAIL: ",label)

func _initialize() -> void:
	var queue: Array = []
	var spark := {"ritual_id":"spark","actor_uid":3,"target_uid":8,"p":Vector2(12,11),"end":Vector2(28,15),"game_s":24.2}
	var wind := {"ritual_id":"wind","actor_uid":3,"p":Vector2(12,11),"end":Vector2(100,11),"game_s":25.0,
		"contacts":[{"uid":20,"point":Vector2(56,2)},{"uid":22,"point":Vector2(47,25)}]}
	var before := wind.duplicate(true)
	var empty := wind.duplicate(true)
	empty["contacts"] = []
	_expect(not Visual.submit(queue,empty,"glade") and queue.is_empty(),"no hit markers for resolved wind without contacts")
	var legacy := wind.duplicate(true)
	legacy.erase("contacts")
	_expect(not Visual.submit(queue,legacy,"glade"),"legacy wind contains no authoritative contact list")
	var unconfirmed := spark.duplicate(true)
	unconfirmed.erase("target_uid")
	_expect(not Visual.submit(queue,unconfirmed,"glade"),"no spark without resolved target UID")
	var broken := wind.duplicate(true)
	broken.contacts = [{"uid":0,"point":Vector2(55,20)},{"uid":5,"point":Vector2(INF,0)}]
	_expect(not Visual.submit(queue,broken,"glade"),"malformed contacts cannot create hit markers")
	_expect(Visual.submit(queue,wind,"glade") and wind == before,"resolved contacts read without input mutation")
	wind.contacts[0].point = Vector2(999,999)
	var at_wind := Recorder.new()
	Visual.draw(at_wind,queue,"glade")
	_expect(at_wind.arcs == [Vector2(56,2),Vector2(47,25)] and at_wind.circles == at_wind.arcs,
		"every wind marker uses the copied off-axis contact point; never cone end")
	_expect(at_wind.links.is_empty(),"wind never replaces or duplicates the cone telegraph")
	var elsewhere := Recorder.new()
	Visual.draw(elsewhere,queue,"other")
	_expect(elsewhere.circles.is_empty(),"no resolved effects leak to another map area")
	Visual.tick(queue,-10)
	_expect(queue.size() == 1 and queue[0].time == Visual.WIND_CONTACT_SECS,"negative time cannot extend a visual effect")
	Visual.tick(queue,.35)
	_expect(queue.is_empty(),"wind marks expire independently of simulation")
	_expect(Visual.submit(queue,spark,"glade"),"confirmed spark is drawable")
	var at_spark := Recorder.new()
	Visual.draw(at_spark,queue,"glade")
	_expect(at_spark.circles == [spark.end] and at_spark.arcs == [spark.end],"spark flash is exactly the resolved point")
	_expect(at_spark.links.size() == 2 and at_spark.links[0][-1] == spark.end and at_spark.links[0][0] == spark.p,
		"spark link starts and ends at published positions")
	Visual.tick(queue,Visual.SPARK_SECS)
	_expect(queue.is_empty(),"spark expires")
	var arrival:Dictionary={"ritual_id":"example_invocation","effect_kind":"manifestation","actor_uid":3,"target_uid":41,"p":Vector2(12,11),"end":Vector2(50,22),"game_s":27.0}
	var absent:=arrival.duplicate(true)
	absent.erase("target_uid")
	_expect(not Visual.submit(queue,absent,"glade") and queue.is_empty(),"no arrival without registered entity UID")
	var arrival_before:=arrival.duplicate(true)
	_expect(Visual.submit(queue,arrival,"glade") and arrival==arrival_before,"confirmed arrival event is read-only")
	_expect(queue.size()==1 and queue[0].id=="manifestation" and queue[0].target_uid==41,"semantic arrival preserves confirmed UID")
	var arrival_view:=Recorder.new()
	Visual.draw(arrival_view,queue,"glade")
	_expect(arrival_view.arcs==[Vector2(50,22),Vector2(50,22)] and arrival_view.circles==[Vector2(50,22)],"arrival at actual entity position only")
	_expect(arrival_view.links.is_empty(),"no fabricated projectile")
	Visual.tick(queue,Visual.MANIFESTATION_SECS)
	_expect(queue.is_empty(),"arrival accent expires")
	for i in Visual.MAX_EVENTS+3:
		spark.game_s = i
		Visual.submit(queue,spark,"glade")
	_expect(queue.size() == Visual.MAX_EVENTS and queue[0].game_s == 3.0,"short-lived queue remains bounded")
	print("Ritual material visual contract: ",checks," checks, ",failures," failures")
	quit(0 if failures == 0 else 1)
