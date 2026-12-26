// 整场（3 人各 3 张卡 → 3 轮）模拟：三连平/并列概率、手牌强度与夺冠相关性
const fs = require('fs'), vm = require('vm');
const path = '/Users/cruisewang/mezastar-family/data/';
const sb = { window: {}, Math, console }; vm.createContext(sb);
vm.runInContext(fs.readFileSync(path + 'stats.js', 'utf8'), sb);
vm.runInContext(fs.readFileSync(path + 'cards.js', 'utf8'), sb);
const STATS = sb.window.MEZSTATS, CARDS = sb.window.MEZASTAR.cards;
const K = +process.argv[2] || 0.44, GUARD = +process.argv[3] || 24, N = +process.argv[4] || 4000;
const MED = { atk: 90, def: 79, spe: 70, hp: 120 };
const cs = c => { const st = (STATS || {})[c.id] || {};
  const atk = Math.max(st.atk || 0, st.spa || 0) || MED.atk, def = Math.max(st.def || 0, st.spd || 0) || MED.def;
  const spe = st.spe || MED.spe, hp = st.hp || MED.hp;
  return { atk, def, spe, hp, dodge: Math.min(.18, .04 + spe / 1500), crit: Math.min(.20, .05 + atk / 1600) }; };

function battle(F) {
  const order = [...F].sort((a, b) => b.spe - a.spe); let ptr = 0, g = 0; const ko = [];
  while (F.filter(f => f.hp > 0).length > 1 && g < GUARD) {
    g++; let att = null;
    for (let k = 0; k < order.length; k++) { const c2 = order[(ptr + k) % order.length]; if (c2.hp > 0) { att = c2; ptr = (ptr + k + 1) % order.length; break; } }
    if (!att) break;
    const alive = F.filter(f => f !== att && f.hp > 0); if (!alive.length) break;
    const t = alive[Math.floor(Math.random() * alive.length)];
    if (Math.random() < t.dodge) continue;
    const crit = Math.random() < att.crit;
    let d = Math.max(6, Math.round(K * att.atk * (300 / (300 + t.def)) * (0.92 + Math.random() * 0.16)));
    if (crit) d = Math.round(d * 1.6);
    t.hp = Math.max(0, t.hp - d);
    if (t.hp <= 0) ko.push(t.i);
  }
  const rank = [...F].sort((a, b) => {
    const aA = a.hp > 0, bA = b.hp > 0; if (aA !== bA) return aA ? -1 : 1;
    if (aA) return b.hp - a.hp; return ko.indexOf(b.i) - ko.indexOf(a.i);
  });
  return rank.map(f => f.i); // [1st,2nd,3rd]
}
const rnd = n => { const pool = [...CARDS], o = []; while (o.length < n) o.push(pool.splice(Math.floor(Math.random() * pool.length), 1)[0]); return o; };

let tie3 = 0, tie2 = 0, handStrengthWins = 0, koShort = 0, tiers = [];
for (let g = 0; g < N; g++) {
  const hands = [0, 1, 2].map(() => rnd(3).map(c => ({ c, s: cs(c), _u: false })));
  const scores = [0, 0, 0];
  for (let r = 0; r < 3; r++) {
    const F = hands.map((h, i) => { const k = h.filter(x => !x._u); const pick = k.length ? k[Math.floor(Math.random() * k.length)] : h[0]; pick._u = true;
      return { i, ...pick.s, hp: pick.s.hp }; });
    const rk = battle(F);
    rk.forEach((pi, idx) => { scores[pi] += 3 - idx; });
  }
  const s = [...scores].sort((a, b) => b - a);
  if (s[0] === s[2]) tie3++;
  else if (s[0] === s[1] || s[1] === s[2]) tie2++;
  // 手牌强度（三张 power 之和最大者是否夺冠）
  const hp3 = hands.map(h => h.reduce((a, x) => a + x.s.atk * .6 + x.s.def * .3 + x.s.hp * .5 + x.s.spe * .25, 0));
  const top = hp3.indexOf(Math.max(...hp3));
  if (scores.indexOf(Math.max(...scores)) === top) handStrengthWins++;
}
console.log(JSON.stringify({ K, GUARD, games: N, threeWayTiePct: +(100 * tie3 / N).toFixed(1), anyTiePct: +(100 * (tie3 + tie2) / N).toFixed(1),
  strongestHandWinsPct: +(100 * handStrengthWins / N).toFixed(1) }, null, 2));
