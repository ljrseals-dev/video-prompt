"""Offline camera heritage and optics utilities for PXL Director."""
from __future__ import annotations
import json, math
from pathlib import Path

CATALOG = Path(__file__).resolve().parent.parent / 'profiles' / 'camera_heritage_catalog.json'

def load_catalog(path=None):
    data=json.loads((Path(path) if path else CATALOG).read_text(encoding='utf-8'))
    if data.get('schema_version') != 1 or not isinstance(data.get('cameras'), list): raise ValueError('unsupported camera catalog')
    ids=[c.get('id') for c in data['cameras']]
    if any(not x for x in ids) or len(ids)!=len(set(ids)): raise ValueError('camera IDs must be unique')
    return data

def list_cameras(*, medium=None, use=None, year=None, catalog=None):
    data=catalog or load_catalog(); out=[]
    for c in data['cameras']:
        if medium and c['medium'].lower()!=medium.lower(): continue
        if use and use.lower() not in [x.lower() for x in c.get('use',[])]: continue
        if year is not None and not c['era_start']<=year<=c['era_end']: continue
        out.append(c)
    return out

def get_camera(camera_id, catalog=None):
    for c in (catalog or load_catalog())['cameras']:
        if c['id']==camera_id: return c
    raise KeyError(f'unknown camera: {camera_id}')

def period_profile(year, catalog=None):
    if not 1890<=year<=2100: raise ValueError('year must be between 1890 and 2100')
    data=catalog or load_catalog(); periods=[p for p in data['periods'] if p['start']<=year<=p['end']]
    ids=list(dict.fromkeys(cid for p in periods for cid in p['camera_ids']))
    return {'year':year,'periods':periods,'cameras':[get_camera(cid,data) for cid in ids], 'warning':'Curated shortlist, not exhaustive; verify exact model release and local availability.'}

def field_of_view(focal_length_mm, sensor_width_mm, sensor_height_mm):
    if min(focal_length_mm,sensor_width_mm,sensor_height_mm)<=0: raise ValueError('dimensions and focal length must be positive')
    return {axis:math.degrees(2*math.atan(size/(2*focal_length_mm))) for axis,size in [('horizontal_degrees',sensor_width_mm),('vertical_degrees',sensor_height_mm),('diagonal_degrees',math.hypot(sensor_width_mm,sensor_height_mm))]}

def camera_fov(camera_id, focal_length_mm, catalog=None):
    data=catalog or load_catalog(); c=get_camera(camera_id,data); w,h=c.get('sensor_width_mm'),c.get('sensor_height_mm')
    if w is None or h is None:
        fmt=data['sensor_formats'].get(c['sensor_format'])
        if not fmt: raise ValueError(f'sensor dimensions unknown for {camera_id}')
        w,h=fmt['width_mm'],fmt['height_mm']
    return field_of_view(focal_length_mm,w,h)

def nd_exposure_factor(stops):
    if not math.isfinite(stops) or stops<0: raise ValueError('ND stops must be finite and non-negative')
    return 2.0**stops

def compatible_mounts(camera_id, lens_mount, catalog=None):
    return lens_mount in get_camera(camera_id,catalog).get('mounts',[])

def build_rig(camera_id,lens_mount,*,accessories=None,filters=None,catalog=None):
    d=catalog or load_catalog(); camera=get_camera(camera_id,d)
    lenses=[x for x in d['lens_profiles'] if lens_mount in x.get('mounts',[])]
    if not lenses or not compatible_mounts(camera_id,lens_mount,d): raise ValueError(f'mount {lens_mount!r} is not catalog-compatible with {camera_id}')
    amap={x['id']:x for x in d['accessories']}; fmap={x['id']:x for x in d['filters']}; accessories=accessories or []; filters=filters or []
    ua=sorted(set(accessories)-amap.keys()); uf=sorted(set(filters)-fmap.keys())
    if ua or uf: raise ValueError(f'unknown rig components: accessories={ua}, filters={uf}')
    return {'camera':camera,'mount':lens_mount,'compatible_lens_profiles':lenses,'accessories':[amap[x] for x in accessories],'filters':[fmap[x] for x in filters],'validation':'Catalog-level only; exact physical fit requires part-level data.'}

def main(argv=None):
    import argparse
    p=argparse.ArgumentParser(prog='pxl2000 optics'); s=p.add_subparsers(dest='action',required=True)
    q=s.add_parser('cameras'); q.add_argument('--medium'); q.add_argument('--use'); q.add_argument('--year',type=int)
    q=s.add_parser('period'); q.add_argument('year',type=int)
    q=s.add_parser('camera'); q.add_argument('camera_id')
    for name in ('lenses','filters','accessories'): s.add_parser(name)
    q=s.add_parser('fov'); q.add_argument('--camera'); q.add_argument('--focal',type=float,required=True); q.add_argument('--sensor-width',type=float,default=36); q.add_argument('--sensor-height',type=float,default=24)
    q=s.add_parser('rig'); q.add_argument('--camera',required=True); q.add_argument('--mount',required=True); q.add_argument('--accessory',action='append',default=[]); q.add_argument('--filter',action='append',default=[])
    a=p.parse_args(argv); d=load_catalog()
    if a.action=='cameras': out=list_cameras(medium=a.medium,use=a.use,year=a.year,catalog=d)
    elif a.action=='period': out=period_profile(a.year,d)
    elif a.action=='camera': out=get_camera(a.camera_id,d)
    elif a.action in ('lenses','filters','accessories'): out=d['lens_profiles' if a.action=='lenses' else a.action]
    elif a.action=='fov': out=camera_fov(a.camera,a.focal,d) if a.camera else field_of_view(a.focal,a.sensor_width,a.sensor_height)
    else: out=build_rig(a.camera,a.mount,accessories=a.accessory,filters=a.filter,catalog=d)
    print(json.dumps(out,indent=2)); return 0
