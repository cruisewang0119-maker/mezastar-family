/* 属性资料（中文 + English + 图标）与「属性相克表」说明
   两个页面共用：index.html（图鉴）与 battle.html（对战）都要先引入这个文件 */

const TI_INFO = {
  normal:   {cn:'一般', en:'Normal',   icon:'⭕'},
  fire:     {cn:'火',   en:'Fire',     icon:'🔥'},
  water:    {cn:'水',   en:'Water',    icon:'💧'},
  electric: {cn:'电',   en:'Electric', icon:'⚡'},
  grass:    {cn:'草',   en:'Grass',    icon:'🌿'},
  ice:      {cn:'冰',   en:'Ice',      icon:'❄️'},
  fighting: {cn:'格斗', en:'Fighting', icon:'🥊'},
  poison:   {cn:'毒',   en:'Poison',   icon:'☠️'},
  ground:   {cn:'地面', en:'Ground',   icon:'🏜️'},
  flying:   {cn:'飞行', en:'Flying',   icon:'🕊️'},
  psychic:  {cn:'超能', en:'Psychic',  icon:'🔮'},
  bug:      {cn:'虫',   en:'Bug',      icon:'🐛'},
  rock:     {cn:'岩石', en:'Rock',     icon:'🪨'},
  ghost:    {cn:'幽灵', en:'Ghost',    icon:'👻'},
  dragon:   {cn:'龙',   en:'Dragon',   icon:'🐉'},
  dark:     {cn:'恶',   en:'Dark',     icon:'😈'},
  steel:    {cn:'钢',   en:'Steel',    icon:'🔩'},
  fairy:    {cn:'妖精', en:'Fairy',    icon:'✨'},
};
const TI_COLOR = {
  normal:'#9a9a84', fire:'#e2603a', water:'#3f8ede', electric:'#d8a713', grass:'#4faa4a',
  ice:'#5fc7d8', fighting:'#c2451f', poison:'#9b3f9b', ground:'#c9a44a', flying:'#7f8fe0',
  psychic:'#e0548a', bug:'#8faa1f', rock:'#a89448', ghost:'#6b4f9b', dragon:'#5a4ae0',
  dark:'#5c4a3a', steel:'#8f96a8', fairy:'#e08fd0',
};
/* 小朋友最容易记的三句口诀 */
const TI_RIMES = [
  ['water', 'fire', '水 浇灭火'],
  ['fire', 'grass', '火 烧掉草'],
  ['grass', 'water', '草 吸干水'],
];

function tiInfo(t){ return TI_INFO[t] || {cn: t || '?', en: t || '', icon: '❔'}; }
function tiColor(t){ return TI_COLOR[t] || '#666'; }

/* 大号双语气泡：🔥 火 Fire */
function tiChip(t, extraClass){
  const i = tiInfo(t);
  return `<span class="tchip ${extraClass || ''}" style="background:${tiColor(t)}">`
       + `<i class="tci">${i.icon}</i>${i.cn}<b class="tce">${i.en}</b></span>`;
}

/* 某个属性「克谁」：从 chart 里挑 倍率>=2 的目标 */
function tiGoodAgainst(t, chart){
  const row = (chart || {})[t] || {};
  return Object.keys(row).filter(k => row[k] >= 2);
}
/* 某个属性「打谁不痛」 */
function tiBadAgainst(t, chart){
  const row = (chart || {})[t] || {};
  return Object.keys(row).filter(k => row[k] > 0 && row[k] <= 0.5);
}

