// 平衡性回归模拟：按 battle.html 的战斗循环原样复刻，跑 N 场 3 人 3 轮
// 用法: node scripts/balance_sim.js [k] [guard]
const fs = require('fs');
const vm = require('vm');
const path = '/Users/cruisewang/mezastar-family/data/';

const sandbox = { window: {}, Math, console };
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path + 'stats.js', 'utf8'), sandbox);
vm.runInContext(fs.readFileSync(path + 'cards.js', 'utf8'), sandbox);
const STATS = sandbox.window.MEZSTATS;
const CARDS = sandbox.window.MEZASTAR.cards;
if (!CARDS || !CARDS.length) { console.log('cards 载入失败', Object.keys(sandbox.window)); process.exit(1); }

const K = +process.argv[2] || 0.44;
const GUARD = +process.argv[3] || 18;
const MED = { atk: 90, def: 79, spe: 70, hp: 120 };

function combatStats(card) {
  const st = (STATS || {})[card.id] || {};
  const atk = Math.max(st.atk || 0, st.spa || 0) || MED.atk;
  const def = Math.max(st.def || 0, st.spd || 0) || MED.def;
  const spe = st.spe || MED.spe;
  const hp = st.hp || MED.hp;
  return { atk, def, spe, hp,
    dodge: Math.min(0.18, 0.04 + spe / 1500),
    crit: Math.min(0.20, 0.05 + atk / 1600) };
}

function simBattle(fighters) {
  const order = [...fighters].sort((a, b) => b.spe - a.spe);
  let ptr = 0, guard = 0, ko = 0;
  const koOrder = [];
  while (fighters.filter(f => f.hp > 0).length > 1 && guard < GUARD) {
    guard++;
    let att = null;
    for (let k = 0; k < order.length; k++) {
      const cand = order[(ptr + k) % order.length];
      if (cand.hp > 0) { att = cand; ptr = (ptr + k + 1) % order.length; break; }
    }
    if (!att) break;
    const alive = fighters.filter(f => f !== att && f.hp > 0);
    if (!alive.length) break;
    const tgt = alive[Math.floor(Math.random() * alive.length)];
    if (Math.random() < tgt.dodge) { tgt._dodges++; continue; }
    const crit = Math.random() < att.crit;
    let dmg = Math.round(K * att.atk * (300 / (300 + tgt.def)) * (0.92 + Math.random() * 0.16));
    dmg = Math.max(6, dmg);
    if (crit) { dmg = Math.round(dmg * 1.6); att._crits++; }
    tgt.hp = Math.max(0, tgt.hp - dmg);
    if (tgt.hp <= 0) { koOrder.push(tgt.i); ko++; }
  }
  const ranked = [...fighters].sort((a, b) => {
    const aA = a.hp > 0, bA = b.hp > 0;
    if (aA !== bA) return aA ? -1 : 1;
    if (aA) return b.hp - a.hp;
    return koOrder.indexOf(b.i) - koOrder.indexOf(a.i);
  });
  return { turns: guard, ko, ranked, winner: ranked[0] };
}

function randCard() { return CARDS[Math.floor(Math.random() * CARDS.length)]; }

const N = 6000;                 // 每档 N 轮
const out = {};
const acc = () => ({ n: 0, turnSum: 0, turnSq: 0, ko: 0, timeout: 0, noSole: 0, ko2: 0, winsByTop: 0, topIsMaxAtk: 0,
  dodgeSum: 0, critSum: 0, durSum: 0, durSq: 0, minTurn: 99, maxTurn: 0 });

function dur(turns, ko) { return 0.82 + turns * 1.0 - (turns - ko) * 0.0 + ko * 0.7 + 1.4; } // 实测口径估算

function run(scenario, cardPick, n) {
  const A = acc();
  for (let r = 0; r < n; r++) {
    const cs = [0, 1, 2].map(i => cardPick(i));
    const F = cs.map((c, i) => ({ i, ...combatStats(c), hpMax: combatStats(c).hp, _dodges: 0, _crits: 0 }));
    F.forEach(f => f.hp = f.hpMax);
    const res = simBattle(F);
    A.n++; A.turnSum += res.turns; A.turnSq += res.turns * res.turns;
    A.ko += res.ko; if (res.ko === 0) A.timeout++;
    if (res.ko < 2) A.noSole++; A.ko2 += (res.ko === 2);
    A.minTurn = Math.min(A.minTurn, res.turns); A.maxTurn = Math.max(A.maxTurn, res.turns);
    const d = dur(res.turns, res.ko); A.durSum += d; A.durSq += d * d;
    A.dodgeSum += F.reduce((s, f) => s + f._dodges, 0);
    A.critSum += F.reduce((s, f) => s + f._crits, 0);
    // 谁「纸面最强」：用 rollFor 口径 power 判定
    const pw = F.map(f => (Math.max(f.atk, 0) * 0.6 + f.def * 0.3 + f.hpMax * 0.5 + f.spe * 0.25));
    const top = pw.indexOf(Math.max(...pw));
    if (res.winner.i === top) A.winsByTop++;
    if (Math.max(...F.map(f => f.atk)) === F[top].atk) A.topIsMaxAtk++;
  }
  const mean = A.turnSum / A.n, v = A.turnSq / A.n - mean * mean;
  const dm = A.durSum / A.n, dv = A.durSq / A.n - dm * dm;
  return { n: A.n, turns: +mean.toFixed(2), turnsSD: +Math.sqrt(v).toFixed(2), turnMin: A.minTurn, turnMax: A.maxTurn,
    koPerRound: +(A.ko / A.n).toFixed(2), timeoutPct: +(100 * A.timeout / A.n).toFixed(1),
    noSoleWinnerPct: +(100 * (A.n - A.ko2) / A.n).toFixed(1),
    durEst: +dm.toFixed(1), durSD: +Math.sqrt(dv).toFixed(1),
    dodgePerRound: +(A.dodgeSum / A.n).toFixed(2), critPerRound: +(A.critSum / A.n).toFixed(2),
    strongestWins: +(100 * A.winsByTop / A.n).toFixed(1) };
}

const ranked = CARDS.map(c => ({ c, ...combatStats(c) }));
const withPower = CARDS.map(c => { const s = combatStats(c); return { c, s, pw: s.atk * 0.6 + s.def * 0.3 + s.hp * 0.5 + s.spe * 0.25 }; })
  .sort((a, b) => b.pw - a.pw);
const hi = withPower.slice(0, 30), mid = withPower.slice(Math.floor(withPower.length / 2) - 15, Math.floor(withPower.length / 2) + 15), lo = withPower.slice(-30);

const scenarios = {
  '随机全池': () => randCard(),
  '强卡档(前30)': () => hi[Math.floor(Math.random() * hi.length)].c,
  '中位档': () => mid[Math.floor(Math.random() * mid.length)].c,
  '弱卡档(后30)': () => lo[Math.floor(Math.random() * lo.length)].c,
  '混档(一强一中一弱)': (i) => [hi, mid, lo][i][Math.floor(Math.random() * 30)].c,
};
const res = {};
for (const [k, f] of Object.entries(scenarios)) res[k] = run(k, f, N);
console.log(JSON.stringify({ cards: CARDS.length, K, GUARD, stats: res }, null, 2));
