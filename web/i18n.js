/* UI translation only. Original evidence and machine-readable results stay intact. */
(() => {
  'use strict';
  const dictionary = AQUASOLAR_TRANSLATIONS;
  let language = 'en'; // English default for the English-language competition demo
  try { const saved = localStorage.getItem('aquasolar.language'); if (['zh','en','ms'].includes(saved)) language = saved; } catch (_) {}
  const formats = {zh:'zh-CN', en:'en-US', ms:'ms-MY'};
  const templates = [
    [/^Investigation #(\d+)$/, '调查优先级 #$1', 'Keutamaan penyiasatan #$1'],
    [/^Synthetic water ([A-Z])$/, '模拟水体 $1', 'Badan air sintetik $1'],
    [/^Run ([a-f0-9]+)$/, '运行 $1', 'Proses $1'],
    [/^Economic scenario · (.+)$/, '经济情景 · $1', 'Senario ekonomi · $1'],
    [/^Mode ([AB]): assess (.*); inspect constraints before ranking$/, '模式 $1：评估 $2；先核查约束再排序', 'Mod $1: nilai $2; semak kekangan sebelum menyusun keutamaan'],
    [/^Inspecting (\d+) source features; unknown constraints remain unresolved$/, '正在检查 $1 个来源要素；未知约束仍待解决', 'Memeriksa $1 ciri sumber; kekangan tidak diketahui masih belum diselesaikan'],
    [/^(.*): hourly PV simulation at ([\d.]+) MWp$/, '$1：正在模拟 $2 MWp 的逐小时光伏发电', '$1: simulasi PV setiap jam pada $2 MWp'],
    [/^(.*): complete (\d+)-hour scenario validated$/, '$1：已验证完整的 $2 小时情景', '$1: senario lengkap $2 jam disahkan'],
    [/^(.*): energy unavailable; retain evidence gap and continue next candidate$/, '$1：发电量不可用；记录证据缺口并继续下一个候选点', '$1: tenaga tidak tersedia; kekalkan jurang bukti dan teruskan calon berikutnya'],
    [/^Status connection interrupted: (.*)\. The server may still be running; check Recent assessments after reconnecting\.$/, '状态连接中断：$1。服务器可能仍在运行；重新连接后请查看最近评估。', 'Sambungan status terputus: $1. Pelayan mungkin masih berjalan; semak penilaian terkini selepas menyambung semula.'],
    [/^Solar assessment unavailable: (.*)$/, '发电评估不可用（原始信息）：$1', 'Penilaian solar tidak tersedia (mesej asal): $1'],
    [/^Water discovery failed: (.*)\. Import licensed GeoJSON or retry a smaller window\.$/, '水体检索失败（原始信息）：$1。请导入已授权 GeoJSON 或缩小范围重试。', 'Carian badan air gagal (mesej asal): $1. Import GeoJSON berlesen atau cuba kawasan lebih kecil.'],
    [/^N ↑ · latitude (.*)$/, '北 ↑ · 纬度 $1', 'U ↑ · latitud $1'],
  ];
  const compounds = [
    'Investigation priorities are not construction recommendations. Critical unknowns remain unresolved.',
    'SYNTHETIC DEMO: every water body and weather series is invented for testing; no real-site recommendation.',
    'Declared eligible area', 'Assumed eligible fraction of total mapped area',
    'No verified grid-delivered energy.', 'Full export assumption; not a bankable forecast.',
    'Simulated Data', 'Estimated Data', 'Proxy Data'
  ];
  function translate(text, lang=language) {
    if (lang==='en') return text;
    const clean=text.trim();
    if (!clean) return text;
    let translated=dictionary[clean]?.[lang];
    if (!translated) {
      for(const [pattern,zh,ms] of templates) {
        if(pattern.test(clean)) { translated=clean.replace(pattern,lang==='zh'?zh:ms); break; }
      }
    }
    if (!translated) {
      translated=clean;
      for(const phrase of compounds) translated=translated.split(phrase).join(dictionary[phrase]?.[lang]||phrase);
      // Explicitly formatted status/source combinations, without touching data values.
      translated=translated.replace(/\b(Synthetic water) ([A-Z])\b/g,lang==='zh'?'模拟水体 $2':'Badan air sintetik $2');
      translated=translated.replace(/\bMode ([AB])\b/g,lang==='zh'?'模式 $1':'Mod $1');
      translated=translated.replace(/\b(DEMO|LIVE|IMPORT)\b/g,v=>({zh:{DEMO:'模拟',LIVE:'在线',IMPORT:'导入'},ms:{DEMO:'DEMO',LIVE:'DALAM TALIAN',IMPORT:'IMPORT'}})[lang][v]);
      if (/^(pond|reservoir|lake|unknown) · /.test(clean)) translated=translated.replace(/^[^·]+/,v=>translate(v,lang));
    }
    return text.replace(clean,translated);
  }
  const records=new WeakMap();
  let observer;
  function render() {
    observer?.disconnect();
    const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
    let node;
    while((node=walker.nextNode())) {
      if(node.parentElement?.closest('script,style,pre,textarea,[data-original],[data-language]')) continue;
      const current=node.nodeValue;
      let entry=records.get(node);
      if(!entry || current!==entry.rendered) entry={source:current};
      entry.rendered=translate(entry.source);
      if(current!==entry.rendered) node.nodeValue=entry.rendered;
      records.set(node,entry);
    }
    document.querySelectorAll('[placeholder],[aria-label]').forEach(el=>{
      for(const attribute of ['placeholder','aria-label']) {
        if(!el.hasAttribute(attribute)) continue;
        const key='data-i18n-original-'+attribute;
        if(!el.hasAttribute(key)) el.setAttribute(key,el.getAttribute(attribute));
        el.setAttribute(attribute,translate(el.getAttribute(key)));
      }
    });
    document.documentElement.lang={zh:'zh-CN',en:'en',ms:'ms'}[language];
    document.title='AquaSolar AI · '+translate('Research workspace');
    document.querySelectorAll('[data-language]').forEach(button=>{
      const active=button.dataset.language===language;
      button.setAttribute('aria-pressed',String(active));
      button.classList.toggle('selected',active);
    });
    observer?.observe(document.body,{subtree:true,childList:true,characterData:true});
  }
  function setLanguage(next) {
    if(!['zh','en','ms'].includes(next)) return;
    language=next;
    try {localStorage.setItem('aquasolar.language',next);} catch (_) {}
    if(typeof document!=='undefined') render();
  }
  globalThis.AquaSolarI18n={translate,setLanguage,get language(){return language;},get locale(){return formats[language];}};
  if(typeof document!=='undefined') {
    document.querySelectorAll('[data-language]').forEach(button=>button.addEventListener('click',()=>setLanguage(button.dataset.language)));
    observer=new MutationObserver(render);
    render();
  }
})();
