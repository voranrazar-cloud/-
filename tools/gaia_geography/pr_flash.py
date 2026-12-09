"""Bounded two-fluid TP flash, independently implemented from RR and Michelsen.
No new material constants or automatic coupling to geography.
"""
import math
from pr_mixture import PengRobinsonMixture

def flash(model, temperature_k, pressure_pa, moles, max_iterations=300):
    if not isinstance(max_iterations,int) or max_iterations<1:
        raise ValueError("invalid iteration budget")
    if set(moles)!=set(model.ids) or any(not math.isfinite(n) or n<0 for n in moles.values()):
        raise ValueError("explicit nonnegative inventories required")
    if not all(math.isfinite(v) and v>0 for v in (temperature_k,pressure_pa)):
        raise ValueError("invalid TP")
    def unresolved(reason):
        return dict(status=reason, phase_equilibrium_solved=False, global_stability_proven=False,
                    vapor_fraction=None, liquid_moles=None, vapor_moles=None)
    try:
        total=math.fsum(moles.values())
        if not total:
            return unresolved("empty_inventory")
        ids=tuple(i for i in model.ids if moles[i]>0)
        z={i:moles[i]/total for i in ids}
        if any(v==0 for v in z.values()):
            return unresolved("outside_numeric_scope")
        # Remove exactly absent species from TPD simplex, not trace species.
        eos=PengRobinsonMixture(tuple(c for c in model.components if c.id in ids),
            {k:v for k,v in model.kij.items() if all(i in ids for i in k)})
        def state(w,phase):
            return eos.select_root(eos.state(temperature_k,pressure_pa,w),phase)
        feed=eos.state(temperature_k,pressure_pa,z)
        ref=eos.select_root(feed)
        if len(ids)==1:
            if len(feed.stable_roots)>1 and abs(feed.stable_roots[0].residual_gibbs_rt-feed.stable_roots[-1].residual_gibbs_rt)<1e-8:
                return unresolved("phase_fraction_underdetermined")
            return dict(status="homogeneous_pure_candidate", phase_equilibrium_solved=False,
                        global_stability_proven=False, vapor_fraction=None,
                        homogeneous_moles=dict(moles), root=ref)
        screen=eos.stability_screen(temperature_k,pressure_pa,z)
        def g(w,r):
            return math.fsum(w[i]*(math.log(w[i])+r.ln_phi[i]) for i in ids)
        g0=g(z,ref)
        wilson={c.id:math.log(c.critical_pressure_pa)-math.log(pressure_pa)+5.373*(1+c.acentric_factor)*(1-c.critical_temperature_k/temperature_k) for c in eos.components}
        seeds=[wilson]
        if "witness_composition" in screen:
            w=screen["witness_composition"]
            if all(w[i]>0 for i in ids):
                k={i:math.log(w[i])-math.log(z[i]) for i in ids}
                seeds.extend([k,{i:-k[i] for i in ids}])
        def solve(logk):
            for iteration in range(1,max_iterations+1):
                k={i:math.exp(logk[i]) for i in ids}
                if any(v<=0 or not math.isfinite(v) for v in k.values()):
                    return None
                def rr(b):
                    return math.fsum(z[i]*(k[i]-1)/((1-b)+b*k[i]) for i in ids)
                f0,f1=rr(0.),rr(1.)
                if f0<=0: b=0.
                elif f1>=0: b=1.
                else:
                    lo,hi=0.,1.
                    for _ in range(80):
                        mid=(lo+hi)/2
                        if rr(mid)>0: lo=mid
                        else: hi=mid
                    b=(lo+hi)/2
                x={i:z[i]/((1-b)+b*k[i]) for i in ids}
                y={i:k[i]*x[i] for i in ids}
                sx,sy=math.fsum(x.values()),math.fsum(y.values())
                x={i:x[i]/sx for i in ids}; y={i:y[i]/sy for i in ids}
                if any(x[i]<=0 or y[i]<=0 for i in ids): return None
                l,v=state(x,"liquid"),state(y,"vapor")
                target={i:l.ln_phi[i]-v.ln_phi[i] for i in ids}
                error=max(abs(math.log(x[i])-math.log(y[i])+target[i]) for i in ids)
                if error<1e-9 and 0<b<1:
                    if max(abs(x[i]-y[i]) for i in ids)<1e-7 or v.molar_volume_m3_mol<=l.molar_volume_m3_mol*(1+1e-7):
                        return None
                    lm={i:total*((1-b)*x[i]) if i in ids else 0. for i in model.ids}
                    vm={i:total*(b*y[i]) if i in ids else 0. for i in model.ids}
                    if any(not math.isclose(math.fsum((lm[i],vm[i])),moles[i],rel_tol=1e-9,abs_tol=0.) for i in model.ids): return None
                    if any(lm[i]==0 or vm[i]==0 for i in ids): return None
                    dg=(1-b)*g(x,l)+b*g(y,v)-g0
                    if dg>=-1e-12: return None
                    checks=[eos.stability_screen(temperature_k,pressure_pa,x,"liquid"),
                            eos.stability_screen(temperature_k,pressure_pa,y,"vapor")]
                    if any(c["status"]!="no_negative_tpd_in_multistart_screen" for c in checks): return None
                    return dict(status="two_phase_screened",phase_equilibrium_solved=True,
                         global_stability_proven=False,vapor_fraction=b,liquid_moles=lm,vapor_moles=vm,
                         liquid_composition={i:x.get(i,0.) for i in model.ids},
                         vapor_composition={i:y.get(i,0.) for i in model.ids},
                         max_log_fugacity_residual=error,delta_gibbs_rt=dg,iterations=iteration,
                         stability_checks=checks)
                logk={i:0.5*logk[i]+0.5*target[i] for i in ids}
            return None
        candidates=[]
        for seed in seeds:
            try:
                result=solve(seed)
                if result: candidates.append(result)
            except ArithmeticError:
                continue
        if candidates: return min(candidates,key=lambda c:c["delta_gibbs_rt"])
        if screen["status"]=="no_negative_tpd_in_multistart_screen":
            return dict(status="homogeneous_screened_candidate", phase_equilibrium_solved=False,
                        global_stability_proven=False,vapor_fraction=None,
                        homogeneous_moles=dict(moles),root=ref,stability=screen)
        return unresolved("phase_split_unresolved")
    except ArithmeticError:
        return unresolved("outside_numeric_scope")
