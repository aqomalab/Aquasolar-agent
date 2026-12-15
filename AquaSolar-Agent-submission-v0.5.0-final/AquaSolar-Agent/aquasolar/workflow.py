"""User-triggered task parsing, geocoding, map discovery and boundary measurements.

No Google API or scraping. Google URLs are reference searches opened by the user.
Nominatim is used only for explicit location searches, never autocomplete.
"""
import re
from urllib.parse import urlencode
from shapely.geometry import shape
from .science import area_m2, capacity, number

ALIASES = [('雪兰莪','Selangor','Malaysia'),('selangor','Selangor','Malaysia'),
 ('布城','Putrajaya','Malaysia'),('putrajaya','Putrajaya','Malaysia'),
 ('吉隆坡','Kuala Lumpur','Malaysia'),('kuala lumpur','Kuala Lumpur','Malaysia'),
 ('柔佛','Johor','Malaysia'),('johor','Johor','Malaysia'),('槟城','Penang','Malaysia'),
 ('penang','Penang','Malaysia'),('合肥','Hefei','China'),('hefei','Hefei','China'),
 ('巢湖','Chaohu','China'),('chaohu','Chaohu','China'),('杭州','Hangzhou','China'),
 ('hangzhou','Hangzhou','China'),('武汉','Wuhan','China'),('wuhan','Wuhan','China')]

def google_search(query):
    return 'https://www.google.com/maps/search/?'+urlencode({'api':1,'query':query})

# Annual-energy requests are turned into a starting capacity with this planning yield.
# Project assumption (kWh per kWp per year); the run then reports the modeled energy.
PLANNING_YIELD=1100
_MULT={'万':1e4,'亿':1e8}
_NUM=r'(?<![\d.])(\d+(?:,\d{3})*(?:\.\d+)?)\s*(万|亿)?\s*'

def _value(v,mult):
    return float(v.replace(',',''))*_MULT.get(mult or '',1)

def parse_targets(prompt):
    """Return (target MWp, target annual MWh). Energy units are read first so kWh is never taken as kW."""
    energy_units={'kwh':1e-3,'千瓦时':1e-3,'度电':1e-3,'度':1e-3,'mwh':1,'兆瓦时':1,'gwh':1e3,'吉瓦时':1e3}
    energies=[]
    for v,mult,unit in re.findall(_NUM+r'(kWh|MWh|GWh|千瓦时|兆瓦时|吉瓦时|度电|度)',prompt,re.I):
        if unit=='度' and not mult: continue  # a bare "度" may mean degrees; require 万度/亿度
        energies.append(_value(v,mult)*energy_units[unit.lower()])
    caps=[_value(v,mult)/(1000 if unit.lower().startswith('kw') or unit=='千瓦' else 1)
          for v,mult,unit in re.findall(_NUM+r'(MWp?|kWp?|兆瓦|千瓦)(?![hH时])',prompt,re.I)]
    if len(set(caps))>1: raise ValueError('Multiple capacities found. Specify one target capacity in the request')
    if len(set(energies))>1: raise ValueError('Multiple annual energy targets found. Specify one target in the request')
    if caps and energies: raise ValueError('Give either a capacity (MWp) or an annual energy target, not both')
    if caps: return number(caps[0],'target MWp',.001,10000),None
    if energies:
        mwh=number(energies[0],'annual energy MWh',1,1.1e7)
        return number(round(mwh/PLANNING_YIELD,3),'target MWp',.001,10000),mwh
    return None,None

def parse_task(raw):
    prompt=str(raw.get('prompt','')).strip()[:2000]
    if not prompt: raise ValueError('Enter a research request first')
    region=str(raw.get('region','')).strip()[:160]
    country=raw.get('country','Malaysia')
    if country not in ('China','Malaysia'): raise ValueError('Select China or Malaysia')
    if not region:
        for alias,name,nation in ALIASES:
            if alias in prompt.lower(): region,country=name,nation;break
    if not region:
        # Conservative extraction; all matches still require user location confirmation.
        patterns=[r'(?:在|位于)(.{2,30}?)(?:寻找|找|搜索|筛选|建设|的)',
                  r'\b(?:in|near|di|sekitar)\s+([A-Za-z][A-Za-z -]{1,60}?)(?=\s+(?:for|suitable|with|producing|generating|that|to|untuk|yang)\b|[,.!?]|$)']
        for pattern in patterns:
            match=re.search(pattern,prompt,re.I)
            if match:region=re.sub(r'(附近|周边|周围|一带|地区|境内|市区)+$','',match.group(1).strip()).strip() or match.group(1).strip();break
    target,energy=parse_targets(prompt)
    # Non-capacity constraints remain explicit review items; do not pretend to execute them.
    return {'prompt':prompt,'region':region,'country':country,'mode':'B' if target else 'A',
        'target_mwp':target,'target_energy_mwh':energy,'planning_yield_kwh_kwp':PLANNING_YIELD if energy else None,
        'target_understood':target is not None,'needs_region':not bool(region),'parser':'bounded multilingual rules; no LLM',
        'google_url':google_search(f'{region or prompt} lakes reservoirs'),
        'constraint_notice':'Only region and an explicit capacity or annual-energy target are parsed. Other conditions require manual evidence review.',
        'steps':['Confirm location and search window','Discover mapped waters or draw a boundary',
                 'Confirm boundaries and scenario assumptions','Calculate area, capacity and hourly energy','Review conclusions and missing evidence']}

