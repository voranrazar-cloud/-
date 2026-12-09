extends SceneTree
const Budget=preload("res://engine/scheduling/shared_rate_budget.gd")
var checks:=0
var failures:=0
func check(ok:bool,label:String)->void:
	checks+=1
	if not ok:
		failures+=1
		printerr("FAIL: ",label)

func entry(uid:int,expiry:float,rate:float)->Dictionary:
	return {"uid":uid,"expires_at":expiry,"rate":rate}

func _initialize()->void:
	var rows:Array=[entry(4,40.0,2.0),entry(7,40.0,2.0)]
	var snapshot:=rows.duplicate(true)
	var a:=Budget.settle(3.0,0.0,1.0,rows)
	check(a.remaining==0.0 and a.paid==3.0 and a.ended==[4,7],"concurrent exhaustion ends both")
	var reversed:=rows.duplicate()
	reversed.reverse()
	check(Budget.settle(3.0,0.0,1.0,reversed)==a,"order independent")
	check(rows==snapshot,"pure input")
	var a0:=Budget.settle(3.0,0.0,0.5,rows)
	var a1:=Budget.settle(a0.remaining,0.5,1.0,rows)
	check(a0.ended.is_empty() and a1.ended==a.ended and a1.remaining==a.remaining,"short steps agree")
	var different:Array=[entry(1,1.0,2.0),entry(2,10.0,1.0)]
	var b:=Budget.settle(8.0,0.0,3.0,different)
	check(b.remaining==3.0 and b.paid==5.0 and b.ended==[1],"expired commitment stops charging")
	var c:=Budget.settle(5.0,0.0,3.0,different)
	check(c.remaining==0.0 and c.ended==[1,2],"exact exhaustion boundary")
	var d:=Budget.settle(20.0,0.0,100.0,[entry(1,3.0,2.0)])
	check(d.remaining==14.0 and d.ended==[1],"single commitment unchanged")
	check(Budget.settle(4.0,0.0,0.0,rows).remaining==4.0,"zero elapsed time")
	check(Budget.settle(4.0,0.0,2.0,[]).remaining==4.0,"empty set")
	check(Budget.settle(4.0,2.0,1.0,rows).is_empty(),"reverse interval rejected")
	check(Budget.settle(-1.0,0.0,1.0,rows).is_empty(),"negative reserve rejected")
	check(Budget.settle(4.0,0.0,1.0,[entry(1,2.0,0.0)]).is_empty(),"nonpositive rate rejected")
	check(Budget.settle(4.0,0.0,1.0,[entry(1,2.0,1.0),entry(1,3.0,2.0)]).is_empty(),"duplicate rejected")
	check(Budget.settle(4.0,0.0,1.0,[entry(1,INF,1.0)]).is_empty(),"nonfinite expiry rejected")
	# Binary-exact rates and intervals isolate the scheduling property.
	for scenario in range(64):
		var active:Array=[entry(11,1.0+float(scenario%5)*0.25,0.5),entry(22,3.0,1.25),entry(33,2.0+float(scenario%3)*0.5,0.75)]
		var initial:=float(scenario)*0.125
		var one:=Budget.settle(initial,0.0,2.5,active)
		var remaining:=initial
		var paid:=0.0
		var ended:Array=[]
		var current:=active.duplicate(true)
		for step in range(10):
			var result:=Budget.settle(remaining,float(step)*0.25,float(step+1)*0.25,current)
			remaining=result.remaining
			paid+=float(result.paid)
			ended.append_array(result.ended)
			current=current.filter(func(e):return not e.uid in result.ended)
		ended.sort()
		check(is_equal_approx(remaining,one.remaining) and is_equal_approx(paid,one.paid) and ended==one.ended,"partition equivalence "+str(scenario))
		check(remaining>=0.0 and is_equal_approx(initial,remaining+paid),"conservation "+str(scenario))
	print("Shared rate budget checks: ",checks," failures: ",failures)
	quit(1 if failures>0 else 0)
