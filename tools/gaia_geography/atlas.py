"""Read-only local atlas: direct NPY rendering and on-demand scenario queries."""
from __future__ import annotations
import argparse, io, json, math, webbrowser
from dataclasses import asdict
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
import numpy as np
from PIL import Image
from world import World
from ecology import generated_facts, load_profiles, assess
from resources import family_materials

ROOT=Path(__file__).resolve().parent
# Label, units, display transform, bounds. Bounds are visualization choices only.
LAYERS={
 'source':('Авторская карта','','original',0,1),
 'surface_class':('Тип поверхности','код','category',0,2),
 'seal_class':('Печать','код','category',0,3),
 'gravity_g':('Гравитация','g','gravity',0,100),
 'substrate_km':('Высота / глубина','км','relief',-970,100),
 'temperature_mean_c_v10':('Средняя температура v0.10','°C','linear',-30,30),
 'temperature_amplitude_c_v10':('Амплитуда температуры v0.10','°C','linear',0,22),
 'precipitation_v10':('Осадки v0.10','мм','linear',0,3000),
 'precipitation_v11':('Осадки v0.11','мм','linear',0,1900),
 'pet_v11':('Потенциальная эвапотранспирация v0.11','мм','linear',0,1700),
 'wind_x_m_s_v11':('Ветер X v0.11','м/с','linear',-18,18),
 'wind_y_m_s_v11':('Ветер Y v0.11','м/с','linear',-10,10),
 'water_pressure_gpa':('Давление воды: прежняя оценка','ГПа','log',0,32),
 'drainage_basin_id':('Адрес бассейна стока','ID','category',0,2179493),
 'flow_direction_d8':('Направление стока D8','код','category',0,255),
 'flow_accumulation_pixels':('Накопление стока','ячейки','log',0,7151),
 'land_lithotype_trial':('Кандидат породы суши','код','category',0,20),
 'marine_lithotype_trial':('Кандидат морского субстрата','код','category',0,6),
 'lithotype_provenance':('Происхождение геологических данных','битовая маска','category',0,3),
 'geological_process_flags_v14':('Геологические процессы','битовая маска','category',0,255),
 'anomalous_material_trial_v14':('Кандидаты аномальных материалов v0.14','код','category',0,4),
 'planar_count':('Брамфатура: число связей (выборка)','связи','procedural',0,10),
 'detail_relief':('Рельеф: детализация (выборка)','км','procedural',-970,100),
}
UNKNOWN=(91,91,104)
PALETTE=np.array([[37,58,100],[64,128,175],[125,192,185],[237,219,147],[185,77,74]],dtype=float)

def json_bytes(obj): return json.dumps(obj,ensure_ascii=False,allow_nan=False).encode('utf-8')
def palette(t):
    p=np.clip(t,0,1)*(len(PALETTE)-1); i=np.minimum(p.astype(int),len(PALETTE)-2); f=(p-i)[...,None]
    return (PALETTE[i]*(1-f)+PALETTE[i+1]*f).astype(np.uint8)
def colors(a, mode, lo, hi):
    a=np.asarray(a); ok=np.isfinite(a); b=np.where(ok,a,0).astype(float)
    if mode=='category':
        k=b.astype(np.uint64); rgb=np.stack([55+(k*73)%190,55+(k*127)%190,55+(k*181)%190],axis=-1).astype(np.uint8)
    elif mode=='gravity':
        # preserve contrast around 1g without hiding the extreme tail
        rgb=palette(np.interp(b,[0,.3,.7,1,1.3,3,10,100],[0,.10,.26,.45,.60,.75,.9,1]))
    elif mode=='relief':
        rgb=palette(np.interp(b,[-970,-100,-10,-1,0,1,5,20,100],[0,.08,.19,.3,.45,.55,.69,.83,1]))
    else:
        t=np.log1p(np.maximum(0,b))/math.log1p(hi) if mode=='log' else (b-lo)/(hi-lo)
        rgb=palette(t)
    rgb[~ok]=UNKNOWN
    return rgb

def png(rgb):
    out=io.BytesIO(); Image.fromarray(rgb,'RGB').save(out,format='PNG'); return out.getvalue()

