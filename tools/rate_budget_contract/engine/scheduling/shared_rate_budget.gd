extends RefCounted
# Settle concurrent positive-rate commitments against one finite reserve.
# Pure end-of-interval calculation; caller owns admission, state and events.
# No external replenishment is assumed inside this interval.
static func settle(reserve:float, from_s:float, to_s:float, commitments:Array)->Dictionary:
	if not is_finite(reserve) or reserve<0.0 or not is_finite(from_s) or not is_finite(to_s) or to_s<from_s:return {}
	var ordered:Array[Dictionary]=[]
	var seen:Dictionary={}
	for entry in commitments:
		if not entry is Dictionary:return {}
		var uid:Variant=entry.get("uid")
		var expiry:Variant=entry.get("expires_at")
		var rate:Variant=entry.get("rate")
		if not uid is int or uid<=0 or seen.has(uid):return {}
		if typeof(expiry) not in [TYPE_INT,TYPE_FLOAT] or typeof(rate) not in [TYPE_INT,TYPE_FLOAT]:return {}
		if not is_finite(float(expiry)) or not is_finite(float(rate)) or float(rate)<=0.0:return {}
		seen[uid]=true
		ordered.append(entry)
	ordered.sort_custom(func(a,b):return int(a.uid)<int(b.uid))
	var due:=0.0
	for entry in ordered:
		due+=maxf(0.0,minf(to_s,float(entry.expires_at))-from_s)*float(entry.rate)
		if not is_finite(due):return {}
	var exhausted:=reserve<=due
	var ended:Array[int]=[]
	for entry in ordered:
		if exhausted or float(entry.expires_at)<=to_s:ended.append(int(entry.uid))
	var paid:=minf(reserve,due)
	return {"remaining":reserve-paid,"paid":paid,"ended":ended}
