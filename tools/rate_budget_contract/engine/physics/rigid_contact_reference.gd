extends RefCounted
# Reference model: homogeneous rectangular body rotating about a fixed grip.
# SI only. This is not a joint, actuator, armor or fracture solver.
static func prism_about_grip(mass_kg:float,length_m:float,width_m:float,grip_fraction:float,contact_fraction:float)->Dictionary:
	for x in [mass_kg,length_m,width_m,grip_fraction,contact_fraction]:
		if not is_finite(x):return {}
	if mass_kg<=0.0 or length_m<=0.0 or width_m<=0.0 or grip_fraction<0.0 or contact_fraction>1.0 or contact_fraction<=grip_fraction:return {}
	var r:float=(contact_fraction-grip_fraction)*length_m
	var offset:float=(grip_fraction-0.5)*length_m
	var inertia:float=mass_kg*((length_m*length_m+width_m*width_m)/12.0+offset*offset)
	var effective:float=inertia/(r*r)
	if not is_finite(inertia) or not is_finite(effective) or inertia<=0.0 or effective<=0.0:return {}
	return {"radius_m":r,"inertia_kg_m2":inertia,"effective_mass_kg":effective}

# Necessary constant-torque reference from rest, not an available muscle torque.
# Acceleration arc is supplied explicitly, never inferred from recovery time.
static func required_motion(inertia:float,radius:float,speed:float,arc_rad:float)->Dictionary:
	for x in [inertia,radius,speed,arc_rad]:
		if not is_finite(x):return {}
	if inertia<=0.0 or radius<=0.0 or speed<0.0 or arc_rad<=0.0:return {}
	var omega:=speed/radius
	var energy:=0.5*inertia*omega*omega
	var torque:=energy/arc_rad
	var time_s:=2.0*arc_rad/omega if omega>0.0 else 0.0
	for x in [omega,energy,torque,time_s]:
		if not is_finite(x):return {}
	return {"omega_rad_s":omega,"energy_j":energy,"constant_torque_nm":torque,"acceleration_s":time_s,"angular_momentum_kg_m2_s":inertia*omega}

# Upper bound under independently declared torque, work, time, travel and speed.
# Does not assert the simultaneous availability of all budgets at the joint.
static func bounded_motion(inertia:float,radius:float,torque_nm:float,work_j:float,time_s:float,arc_rad:float,speed_cap_m_s:float)->Dictionary:
	for x in [inertia,radius,torque_nm,work_j,time_s,arc_rad,speed_cap_m_s]:
		if not is_finite(x):return {}
	if inertia<=0.0 or radius<=0.0 or minf(torque_nm,minf(work_j,minf(time_s,minf(arc_rad,speed_cap_m_s))))<0.0:return {}
	var alpha:=torque_nm/inertia
	var omega:=minf(speed_cap_m_s/radius,minf(alpha*time_s,minf(sqrt(2.0*alpha*arc_rad),sqrt(2.0*work_j/inertia))))
	var energy:=0.5*inertia*omega*omega
	if not is_finite(energy) or not is_finite(omega):return {}
	return {"speed_m_s":omega*radius,"omega_rad_s":omega,"energy_j":energy}

# Scalar normal collision reference for two free translating/equivalent masses.
# Positive speed is in the common contact-normal direction. No adhesion.
# A fixed support or a coupled body needs a different constraint model.
static func normal_collision(m1:float,m2:float,v1:float,v2:float,restitution:float)->Dictionary:
	for x in [m1,m2,v1,v2,restitution]:
		if not is_finite(x):return {}
	if m1<=0.0 or m2<=0.0 or restitution<0.0 or restitution>1.0:return {}
	var closing:=maxf(0.0,v1-v2)
	var reduced:=1.0/(1.0/m1+1.0/m2)
	var impulse:float=(1.0+restitution)*reduced*closing
	var loss:float=0.5*reduced*closing*closing*(1.0-restitution*restitution)
	var u1:=v1-impulse/m1
	var u2:=v2+impulse/m2
	for x in [impulse,loss,u1,u2]:
		if not is_finite(x):return {}
	return {"impulse_ns":impulse,"v1_after_m_s":u1,"v2_after_m_s":u2,"dissipatable_j":loss}

