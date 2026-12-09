extends SceneTree
const R=preload("res://engine/physics/rigid_contact_reference.gd")
var checks:=0
var failures:=0
func check(ok:bool,label:String)->void:
	checks+=1
	if not ok:
		failures+=1
		printerr("FAIL: ",label)
func _initialize()->void:
	var center:=R.prism_about_grip(12.0,2.0,1.0,0.5,1.0)
	check(is_equal_approx(center.inertia_kg_m2,5.0),"analytic centered box inertia")
	var end:=R.prism_about_grip(12.0,2.0,1.0,0.0,1.0)
	check(is_equal_approx(end.inertia_kg_m2,17.0),"parallel axis")
	check(is_equal_approx(end.effective_mass_kg,4.25),"reflected mass")
	check(R.prism_about_grip(12.0,2.0,1.0,0.5,0.5).is_empty(),"zero lever rejected")
	check(R.prism_about_grip(12.0,2.0,1.0,-0.1,1.0).is_empty(),"invalid grip")
	check(R.prism_about_grip(12.0,2.0,INF,0.5,1.0).is_empty(),"nonfinite geometry")
	var motion:=R.required_motion(5.0,1.0,4.0,2.0)
	check(is_equal_approx(motion.energy_j,40.0) and is_equal_approx(motion.constant_torque_nm,20.0) and is_equal_approx(motion.acceleration_s,1.0),"work and acceleration reference")
	check(is_equal_approx(R.bounded_motion(5.0,1.0,20.0,40.0,1.0,2.0,4.0).energy_j,40.0),"all budgets meet")
	check(R.bounded_motion(5.0,1.0,0.0,40.0,1.0,2.0,4.0).energy_j==0.0,"zero torque")
	check(R.bounded_motion(5.0,1.0,20.0,0.0,1.0,2.0,4.0).energy_j==0.0,"zero work")
	check(R.bounded_motion(5.0,1.0,20.0,40.0,0.0,2.0,4.0).energy_j==0.0,"zero time")
	check(R.bounded_motion(5.0,1.0,20.0,40.0,1.0,0.0,4.0).energy_j==0.0,"zero angle")
	check(R.bounded_motion(5.0,1.0,20.0,40.0,1.0,2.0,0.0).energy_j==0.0,"zero speed cap")
	check(R.normal_collision(1.0,1.0,2.0,0.0,1.0)=={"impulse_ns":2.0,"v1_after_m_s":0.0,"v2_after_m_s":2.0,"dissipatable_j":0.0},"elastic equal masses")
	var inelastic:=R.normal_collision(1.0,1.0,2.0,0.0,0.0)
	check(inelastic.v1_after_m_s==1.0 and inelastic.v2_after_m_s==1.0 and inelastic.dissipatable_j==1.0,"inelastic equal masses")
	check(R.normal_collision(1.0,1.0,0.0,2.0,0.5).impulse_ns==0.0,"separating bodies no impulse")
	check(R.normal_collision(1.0,1.0,2.0,0.0,1.1).is_empty(),"reject active restitution")
	check(R.normal_collision(0.0,1.0,2.0,0.0,0.5).is_empty(),"reject zero mass")
	for k in range(96):
		var m1:=1.0+float(k)*0.25
		var m2:=1.0+float(k%9)*3.0
		var v1:=2.0+float(k%5)*0.5
		var v2:=float(k%3)*0.25
		var e:=float(k%5)/4.0
		var result:=R.normal_collision(m1,m2,v1,v2,e)
		var before:=0.5*(m1*v1*v1+m2*v2*v2)
		var after:=0.5*(m1*pow(result.v1_after_m_s,2)+m2*pow(result.v2_after_m_s,2))
		check(is_equal_approx(m1*v1+m2*v2,m1*float(result.v1_after_m_s)+m2*float(result.v2_after_m_s)),"momentum "+str(k))
		check(result.dissipatable_j>=0.0 and is_equal_approx(before,after+float(result.dissipatable_j)),"energy "+str(k))
		check(is_equal_approx(float(result.v2_after_m_s)-float(result.v1_after_m_s),e*(v1-v2)),"restitution "+str(k))
		var budget:=R.bounded_motion(m1,m2,20.0,7.0,0.6,0.4,3.0)
		check(budget.energy_j<=7.000001 and budget.speed_m_s<=3.000001 and budget.omega_rad_s<=20.0/m1*0.6+0.000001 and budget.energy_j<=8.000001,"all motion bounds "+str(k))
	print("Rigid contact reference checks: ",checks," failures: ",failures)
	quit(1 if failures>0 else 0)
