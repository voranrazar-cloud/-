extends RefCounted
# DEMO-01E reference only: a simply-supported beam strip in series with a
# linear compression pad. SI units. Not a game damage multiplier or a plate
# fracture solver. The caller must supply the actual contact patch and
# independently sourced constitutive properties.
static func elastic_plate_pad(incident_j:float,contact_area_m2:float,
        plate_modulus_pa:float,plate_width_m:float,plate_thickness_m:float,
        plate_span_m:float,plate_yield_pa:float,
        pad_modulus_pa:float,pad_thickness_m:float,
        pad_linear_strain_limit:float)->Dictionary:
    for x in [incident_j,contact_area_m2,plate_modulus_pa,plate_width_m,
            plate_thickness_m,plate_span_m,plate_yield_pa,pad_modulus_pa,
            pad_thickness_m,pad_linear_strain_limit]:
        if not is_finite(x):return {}
    if incident_j<0.0 or contact_area_m2<=0.0 or plate_modulus_pa<=0.0:
        return {}
    if minf(plate_width_m,minf(plate_thickness_m,minf(plate_span_m,
            minf(plate_yield_pa,minf(pad_modulus_pa,pad_thickness_m)))))<=0.0:
        return {}
    if pad_linear_strain_limit<=0.0 or pad_linear_strain_limit>1.0:return {}
    # Euler-Bernoulli simply-supported beam, central point load:
    # I=b*t^3/12; k=48*E*I/L^3. Width is the modeled strip width.
    var second_m4:float=plate_width_m*pow(plate_thickness_m,3.0)/12.0
    var plate_k_n_m:float=48.0*plate_modulus_pa*second_m4/pow(plate_span_m,3.0)
    # Linear uniaxial pad compression: k=E*A/t.
    var pad_k_n_m:float=pad_modulus_pa*contact_area_m2/pad_thickness_m
    if not is_finite(plate_k_n_m) or not is_finite(pad_k_n_m) or minf(plate_k_n_m,pad_k_n_m)<=0.0:return {}
    var combined_k:float=1.0/(1.0/plate_k_n_m+1.0/pad_k_n_m)
    var total_deflection:float=sqrt(2.0*incident_j/combined_k)
    var peak_force:float=combined_k*total_deflection
    var plate_deflection:float=peak_force/plate_k_n_m
    var pad_compression:float=peak_force/pad_k_n_m
    var plate_work:float=0.5*plate_k_n_m*plate_deflection*plate_deflection
    var pad_work:float=0.5*pad_k_n_m*pad_compression*pad_compression
    var pressure:float=peak_force/contact_area_m2
    var bending_stress:float=3.0*peak_force*plate_span_m/(2.0*plate_width_m*plate_thickness_m*plate_thickness_m)
    var pad_strain:float=pad_compression/pad_thickness_m
    for x in [combined_k,total_deflection,peak_force,plate_deflection,pad_compression,
            plate_work,pad_work,pressure,bending_stress,pad_strain]:
        if not is_finite(x):return {}
    return {
        "incident_j":incident_j,"plate_elastic_work_j":plate_work,
        "pad_elastic_work_j":pad_work,"unallocated_j":incident_j-plate_work-pad_work,
        "energy_residual_j":incident_j-plate_work-pad_work,
        "peak_force_n":peak_force,"contact_pressure_pa":pressure,
        "plate_deflection_m":plate_deflection,"pad_compression_m":pad_compression,
        "pad_compressive_strain":pad_strain,"plate_bending_stress_pa":bending_stress,
        "plate_yield_exceeded":bending_stress>plate_yield_pa,
        "pad_linear_range_valid":pad_strain<=pad_linear_strain_limit,
        "plate_model":"simply_supported_central_load_beam_strip",
        "pad_model":"linear_uniaxial_compression",
        "plastic_work_j":null,"fracture_work_j":null,
        "limits":["no plastic constitutive curve","no fracture toughness or crack path",
            "no lateral pad confinement or densification","no transient contact force history",
            "no anatomical/tissue response or support reaction"]
    }
