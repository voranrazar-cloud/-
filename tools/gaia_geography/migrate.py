"""Migrate v14 ZIP to data-only v15. No generated images."""
from pathlib import Path
import argparse, io, json, zipfile, hashlib
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt

def migrate(archive,root,original=None):
    root=Path(root); data=root/'data'; data.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        raw=z.read('source.webp')
        if original: assert raw==Path(original).read_bytes(), 'Original map mismatch'
        (root/'source.webp').write_bytes(raw)
        def arr(n): return np.load(io.BytesIO(z.read(n+'.npy')),allow_pickle=False)
        def png(n): return np.array(Image.open(io.BytesIO(z.read(n+'.png'))))
        def save(n,a): np.save(data/(n+'.npy'),a,allow_pickle=False)
        surface=png('surface_class'); seal=png('seal_mask'); land=surface==1
        g=arr('gravity_g'); height=arr('land_elevation_km'); depth=arr('water_depth_km')
        save('surface_class',surface); save('seal_class',seal); save('gravity_g',g)
        # Signed substrate elevation. Water depth is relative to the old local water level,
        # not a measured common ocean datum; retain this limitation in metadata.
        save('substrate_km',np.where(land,height,-depth).astype('float32'))
        def extend(name,domain):
            a=arr(name); known=(a>0)&domain
            idx=distance_transform_edt(~known,return_distances=False,return_indices=True)
            result=a.copy(); missing=domain&~known; result[missing]=a[tuple(idx[:,missing])]; result[~domain]=0
            return result,known
        rock,rock_known=extend('lithotype_v14',land|(surface==2))
        marine,marine_known=extend('marine_substrate_scenario_v14',~land)
        save('land_lithotype_trial',rock); save('marine_lithotype_trial',marine)
        save('lithotype_provenance',rock_known.astype('uint8')+2*marine_known.astype('uint8'))
        # Retain useful scenario inputs, not old derived classifications or images.
        for n in ('temperature_mean_c_v10','temperature_amplitude_c_v10','precipitation_v10','precipitation_v11','pet_v11','wind_x_m_s_v11','wind_y_m_s_v11','flow_direction_d8','flow_accumulation_pixels','drainage_basin_id','geological_process_flags_v14','anomalous_material_trial_v14','water_pressure_gpa'):
            save(n,arr(n))
        for n in ('geology_registry_v14.json','geology_environment_registry_v13.json','geography_scale_registry_v10.json'):
            (data/n).write_bytes(z.read(n))
        meta={'version':'0.15','source_sha256':hashlib.sha256(raw).hexdigest(),'parent_archive':Path(archive).name,'shape_yx':list(g.shape),'projection':None,'mean_cell_area_km2_illustrative':18246000000000/g.size,'surface_classes':{'0':'water or unresolved','1':'visible land','2':'unresolved archipelago'},'seal_classes':{'0':'ordinary','1':'ring/antigravity support; vector unresolved','2':'island 10g vertical','3':'core 100g vertical'},'status':{'geology':'v14 scenario extended by nearest same-domain known candidate; not physical inference','atmosphere':'local hydrostatic reference scenario, no global pressure solution','hydrology':'legacy routing only; no new coupled solver','substrate_km':'signed relative to provisional water datum; negative land relief supported in local objects','time':'relative epoch; no absolute calendar anchor','archipelago':'land and marine candidates, geometry unresolved'},'legacy_archive_retained_separately':True}
        (data/'manifest.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8')
        assert np.array_equal(g,arr('gravity_g')) and np.array_equal(seal,png('seal_mask'))
        assert np.array_equal(np.load(data/'substrate_km.npy')[land],height[land])
        assert np.array_equal(-np.load(data/'substrate_km.npy')[~land],depth[~land])
        assert np.all(rock[land]>0) and np.all(marine[~land]>0)
        assert np.all(rock[rock_known]==arr('lithotype_v14')[rock_known])
        assert np.all(marine[marine_known]==arr('marine_substrate_scenario_v14')[marine_known])
        return {'land_filled':int((land&~rock_known).sum()),'marine_filled':int((~land&~marine_known).sum()),'archipelago_cells':int((surface==2).sum()),'core_cells':int((seal==3).sum()),'source_verified':bool(original),'migration_checks':'passed'}
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('archive'); p.add_argument('out'); p.add_argument('--original'); a=p.parse_args(); print(json.dumps(migrate(a.archive,a.out,a.original)))
