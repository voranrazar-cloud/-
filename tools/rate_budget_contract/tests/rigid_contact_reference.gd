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
	check(R.partition_energy(100.0,0.25)=={"incident_j":100.0,"allocated_j":25.0,"remaining_j":75.0},"explicit contact allocation")
	check(R.partition_energy(100.0,0.0).remaining_j==100.0,"no allocated work")
	check(R.partition_energy(100.0,1.0).remaining_j==0.0,"entire budget allocated")
	check(R.partition_energy(100.0,1.1).is_empty(),"overdraw rejected")
	check(R.partition_energy(-1.0,0.5).is_empty(),"negative energy rejected")
	check(R.partition_energy(INF,0.5).is_empty(),"nonfinite energy rejected")
	for scenario in range(64):
		var initial:=float(scenario+1)*135.0
		var remaining:=initial
		var used:=0.0
		for k in range(6):
			var result:=R.partition_energy(remaining,float((scenario+k)%9)/8.0)
			used+=float(result.allocated_j)
			remaining=result.remaining_j
		check(remaining>=0.0 and used<=initial+0.000001 and is_equal_approx(used+remaining,initial),"successive allocations conserve incident budget "+str(scenario))
	var straight:=R.stationary_contact(2.0,2.0,1.0,0.0,4.0)
	check(is_equal_approx(straight.impulse_ns,2.0) and is_equal_approx(straight.translation_j,1.0) and is_zero_approx(straight.rotation_j) and is_equal_approx(straight.dissipatable_j,2.0) and is_equal_approx(straight.remaining_j,1.0),"centered stationary impact")
	var offset:=R.stationary_contact(2.0,2.0,1.0,0.5,4.0)
	var mirrored:=R.stationary_contact(2.0,2.0,1.0,-0.5,4.0)
	check(offset.rotation_j>0.0 and offset.target_omega_rad_s>0.0 and is_equal_approx(offset.target_omega_rad_s,-mirrored.target_omega_rad_s),"off-center signed angular impulse")
	check(is_equal_approx(offset.impulse_ns,mirrored.impulse_ns) and is_equal_approx(offset.rotation_j,mirrored.rotation_j),"mirror energy symmetry")
	check(R.stationary_contact(2.0,2.0,0.0,0.5,4.0).is_empty(),"invalid inertia rejected")
	check(R.stationary_contact(2.0,2.0,1.0,0.5,-4.0).is_empty(),"invalid energy rejected")
	var coast:=R.passive_step(Vector2(4,0),0.0,1.0,2.0,10.0)
	check(coast.velocity_m_s==Vector2.ZERO and coast.displacement_m.is_equal_approx(Vector2(4,0)),"exact stopping distance without reversal")
	var spin:=R.passive_step(Vector2.ZERO,4.0,1.0,2.0,10.0)
	check(is_equal_approx(spin.turn_rad,4.0) and is_zero_approx(spin.omega_rad_s),"pure rotation stops")
	check(R.passive_step(Vector2.ONE,1.0,1.0,0.0,1.0).is_empty(),"unknown braking rejected")
	for k in range(80):
		var m:=float(k+1)*0.75
		var I:=m*(0.5+float(k%3))
		var lever:=float(k%7-3)*0.25
		var initial:=float(k+1)*17.0
		var hit:=R.stationary_contact(23.0,m,I,lever,initial)
		check(is_equal_approx(initial,float(hit.remaining_j)+float(hit.translation_j)+float(hit.rotation_j)+float(hit.dissipatable_j)),"full energy ledger "+str(k))
		check(is_equal_approx(float(hit.allocated_j),float(hit.translation_j)+float(hit.rotation_j)+float(hit.dissipatable_j)),"allocated ledger "+str(k))
		check(is_equal_approx(float(hit.impulse_ns),m*float(hit.target_speed_m_s)) and is_equal_approx(float(hit.angular_impulse_nms),I*float(hit.target_omega_rad_s)),"linear and angular impulse "+str(k))
		check(is_equal_approx(float(hit.impulse_ns),23.0*(sqrt(2.0*initial/23.0)-sqrt(2.0*float(hit.remaining_j)/23.0))),"striker momentum loss "+str(k))
		var v:=Vector2(float(hit.target_speed_m_s),0.0)
		var omega:=float(hit.target_omega_rad_s)
		var rg:=sqrt(I/m)
		var whole:=R.passive_step(v,omega,rg,3.0,1.0)
		var first:=R.passive_step(v,omega,rg,3.0,0.25)
		var second:=R.passive_step(first.velocity_m_s,first.omega_rad_s,rg,3.0,0.75)
		check(Vector2(whole.displacement_m).is_equal_approx(first.displacement_m+second.displacement_m) and is_equal_approx(float(whole.turn_rad),float(first.turn_rad)+float(second.turn_rad)),"partition-independent motion "+str(k))
		check(Vector2(whole.velocity_m_s).is_equal_approx(second.velocity_m_s) and is_equal_approx(float(whole.omega_rad_s),float(second.omega_rad_s)),"partition-independent velocity "+str(k))
		check(float(whole.velocity_m_s.length_squared())+pow(rg*float(whole.omega_rad_s),2.0)<=float(v.length_squared())+pow(rg*omega,2.0)+0.00001,"passive braking dissipates "+str(k))
	print("Rigid contact reference checks: ",checks," failures: ",failures)
	quit(1 if failures>0 else 0)
