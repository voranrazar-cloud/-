extends RefCounted
# Optional, presentation-only consumer of confirmed effect events.
# Never resolve targets or infer impacts here. The old attack_visual wind
# cone remains the visible directional cue even when there are no contacts.
const SPARK_SECS := 0.46
const WIND_CONTACT_SECS := 0.34
const MANIFESTATION_SECS := 0.64
const MAX_EVENTS := 24

static func _point(value: Variant) -> bool:
	return value is Vector2 and value.is_finite()

static func _uid(value: Variant) -> bool:
	return value is int and value > 0

static func submit(queue: Array, effect: Dictionary, area: String) -> bool:
	var kind: Variant = "manifestation" if effect.get("effect_kind","")=="manifestation" else effect.get("ritual_id")
	var game_s: Variant = effect.get("game_s")
	if kind not in ["spark","wind","manifestation"] or area.is_empty() or not _uid(effect.get("actor_uid")):
		return false
	if not (game_s is int or game_s is float) or not is_finite(float(game_s)) or game_s < 0:
		return false
	if not _point(effect.get("p")) or not _point(effect.get("end")):
		return false
	var entry := {"id":kind,"area":area,"p":effect.p,"end":effect.end,"game_s":float(game_s),"actor_uid":effect.actor_uid}
	if kind in ["spark","manifestation"]:
		if not _uid(effect.get("target_uid")):
			return false
		entry["target_uid"] = effect.target_uid
		entry["duration"] = MANIFESTATION_SECS if kind=="manifestation" else SPARK_SECS
	else:
		var published: Variant = effect.get("contacts")
		if not published is Array:
			return false
		var contacts: Array[Dictionary] = []
		for contact in published:
			if contact is Dictionary and _uid(contact.get("uid")) and _point(contact.get("point")):
				# Copy the producer's resolved point, even when it is off-axis
				# or the object left the registry during damage handling.
				contacts.append({"uid":contact.uid,"point":contact.point})
		if contacts.is_empty():
			return false
		entry["contacts"] = contacts
		entry["duration"] = WIND_CONTACT_SECS
	entry["time"] = entry.duration
	queue.append(entry)
	if queue.size() > MAX_EVENTS:
		queue.pop_front()
	return true

static func tick(queue: Array, dt: float) -> void:
	if not is_finite(dt) or dt <= 0.0:
		return
	for i in range(queue.size()-1,-1,-1):
		var entry: Dictionary = queue[i]
		entry.time = maxf(0.0,float(entry.time)-dt)
		if entry.time <= 0.0:
			queue.remove_at(i)

static func draw(canvas, queue: Array, area: String) -> void:
	for entry in queue:
		if entry.area != area:
			continue
		var progress := 1.0-clampf(float(entry.time)/float(entry.duration),0.0,1.0)
		if entry.id == "spark":
			_draw_spark(canvas,entry.p,entry.end,progress)
		elif entry.id=="manifestation":
			_draw_manifestation(canvas,entry.end,progress)
		else:
			var direction: Vector2 = (entry.end-entry.p).normalized()
			if direction == Vector2.ZERO:
				direction = Vector2.RIGHT
			for contact in entry.contacts:
				_draw_wind_contact(canvas,contact.point,direction,progress)

static func _draw_spark(canvas, origin: Vector2, target: Vector2, progress: float) -> void:
	var fade := 1.0-progress
	var axis := target-origin
	if axis.length_squared() > 0.01 and progress < .60:
		# Momentary link, not a projectile or a positional hit test.
		var tangent := Vector2(-axis.y,axis.x).normalized()
		var width := minf(6.0,axis.length()*.11)
		var arc := PackedVector2Array([origin,origin+axis*.30+tangent*width,
			origin+axis*.57-tangent*width*.7,origin+axis*.82+tangent*width*.33,target])
		canvas.draw_polyline(arc,Color(1.0,.62,.22,fade*.33),4.0)
		canvas.draw_polyline(arc,Color(1.0,.85,.53,fade*.83),1.25)
	canvas.draw_circle(target,2.7+progress*2.2,Color(1.0,.52,.21,fade*.42))
	canvas.draw_arc(target,4.0+progress*12.0,0.0,TAU,16,Color(1.0,.72,.36,fade*.65),1.6)
	for i in 5:
		var ray := Vector2.from_angle(float(i)*TAU/5.0+.19)
		var distance := 4.0+progress*(9.0+float(i%2)*4.0)
		canvas.draw_line(target+ray*distance,target+ray*(distance+4.0*fade),
			Color(1.0,.88,.55,fade*.88),1.3)

static func _draw_wind_contact(canvas, point: Vector2, direction: Vector2, progress: float) -> void:
	var fade := 1.0-progress
	# All marker geometry originates on the confirmed material contact.
	var heading := direction.angle()
	canvas.draw_arc(point,3.8+progress*10.0,heading-1.10,heading+1.10,10,
		Color(.76,.97,.92,fade*.83),1.7)
	canvas.draw_circle(point,1.8+1.5*fade,Color(.83,1.0,.94,fade*.72))
	var lateral := Vector2(-direction.y,direction.x)
	for side in [-1,1]:
		var delta := lateral*float(side)*(2.0+progress*6.0)
		canvas.draw_line(point+delta,point+delta+direction*(4.0+4.0*progress),
			Color(.65,.94,.87,fade*.60),1.2)

# A short arrival accent at the confirmed entity position, not a second entity.
static func _draw_manifestation(canvas, point:Vector2, progress:float)->void:
	var fade:=1.0-progress
	var radius:=5.0+progress*17.0
	canvas.draw_arc(point,radius,0.0,TAU,24,Color(.52,.81,1.0,fade*.78),1.6)
	canvas.draw_arc(point,radius*.62,progress*PI,progress*PI+PI,14,Color(.78,.93,1.0,fade*.62),1.2)
	canvas.draw_circle(point,2.0+fade*2.5,Color(.68,.87,1.0,fade*.46))