class Atlas:
    def __init__(self,root=ROOT):
        self.world=World(root); self.g=self.world.anomaly_generator(); self.h,self.w=self.world.manifest['shape_yx']
        self.profiles=load_profiles(self.world.root/'data/ecology_profiles_v27.json')
        self.material_families=json.loads((self.world.root/'data/resource_profiles_v26.json').read_text(encoding='utf8'))['family_materials']
        self.rocks=json.loads((self.world.root/'data/geology_registry_v14.json').read_text(encoding='utf8'))['geodiversity_v14']
        self.base_png=lru_cache(maxsize=3)(self._base_png)
    def metadata(self):
        labels={'surface_class':self.world.manifest['surface_classes'],'seal_class':self.world.manifest['seal_classes'], 'land_lithotype_trial':self.rocks['lithotypes'],'marine_lithotype_trial':self.rocks['marine_substrate_types'],'anomalous_material_trial_v14':self.rocks['trial_profiles'], 'lithotype_provenance':{'0':'candidate extension or not applicable','1':'land original v14','2':'marine original v14','3':'both original v14'}}
        return {'version':self.world.manifest['version'],'width':self.w,'height':self.h,'projection':None,'layers':[{'id':k,'label':v[0],'unit':v[1],'mode':v[2],'lo':v[3],'hi':v[4],'categories':labels.get(k),'status':'author source' if k=='source' else 'sampled procedural scenario' if v[2]=='procedural' else 'stored raster; see manifest'} for k,v in LAYERS.items()]}
    def _base_png(self,key):
        _,_,mode,lo,hi=LAYERS[key]
        if mode in ('original','procedural'): raise ValueError('not a numeric raster')
        return png(colors(self.world.field(key),mode,lo,hi))
    def bounds(self,b):
        x,y,X,Y=b
        if not all(math.isfinite(v) for v in b) or not (0<=x<X<=self.w and 0<=y<Y<=self.h): raise ValueError('invalid viewport')
    def sample_layer(self,key,b,z,year,n=48):
        self.bounds(b)
        if key not in ('planar_count','detail_relief') or not 8<=n<=64 or not all(math.isfinite(v) for v in (z,year)): raise ValueError('invalid sampled layer query')
        x,y,X,Y=b; arr=np.empty((n,n));
        for j in range(n):
            for i in range(n):
                xx=x+(X-x)*(i+.5)/n; yy=y+(Y-y)*(j+.5)/n
                arr[j,i]=len(self.g.bramfatura.at(xx,yy,z,year)['manifestations']) if key=='planar_count' else self.g.at(xx,yy,z,year)['anomaly_generation']['scenario_surface_with_anomalies_km']
        return png(colors(arr,'linear' if key=='planar_count' else 'relief',0,10))
    def inspect(self,x,y,z,year):
        r=self.g.at(x,y,z,year); a=r['anomaly_generation']; p=r['bramfatura']; f=r['fields']; i,j=r['anchor_xy']
        raw={k:self.g.source._value(k,i,j) for k in LAYERS if k not in ('source','planar_count','detail_relief')}
        facts=generated_facts(self.g,x,y,z,year)
        return {'point':r,'raw_fields':raw,'planar_names':{m['source_id']:self.g.bramfatura.catalog.by_id[m['source_id']].name_ru for m in p['manifestations']},'materials':self.g.material_assessment(r,family_materials=self.material_families),'ecology':[{**assess(v,facts),'description':v.description} for v in self.profiles.values()], 'facts':{k:asdict(v) for k,v in facts.items()}, 'resource_mass_kg':None,'population':None}
    def vertical(self,x,y,z0,z1,year,n=33):
        if not all(math.isfinite(v) for v in (x,y,z0,z1,year)) or not z0<z1 or not 2<=n<=65: raise ValueError('invalid vertical interval')
        rows=[]
        for z in np.linspace(z0,z1,n):
            r=self.g.at(x,y,float(z),year); a=r['anomaly_generation']; p=r['bramfatura']; g=a['scenario_gravity_vector_g']
            rows.append({'z_km':float(z),'surface_km':a['scenario_surface_with_anomalies_km'],'gravity_g':None if g is None else math.hypot(*g),'medium_prior':a['medium_prior'],'planar_count':len(p['manifestations']),'planar_sources':[m['source_id'] for m in p['manifestations']],'anomaly_ids':[m['id'] for m in a['features']], 'pressure_pa':None})
        return {'samples':rows,'status':'sampled vertical scenario; pressure and phase not inferred','year':year,'projection':None}

def server(atlas,port=0):
    class Handler(BaseHTTPRequestHandler):
        def reply(self,code,typ,data):
            self.send_response(code); self.send_header('Content-Type',typ); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.end_headers(); self.wfile.write(data)
        def do_GET(self):
            try:
                url=urlsplit(self.path); q=parse_qs(url.query); get=lambda k,d=None:q.get(k,[d])[0]; num=lambda k,d=0:float(get(k,d))
                path=url.path
                if path=='/': return self.reply(200,'text/html; charset=utf-8',(ROOT/'atlas.html').read_bytes())
                if path=='/source.webp': return self.reply(200,'image/webp',(atlas.world.root/'source.webp').read_bytes())
                if path=='/api/meta': data=atlas.metadata()
                elif path=='/api/layer': return self.reply(200,'image/png',atlas.base_png(get('id')))
                elif path=='/api/sample': return self.reply(200,'image/png',atlas.sample_layer(get('id'),tuple(num(k) for k in ('x','y','X','Y')),num('z'),num('year'),int(get('n',48))))
                elif path=='/api/point': data=atlas.inspect(num('x'),num('y'),num('z'),num('year'))
                elif path=='/api/vertical': data=atlas.vertical(num('x'),num('y'),num('z0'),num('z1'),num('year'),int(get('n',33)))
                else: return self.reply(404,'application/json',json_bytes({'error':'unknown route'}))
                return self.reply(200,'application/json',json_bytes(data))
            except (ValueError,KeyError,OverflowError,IndexError) as e:
                return self.reply(400,'application/json',json_bytes({'error':str(e)}))
    return HTTPServer(('127.0.0.1',port),Handler)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--port',type=int,default=8765); p.add_argument('--no-browser',action='store_true'); a=p.parse_args()
    s=server(Atlas(),a.port); url=f'http://127.0.0.1:{s.server_port}/'; print(url,flush=True)
    if not a.no_browser: webbrowser.open(url)
    try: s.serve_forever()
    except KeyboardInterrupt: pass
    finally: s.server_close()
