/* Explicit human confirmation separates search bounds, water polygons and eligibility. */
let mapContext=null;
(() => {
 let map=null, shapes=null, outline=null, draftLayer=null, drawing=false, vertices=[], features=[], selected=new Set(), plan=null, chosen=null, searchBounds=null, busy=false;
 const message=(text,isError=false)=>{const m=$('workflow-message');m.textContent=text;m.classList.toggle('workflow-error',isError);};
 const say=(en,zh,ms)=>({'zh-CN':zh,ms}[document.documentElement.lang]||en);
 const friendly=e=>/Provider HTTP (429|5\d\d)|timed out|Timeout|Failed to fetch|Overpass\) servers are busy/i.test(e.message||'')?say('The public map service (OpenStreetMap) is busy right now ('+e.message+'). Nothing was calculated or invented. Wait about 30 seconds, then press the same button again.','公共地图服务（OpenStreetMap）暂时繁忙（'+e.message+'）。没有计算或编造任何结果。请等约 30 秒后再按一次同一个按钮。','Perkhidmatan peta awam (OpenStreetMap) sedang sibuk ('+e.message+'). Tiada apa-apa dikira atau direka. Tunggu kira-kira 30 saat, kemudian tekan butang yang sama sekali lagi.'):e.message;
 const currentScenario=()=>({eligible_fraction:Number($('a-eligible_fraction').value),coverage:Number($('a-coverage').value),density:Number($('a-density').value),target_mwp:$('mode').value==='B'?Number($('target').value):null});
 function resetApplication(){mapContext=null;$('boundary-confirm').checked=false;}
 function resetCandidates(){features=[];selected.clear();shapes?.clearLayers();$('water-choices').innerHTML='';resetApplication();}
 async function action(button,fn){if(busy)return;busy=true;button.disabled=true;message('Working on your map request...');try{await fn();}catch(e){message(friendly(e),true);}finally{busy=false;button.disabled=false;}}
 function initMap(){
  $('map-stage').hidden=false;
  if(!map){
   map=L.map('discovery-map',{scrollWheelZoom:false,doubleClickZoom:false}).setView([2.95,101.7],12);
   L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',updateWhenIdle:true,keepBuffer:1}).addTo(map).on('tileerror',()=>{$('draw-message').textContent='Basemap tiles could not load. Do not trace unseen shorelines; retry or import a licensed boundary.';});
   shapes=L.layerGroup().addTo(map);
   map.on('click',e=>{if(drawing){vertices.push([e.latlng.lng,e.latlng.lat]);showDraft();}});
  }
  map.invalidateSize();
 }
 function chooseLocation(index){
  if(busy)return;
  if(drawing)$('draw-cancel').onclick();
  chosen=plan.locations[index];resetCandidates();initMap();
  const b=chosen.bbox,large=b[2]-b[0]>.6||b[3]-b[1]>.6;
  const box=large?[chosen.lat-.12,chosen.lon-.12,chosen.lat+.12,chosen.lon+.12]:b;
  map.fitBounds([[box[0],box[1]],[box[2],box[3]]],{maxZoom:15,padding:[15,15]});
  if(map.getZoom()<13)map.setView([chosen.lat,chosen.lon],13,{animate:false});
  $('region').value=chosen.name;$('country').value=plan.country;$('task-country').value=plan.country;
  $('prompt').value=plan.prompt;$('mode').value=plan.mode;$('mode').onchange();
  if(plan.target_mwp!==null)$('target').value=plan.target_mwp;
  document.querySelectorAll('[data-location]').forEach(b=>b.setAttribute('aria-pressed',String(Number(b.dataset.location)===index)));
  message('Location confirmed. Adjust the map, then search water bodies. Large regions are searched one small window at a time.');
 }
 const targetNote=p=>{const n=v=>Number(v).toLocaleString('en-US',{maximumFractionDigits:3});
  if(p.target_energy_mwh)return say(`Target understood: ${n(p.target_energy_mwh)} MWh of electricity per year. Converted to a starting size of ${n(p.target_mwp)} MWp with a planning yield of ${n(p.planning_yield_kwh_kwp)} kWh per kWp per year (project assumption). The assessment then reports the modeled energy for this location.`,`已理解目标：每年发电 ${n(p.target_energy_mwh)} MWh（${n(p.target_energy_mwh/10)} 万千瓦时）。按每 kWp 每年 ${n(p.planning_yield_kwh_kwp)} kWh 的规划产出（项目假设）换算为起始规模 ${n(p.target_mwp)} MWp。评估完成后会给出该地点的模拟发电量。`,`Sasaran difahami: ${n(p.target_energy_mwh)} MWh elektrik setahun. Ditukar kepada saiz permulaan ${n(p.target_mwp)} MWp dengan hasil perancangan ${n(p.planning_yield_kwh_kwp)} kWh per kWp setahun (andaian projek). Penilaian kemudian melaporkan tenaga yang dimodelkan untuk lokasi ini.`);
  if(p.target_mwp!==null)return say(`Target understood: ${n(p.target_mwp)} MWp.`,`已理解目标：装机 ${n(p.target_mwp)} MWp。`,`Sasaran difahami: ${n(p.target_mwp)} MWp.`);
  return say('No capacity or annual-energy target was found, so this will be a regional screening (Mode A). To size a project, write for example "5 MWp" or "30 million kWh per year".','没有识别到装机容量或年发电量目标，所以将按区域普查（模式 A）进行。如果要按项目规模评估，请写明例如"5 MWp"或"每年 3000 万千瓦时"。','Tiada sasaran kapasiti atau tenaga tahunan ditemui, jadi ini saringan wilayah (Mod A). Untuk saiz projek, tulis contohnya "5 MWp" atau "30 juta kWh setahun".');};
 $('plan-task').onclick=()=>action($('plan-task'),async()=>{
  if(!token)throw new Error('Application is still loading. Try again shortly.');
  const next=await api('/api/map/plan',{prompt:$('task-request').value,region:$('task-region').value,country:$('task-country').value});
  plan=next;chosen=null;resetCandidates();$('map-stage').hidden=true;
  $('google-region').href=plan.google_url;$('google-region').hidden=false;
  $('location-choices').innerHTML=plan.locations.map((p,i)=>`<button type="button" class="location-choice secondary" data-location="${i}" aria-pressed="false"><span data-original>${esc(p.name)}</span></button>`).join('');
  document.querySelectorAll('[data-location]').forEach(b=>b.onclick=()=>chooseLocation(Number(b.dataset.location)));
  if(plan.needs_region)message('Location could not be extracted. Enter a location name in the override field and try again.');
  else if(!plan.locations.length)message('No location match returned. Refine the location name or use the existing coordinate and GeoJSON inputs below. '+(plan.location_error||''));
  else message(say('Choose the matching location below. A place bounding box is not a lake boundary.','请从下方选择正确地点。地点显示范围不是湖泊边界。','Pilih lokasi yang sepadan di bawah. Kotak lokasi bukan sempadan tasik.')+'\n'+targetNote(plan));
 });
 function displayFeatures(){
  shapes.clearLayers();
  features.forEach(f=>{
   const id=f.properties.id;
   const layer=L.geoJSON(f,{style:{color:selected.has(id)?'#087e76':'#b58025',weight:selected.has(id)?4:2,fillOpacity:.25}}).addTo(shapes);
   layer.on('click',()=>{if(drawing)return;toggle(id);const m=f.properties.preview;const on=selected.has(id),nm=f.properties.name,ha=fmt(m.area_m2/10000),cap=fmt(m.scenario_capacity_mwp,3);message(say(`${on?'Selected':'Removed'}: ${nm} (${ha} ha, limit ${cap} MWp). ${selected.size} selected.`,`${on?'已选择':'已取消'}：${nm}（${ha} 公顷，上限 ${cap} MWp）。共选 ${selected.size} 个。`,`${on?'Dipilih':'Dibuang'}: ${nm} (${ha} ha, had ${cap} MWp). ${selected.size} dipilih.`));});
   const label=document.createElement('span');label.textContent=f.properties.name;layer.bindTooltip(label);
  });
  $('water-choices').innerHTML=features.length?features.map((f,i)=>{const p=f.properties,m=p.preview;return `<div class="water-choice"><label class="check"><input type="checkbox" data-water="${i}" ${selected.has(p.id)?'checked':''}><span data-original>${esc(p.name)}</span></label><div><span>Mapped water area</span>: ${fmt(m.area_m2/10000)} ha · <span>Scenario capacity limit</span>: ${fmt(m.scenario_capacity_mwp,3)} MWp</div>${m.target_fits_scenario!==null?`<p class="hint">${m.target_fits_scenario?'Target fits the assumed-area scenario; suitability unverified.':'Target exceeds the current area scenario'}</p>`:''}${p.protected_area?`<p class="protected-note"><b>Excluded</b> · <span>Inside a mapped protected or heritage area</span>: ${esc(p.protected_area.name)} (${esc(p.protected_area.kind)})</p>`:''}${p.protected_check==='unavailable'?'<p class="hint">Protected-area check unavailable this time.</p>':''}${String(p.name).startsWith('Unnamed water')&&(p.water_type||'unknown')==='unknown'?'<p class="hint">Name and type not recorded in OpenStreetMap: confirm on a satellite map that this is open water.</p>':''}${p.extends_beyond_window?'<p class="hint">Extends beyond the search box; full boundary kept.</p>':''}<a href="${esc(p.google_url)}" target="_blank" rel="noopener noreferrer">Open this water body in Google Maps</a><small data-original>${esc(p.boundary_record?.method||'Imported boundary')}</small></div>`;}).join(''):'<p>No complete water boundaries found. Zoom or move the map, draw a boundary, or import GeoJSON. No area has been invented.</p>';
  document.querySelectorAll('[data-water]').forEach(box=>box.onchange=()=>toggle(features[Number(box.dataset.water)].properties.id));
 }
 function toggle(id){selected.has(id)?selected.delete(id):selected.add(id);resetApplication();displayFeatures();}
 $('discover-map').onclick=()=>action($('discover-map'),async()=>{
  if(!chosen)throw new Error('Confirm a location first');
  const b=map.getBounds();const bbox=[b.getSouth(),b.getWest(),b.getNorth(),b.getEast()];
  const collection=await api('/api/map/discover',{bbox,country:plan.country,...currentScenario()});
  resetCandidates();features=collection.features.slice().sort((a,b)=>(!!a.properties.protected_area-!!b.properties.protected_area)||((b.properties.preview?.area_m2||0)-(a.properties.preview?.area_m2||0)));searchBounds=bbox;
  if(outline)map.removeLayer(outline);outline=L.rectangle([[bbox[0],bbox[1]],[bbox[2],bbox[3]]],{color:'#607d8b',weight:1,fill:false,dashArray:'5 5',interactive:false}).addTo(map);
  displayFeatures();const n=features.length;message(n?say(`Search finished: ${n} water bodies, largest first. Tick one below or click it on the map. Multi-part lakes and reservoirs are included; a water body that extends beyond the box is kept whole, never cut. Open or invalid boundaries are omitted.`,`搜索完成：找到 ${n} 个水体，按面积从大到小排列。请在下方勾选，或直接点击地图上的水体。已包含由多部分组成的湖泊和水库；超出搜索框的水体保留完整边界，不会被裁切。未闭合或无效的边界已省略。`,`Carian selesai: ${n} badan air, yang terbesar dahulu. Tandakan satu di bawah atau klik pada peta. Tasik dan takungan berbilang bahagian disertakan; badan air yang melebihi kotak dikekalkan penuh, tidak dipotong. Sempadan terbuka atau tidak sah diabaikan.`):say('Search finished: no complete water boundaries in this map window.','搜索完成：当前地图窗口内没有完整的水体边界。','Carian selesai: tiada sempadan air lengkap dalam tetingkap peta ini.'));
 });
 function showDraft(){if(draftLayer)map.removeLayer(draftLayer);draftLayer=L.polyline(vertices.map(([lng,lat])=>[lat,lng]),{color:'#7d49aa',weight:3}).addTo(map);}
 function drawingMode(value){drawing=value;['draw-undo','draw-cancel','draw-finish','manual-fields'].forEach(id=>$(id).hidden=!value);$('draw-start').disabled=value;$('discover-map').disabled=value;}
 $('draw-start').onclick=()=>{if(busy)return;vertices=[];drawingMode(true);$('draw-message').textContent='Click each shoreline vertex in order. Use Undo to correct a point, then Finish and measure. Do not include land or islands.';};
 $('draw-undo').onclick=()=>{vertices.pop();showDraft();};
 $('draw-cancel').onclick=()=>{drawingMode(false);vertices=[];if(draftLayer){map.removeLayer(draftLayer);draftLayer=null;}};
 $('draw-finish').onclick=()=>action($('draw-finish'),async()=>{
  if(vertices.length<3)throw new Error('Draw at least three boundary vertices');
  const name=$('draw-name').value.trim(),note=$('draw-evidence').value.trim();
  if(!name||!note)throw new Error('Provide a water-body name and a boundary evidence note');
  const geometry={type:'Polygon',coordinates:[[...vertices,vertices[0]]]};
  const metrics=await api('/api/map/measure',{geometry,...currentScenario()});
  const timestamp=new Date().toISOString();
  const feature={type:'Feature',geometry,properties:{id:'drawn-'+Date.now(),name,water_type:'unknown',source:'User-drawn boundary on OpenStreetMap; '+note,license:'OSM-derived boundary: ODbL 1.0; © OpenStreetMap contributors',data_class:'Estimated Data',boundary_record:{method:'Manual drawing on OSM basemap',note,created_at:timestamp,imagery_date:null,review:'Unverified shoreline estimate; requires user confirmation'},preview:metrics,google_url:'https://www.google.com/maps/search/?api=1&query='+encodeURIComponent(name+' '+vertices[0][1]+','+vertices[0][0])}};
  features.push(feature);selected.add(feature.properties.id);resetApplication();drawingMode(false);if(draftLayer){map.removeLayer(draftLayer);draftLayer=null;}vertices=[];displayFeatures();message('Drawn area calculated. Verify the outline before selecting it for assessment.');
 });
 $('apply-water').onclick=()=>{
  try{
   if(busy)throw new Error('Map request already running; wait for it to finish');
   const picked=features.filter(f=>selected.has(f.properties.id));
   if(!picked.length)throw new Error('Select at least one water body');
   if(!$('boundary-confirm').checked)throw new Error('Confirm map boundaries before running');
   const bounds=L.geoJSON({type:'FeatureCollection',features:picked}).getBounds().pad(.001);
   const bbox=[bounds.getSouth(),bounds.getWest(),bounds.getNorth(),bounds.getEast()];
   if(bbox[2]-bbox[0]>1||bbox[3]-bbox[1]>1)throw new Error('Selected boundaries span more than 1 degree; use a smaller group');
   const when=new Date().toISOString();
   picked.forEach(f=>f.properties.boundary_record={...f.properties.boundary_record,review:'User confirmed geometry, not eligibility',confirmed_at:when});
   imported={type:'FeatureCollection',features:JSON.parse(JSON.stringify(picked))};
   $('source').value='import';$('source').onchange();
   ['south','west','north','east'].forEach((id,i)=>$(id).value=bbox[i]);
   mapContext={boundaries_confirmed:true,confirmed_at:when,request:plan.prompt,parsed_region:plan.region,parsed_capacity_mwp:plan.target_mwp,location_name:chosen.name,location_source:chosen.source,search_bbox:searchBounds,scope:'User-confirmed water polygons in a small search window; not an entire administrative region',google_role:'External reference link only; no Google data extracted'};
   let note=$('map-import-note');if(!note){note=document.createElement('p');note.id='map-import-note';note.className='hint map-import-note';$('geojson').after(note);}const k=picked.length;note.textContent=say(`Using ${k} boundar${k===1?'y':'ies'} selected on the map: no file needed.`,`正在使用地图上选中的 ${k} 个边界，不需要上传文件。`,`Menggunakan ${k} sempadan yang dipilih pada peta: tiada fail diperlukan.`);note.hidden=false;
   $('accept').checked=false;message('Boundaries applied. Review assumptions below, acknowledge them, then run the assessment.');$('research-form').scrollIntoView({behavior:'smooth',block:'start'});
  }catch(e){message(e.message);}
 };
 // Any different file/source must not inherit a previous map confirmation.
 const hideNote=()=>{const n=$('map-import-note');if(n)n.hidden=true;};
 $('source').addEventListener('change',()=>{mapContext=null;hideNote();});
 $('geojson').addEventListener('change',()=>{mapContext=null;hideNote();});
})();