/* 整张「属性相克表」的 HTML（给娃看的版本：一句人话 + 18 张属性卡） */
function tiClassroom(chart){
  const order = ['fire','water','electric','grass','ice','fighting','poison','ground',
                 'flying','psychic','bug','rock','ghost','dragon','dark','steel','fairy','normal'];
  const rimes = TI_RIMES.map(([a, b, txt]) =>
    `<div class="tiRime">${tiChip(a)}<span class="tiArrow">打</span>${tiChip(b)}<span class="tiEq">→ 效果絕佳 ×2</span></div>`
    + `<div class="tiRimeTxt">${txt}</div>`).join('');

  const cards = order.map(t => {
    const i = tiInfo(t);
    const good = tiGoodAgainst(t, chart);
    const bad  = tiBadAgainst(t, chart);
    return `<div class="tiCard" style="border-color:${tiColor(t)}55">
      <div class="tiHead" style="background:${tiColor(t)}22">
        <span class="tiIcon">${i.icon}</span>
        <span class="tiCn">${i.cn}</span>
        <span class="tiEn">${i.en}</span>
      </div>
      <div class="tiRow"><span class="tiLb">💥 克</span>
        <span class="tiList">${good.length ? good.map(g => tiChip(g, 'sm')).join('') : '<span class="tiNone">—</span>'}</span></div>
      ${bad.length ? `<div class="tiRow"><span class="tiLb">🛡 打不痛</span>
        <span class="tiList">${bad.map(g => tiChip(g, 'sm')).join('')}</span></div>` : ''}
    </div>`;
  }).join('');

  return `<div class="tiWrap">
    <div class="tiIntro">
      <b>怎么用？</b>看「<b>招式</b>是什么属性」，再看「<b>对手</b>是什么属性」：<br>
      <span class="tiGood">✅ 效果絕佳 → 打得更痛（×2）</span>
      <span class="tiWeak">⚠️ 效果不理想 → 打不太痛（×0.75）</span>
      <div class="tiHint">打个比方：<b>💧 水</b> 的招式打 <b>🔥 火</b> 的对手 = 效果絕佳；反过来 🔥 火 打 💧 水 就不痛。</div>
      <div class="tiRimes">${rimes}</div>
    </div>
    <div class="tiGrid">${cards}</div>
  </div>`;
}

/* 属性教室的样式（两页共用，注入一次即可） */
const TI_CSS = `
.tiWrap{text-align:left}
.tiIntro{font-size:15px;line-height:1.85;color:#dbe6ff;background:rgba(255,212,81,.08);
  border:1px solid rgba(255,212,81,.32);border-radius:14px;padding:14px 16px;margin-bottom:14px}
.tiIntro b{color:var(--gold)}
.tiIntro .tiGood{display:inline-block;margin:6px 10px 0 0;padding:3px 12px;border-radius:999px;
  background:rgba(255,150,40,.22);color:#ffb057;font-weight:800}
.tiIntro .tiWeak{display:inline-block;margin-top:6px;padding:3px 12px;border-radius:999px;
  background:rgba(120,150,200,.18);color:#9fb3cc;font-weight:800}
.tiHint{margin-top:10px;font-size:14px;color:#a9b8d6}
.tiRimes{margin-top:12px;display:flex;flex-direction:column;gap:8px}
.tiRime{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.tiRime .tiArrow{font-size:13px;color:#8fa6d8}
.tiRime .tiEq{font-size:13px;color:#ffb057;font-weight:800}
.tiRimeTxt{font-size:13px;color:#8fa6d8;margin:-2px 0 4px 4px}
.tiGrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:10px}
.tiCard{border:1px solid var(--line);border-radius:13px;overflow:hidden;background:rgba(8,14,30,.55)}
.tiHead{display:flex;align-items:center;gap:8px;padding:8px 11px}
.tiHead .tiIcon{font-size:24px;line-height:1}
.tiHead .tiCn{font-size:19px;font-weight:900;color:#f2f7ff}
.tiHead .tiEn{font-size:14px;font-weight:700;color:#9fb3cc;letter-spacing:.4px}
.tiRow{display:flex;gap:8px;padding:7px 11px;align-items:flex-start}
.tiLb{flex:0 0 74px;font-size:13px;color:#a9b8d6;font-weight:800}
.tiList{display:flex;gap:5px;flex-wrap:wrap;flex:1}
.tiNone{color:#6b7a99;font-size:13px}
`;
(function(){ const s = document.createElement('style'); s.textContent = TI_CSS; document.head.appendChild(s); })();