def validate_window(raw):
    values=raw.get('bbox')
    if not isinstance(values,list) or len(values)!=4:raise ValueError('Study window must be [south, west, north, east]')
    s,w,n,e=[number(v,'coordinate',-180,180) for v in values]
    if not (-85<=s<n<=85 and -180<=w<e<=180) or n-s>1 or e-w>1:
        raise ValueError('Zoom in: search window must be no larger than 1 degree on each side')
    country=raw.get('country','Malaysia')
    if country=='Malaysia' and not (-1<=s<n<=9 and 98<=w<e<=120):raise ValueError('Window is outside Malaysia screening envelope')
    if country=='China' and not (18<=s<n<=54 and 73<=w<e<=135):raise ValueError('Window is outside China screening envelope')
    if country not in ('Malaysia','China'):raise ValueError('Select China or Malaysia')
    return [s,w,n,e]

def locate(plan,client):
    if plan['needs_region']:return []
    data,source=client.get('https://nominatim.openstreetmap.org/search',{
        'q':plan['region'],'countrycodes':'my' if plan['country']=='Malaysia' else 'cn',
        'format':'jsonv2','limit':5,'addressdetails':1})
    places=[]
    for p in data:
        # A geocoder bounding box is a search extent, NEVER a water boundary.
        south,north,west,east=map(float,p['boundingbox'])
        places.append({'name':p['display_name'],'lat':float(p['lat']),'lon':float(p['lon']),
            'bbox':[south,west,north,east],'source':source,'license':'© OpenStreetMap contributors, ODbL 1.0'})
    return places

def measure(raw):
    geometry=raw.get('geometry')
    if not isinstance(geometry,dict):raise ValueError('A polygon boundary is required')
    area=area_m2(geometry)
    fraction=number(raw.get('eligible_fraction',.5),'eligible fraction',.001,1)
    coverage=number(raw.get('coverage',.1),'coverage',.001,1)
    density=number(raw.get('density',100),'density',1,500)
    target=raw.get('target_mwp')
    cap=capacity(area*fraction,coverage,density)
    return {'area_m2':area,'scenario_capacity_mwp':cap,
        'target_fits_scenario':cap>=number(target,'target MWp',.001,10000) if target is not None else None,
        'formula':'mapped area × assumed eligible fraction × coverage × density / 1,000,000',
        'basis':'WGS84 ellipsoidal area; capacity is a scenario, not verified eligibility'}

def discover(raw,client):
    bbox=validate_window(raw)
    features,source=client.waterbodies(bbox)
    usable=[];skipped=0
    for feature in features:
        try:
            metrics=measure({'geometry':feature['geometry'],**{k:raw[k] for k in ('eligible_fraction','coverage','density','target_mwp') if k in raw}})
            g=shape(feature['geometry']);w,s,e,n=g.bounds
            # A lake that crosses the window is kept whole (never clipped) and flagged.
            feature['properties']['extends_beyond_window']=not (bbox[0]<=s and bbox[1]<=w and n<=bbox[2] and e<=bbox[3])
            method='OSM multipolygon relation' if feature['properties'].get('osm_type')=='multipolygon relation' else 'OSM closed way'
            feature['properties']['boundary_record']={'method':method,'retrieved_at':source.get('retrieved_at'),
                'snapshot':source.get('snapshot'),'query':source.get('query'),'sha256':source.get('sha256'),
                'review':'Pending user confirmation; not a seasonal stable-water boundary'}
            feature['properties']['preview']=metrics
            feature['properties']['google_url']=google_search(f"{feature['properties']['name']} {g.representative_point().y},{g.representative_point().x}")
            usable.append(feature)
        except (ValueError,TypeError,KeyError):skipped+=1
    return {'type':'FeatureCollection','features':usable,'source':source,'skipped':skipped,'bbox':bbox}