# Allocate a finite incident budget using an explicitly supplied contact
# fraction. The fraction is a caller-owned approximation, not a contact law.
# Allocated work includes unresolved channels; it is not measured fracture work.
static func partition_energy(incident_j:float,fraction:float)->Dictionary:
	if not is_finite(incident_j) or incident_j<0.0 or not is_finite(fraction) or fraction<0.0 or fraction>1.0:return {}
	var allocated:=incident_j*fraction
	return {"incident_j":incident_j,"allocated_j":allocated,"remaining_j":incident_j-allocated}

# Isolated stationary recipient with a planar rotational degree of freedom.
# Explicit normal-equivalent striker energy, perfectly inelastic normal
# reference; no support reaction, actual pressure or layer work implied.
static func stationary_contact(striker_kg:float,target_kg:float,target_inertia:float,lever_m:float,incident_j:float)->Dictionary:
	for x in [striker_kg,target_kg,target_inertia,lever_m,incident_j]:
		if not is_finite(x):return {}
	if striker_kg<=0.0 or target_kg<=0.0 or target_inertia<=0.0 or incident_j<0.0:return {}
	var inverse_mass:=1.0/target_kg+lever_m*lever_m/target_inertia
	if not is_finite(inverse_mass) or inverse_mass<=0.0:return {}
	var target_equivalent:=1.0/inverse_mass
	var speed:=sqrt(2.0*incident_j/striker_kg)
	var result:=normal_collision(striker_kg,target_equivalent,speed,0.0,0.0)
	if result.is_empty():return {}
	var impulse:=float(result.impulse_ns)
	var translation:=impulse*impulse/(2.0*target_kg)
	var angular_momentum:=impulse*lever_m
	var rotation:=angular_momentum*angular_momentum/(2.0*target_inertia)
	var remaining:=0.5*striker_kg*pow(float(result.v1_after_m_s),2.0)
	var dissipatable:=float(result.dissipatable_j)
	for x in [translation,rotation,remaining,dissipatable,angular_momentum]:
		if not is_finite(x):return {}
	return {"incident_j":incident_j,"allocated_j":maxf(0.0,incident_j-remaining),"remaining_j":remaining,
		"impulse_ns":impulse,"angular_impulse_nms":angular_momentum,
		"target_speed_m_s":impulse/target_kg,"target_omega_rad_s":angular_momentum/target_inertia,
		"translation_j":translation,"rotation_j":rotation,"dissipatable_j":dissipatable}

# Explicit generalized braking reference: one common speed scale for
# translation and rotation. The caller supplies the braking acceleration
# and radius of gyration. No independent full friction budgets per axis.
static func passive_step(velocity:Vector2,omega:float,gyration_m:float,brake_m_s2:float,dt:float)->Dictionary:
	if not velocity.is_finite():return {}
	for x in [omega,gyration_m,brake_m_s2,dt]:
		if not is_finite(x):return {}
	if gyration_m<=0.0 or brake_m_s2<=0.0 or dt<0.0:return {}
	var speed:=sqrt(float(velocity.length_squared())+pow(gyration_m*omega,2.0))
	if not is_finite(speed):return {}
	if speed<=0.0:return {"velocity_m_s":Vector2.ZERO,"omega_rad_s":0.0,"displacement_m":Vector2.ZERO,"turn_rad":0.0}
	var elapsed:=minf(dt,speed/brake_m_s2)
	var ratio:=maxf(0.0,1.0-brake_m_s2*elapsed/speed)
	var integral:=elapsed*(1.0+ratio)*0.5
	return {"velocity_m_s":velocity*ratio,"omega_rad_s":omega*ratio,
		"displacement_m":velocity*integral,"turn_rad":omega*integral}
