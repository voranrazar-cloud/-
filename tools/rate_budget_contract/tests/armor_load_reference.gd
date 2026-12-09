extends SceneTree
const R=preload("res://engine/physics/armor_load_reference.gd")
var checks:=0
var failures:=0
func check(ok:bool,label:String)->void:
    checks+=1
    if not ok:
        failures+=1
        printerr("FAIL: ",label)
func _initialize()->void:
    var base:Dictionary=R.elastic_plate_pad(120.0,0.01,200.0e9,0.1,0.004,0.3,250.0e6,2.0e6,0.02,0.35)
    check(not base.is_empty(),"valid SI layer stack")
    if not base.is_empty():
        check(is_equal_approx(float(base.plate_elastic_work_j)+float(base.pad_elastic_work_j),120.0),"elastic work closes incident energy ledger")
        check(is_zero_approx(float(base.energy_residual_j)),"zero residual for conservative reference")
        check(float(base.peak_force_n)>0.0 and float(base.contact_pressure_pa)>0.0,"force and pressure derived from explicit area")
        check(float(base.plate_deflection_m)>0.0 and float(base.pad_compression_m)>0.0,"both layers deform")
        check(float(base.plate_bending_stress_pa)>0.0,"plate bending stress reported")
        check(base.has("plastic_work_j") and base.plastic_work_j==null,"yield is not silently converted to plastic work")
        check(base.has("fracture_work_j") and base.fracture_work_j==null,"fracture work remains unresolved")
    var low_yield:Dictionary=R.elastic_plate_pad(120.0,0.01,200.0e9,0.1,0.004,0.3,1.0,2.0e6,0.02,0.35)
    check(bool(low_yield.plate_yield_exceeded),"yield threshold is explicit")
    var narrow:Dictionary=R.elastic_plate_pad(120.0,0.001,200.0e9,0.1,0.004,0.3,250.0e6,2.0e6,0.02,0.35)
    check(float(narrow.contact_pressure_pa)>float(base.contact_pressure_pa),"smaller patch raises pressure")
    var thick:Dictionary=R.elastic_plate_pad(120.0,0.01,200.0e9,0.1,0.008,0.3,250.0e6,2.0e6,0.02,0.35)
    check(float(thick.plate_deflection_m)<float(base.plate_deflection_m),"thicker plate strip bends less")
    var soft_pad:Dictionary=R.elastic_plate_pad(120.0,0.01,200.0e9,0.1,0.004,0.3,250.0e6,0.5e6,0.02,0.35)
    check(float(soft_pad.pad_compression_m)>float(base.pad_compression_m),"softer pad compresses more")
    check(not bool(soft_pad.pad_linear_range_valid) or bool(base.pad_linear_range_valid),"linear range is exposed, not extrapolated invisibly")
    check(R.elastic_plate_pad(-1.0,0.01,200.0e9,0.1,0.004,0.3,250.0e6,2.0e6,0.02,0.35).is_empty(),"negative energy rejected")
    check(R.elastic_plate_pad(1.0,0.0,200.0e9,0.1,0.004,0.3,250.0e6,2.0e6,0.02,0.35).is_empty(),"zero contact area rejected")
    check(R.elastic_plate_pad(1.0,0.01,200.0e9,0.1,0.004,0.3,250.0e6,2.0e6,0.02,1.1).is_empty(),"invalid pad strain limit rejected")
    print("DEMO-01E armor load reference: ",checks," checks, ",failures," failures")
    quit(1 if failures else 0)
