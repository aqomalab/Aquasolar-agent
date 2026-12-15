/* "Sources & methods" window: where every default value and dataset comes from, with licences. Static text only. */
(() => {
const ref=(label,url)=>`<a href="${url}" target="_blank" rel="noopener noreferrer">${label}</a>`;
const lit='<span class="basis lit">Literature / standard</span>';
const tool='<span class="basis tool">Software default</span>';
const own='<span class="basis own">Project assumption</span>';
const params=[
 ['Coverage','10 % of the eligible water area',lit,`Conservative 10 % surface coverage used for ~1 million water bodies in Woolway et al. (2024), ${ref('Nature Water 2, 566–576','https://doi.org/10.1038/s44221-024-00251-4')}. The World Bank market report used 1 % and 5 % scenarios (${ref('Where Sun Meets Water, 2018','https://www.worldbank.org/en/topic/energy/publication/where-sun-meets-water')}).`],
 ['Eligible fraction','0.5 of mapped water area',own,'Placeholder for parts of a lake that cannot be used (navigation, intakes, protected zones). No literature source. Change it in Research workspace or in your question.'],
 ['Power density','100 W/m² (100 MW per km² covered)',own,'Engineering screening value; the project research plan tests 70–140 MW/km² as a sensitivity range.'],
 ['System losses','14 %',tool,`Default total system loss of NREL PVWatts v5/v6 (${ref('PVWatts Version 5 Manual, Dobos 2014','https://www.osti.gov/biblio/1158421')}).`],
 ['Inverter efficiency','96 %',tool,'Default nominal inverter efficiency of PVWatts v5; also the pvlib PVWatts inverter default.'],
 ['DC/AC ratio','1.2',tool,`Default DC-to-AC size ratio in ${ref('PVWatts v6','https://pvwatts.nrel.gov/version_6.php')}.`],
 ['Module temperature model','Faiman, U0 = 25, U1 = 6.84',tool,`Default coefficients of the Faiman model in ${ref('pvlib python','https://doi.org/10.21105/joss.00884')}. No extra floating-PV cooling bonus is added.`],
 ['Temperature coefficient','−0.4 % per °C',own,'Typical value for crystalline silicon modules; replace with the datasheet value of the real module.'],
 ['Tilt / azimuth','10°, facing south (azimuth 180°)',own,'Low tilt typical of floating arrays; site design may differ.'],
 ['Water albedo','0.06',own,'Low reflectance assumed for open water.'],
 ['Hydro capacity factor','0.4 if not given',own,'Used only by the hydro + solar tool when the user gives no value. Better: annual hydro energy ÷ (capacity × 8,760 h), from the operator.'],
 ['Planning yield for energy targets','1,100 kWh per kWp per year',own,'Used only to turn an annual-energy request (e.g. "30 million kWh per year") into a starting capacity. Close to the low end of the modeled yields at test sites in China and Malaysia (about 1,080–1,360 kWh/kWp), so for most sites it errs toward a larger project. The assessment then reports the modeled energy for the chosen site.'],
 ['Grid connection','= hydro plant capacity',own,'Screening rule of the hydro + solar tool; real export limits may differ.'],
];
const data=[
 ['Lake and reservoir outlines',ref('OpenStreetMap','https://www.openstreetmap.org/copyright')+' via Overpass API','ODbL 1.0 · © OpenStreetMap contributors'],
 ['Place names → coordinates',ref('Nominatim','https://operations.osmfoundation.org/policies/nominatim/'),'OSM Foundation usage policy; light, cached use'],
 ['Hourly sunlight, temperature, wind',ref('NASA POWER','https://power.larc.nasa.gov/docs/services/api/temporal/hourly/'),'Public data; acknowledgment to NASA Langley Research Center POWER Project'],
 ['Backup hourly radiation',ref('JRC PVGIS 5.3','https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/using-pvgis-5/api-non-interactive-service_en'),'European Commission JRC; reuse with attribution'],
 ['Related papers (titles only)',ref('Crossref REST API','https://www.crossref.org/documentation/retrieve-metadata/rest-api/'),'Bibliographic metadata only; no full text is copied'],
 ['Map display',ref('Leaflet 1.9.4','https://leafletjs.com/'),'BSD-2-Clause; licence file bundled'],
];
const software='pvlib (BSD-3) · PyProj (MIT) · Shapely (BSD-3) · pandas (BSD-3) · NumPy (BSD-3) · pywebview (BSD-3) · llama.cpp (MIT) · Qwen3 4B (Apache-2.0) · DeepSeek API (provider terms of use)';
const d=document.createElement('dialog');d.id='methods-dialog';d.setAttribute('aria-labelledby','methods-title');
d.innerHTML=`<div class="methods-head"><div><p class="eyebrow">TRANSPARENCY</p><h2 id="methods-title">Sources &amp; methods</h2></div><button type="button" class="methods-close" aria-label="Close">×</button></div>
<p class="methods-intro">Every number AquaSolar reports comes from the formulas, defaults and datasets below. Labels show what each value rests on: <span class="basis lit">Literature / standard</span> <span class="basis tool">Software default</span> <span class="basis own">Project assumption</span>. Project assumptions have no external source and can be changed.</p>
<h3>Formulas</h3>
<p class="formula">Capacity limit (MWp) = water area × eligible fraction × coverage × power density</p>
<p class="formula">Annual energy (MWh) = sum of 8,760 hourly AC outputs from pvlib (Erbs decomposition → isotropic sky → Faiman temperature → PVWatts DC and inverter)</p>
<p class="formula">Hydro + solar: PV size limit = min(grid connection, water limit); every hour hydro + PV ≤ connection, otherwise the extra PV is curtailed</p>
<p class="formula">Water area: geodesic area on the WGS84 ellipsoid (PyProj), islands removed</p>
<h3>Default values</h3>
<div class="md-table"><table><tr><th>Parameter</th><th>Default</th><th>Basis</th><th>Source / note</th></tr>${params.map(r=>`<tr><td><b>${r[0]}</b></td><td>${r[1]}</td><td>${r[2]}</td><td>${r[3]}</td></tr>`).join('')}</table></div>
<h3>Data sources and licences</h3>
<div class="md-table"><table><tr><th>Used for</th><th>Source</th><th>Licence / terms</th></tr>${data.map(r=>`<tr><td>${r[0]}</td><td>${r[1]}</td><td>${r[2]}</td></tr>`).join('')}</table></div>
<h3>Software</h3><p class="methods-small">${software}</p>
<p class="methods-small">AquaSolar links to and cites these sources; it does not copy their text. Results are preliminary screening scenarios, not measured performance or construction approval.</p>`;
document.body.append(d);
d.querySelector('.methods-close').onclick=()=>d.close();
d.addEventListener('click',e=>{if(e.target===d)d.close();});
const open=document.createElement('button');open.type='button';open.id='methods-open';open.className='methods-open';open.textContent='Sources & methods';open.onclick=()=>d.showModal();
const lang=document.querySelector('header .language-switch');if(lang)lang.before(open);else document.querySelector('main header').append(open);
})();
