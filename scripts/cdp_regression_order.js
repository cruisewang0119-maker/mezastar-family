// 回归测试：固定出战顺序（登记顺序=出战顺序）+ guard24/闪避/暴击 是否仍然正常
// 用 CDP 驱动 headless Chrome 真跑 3 轮，记录每轮出场卡/时长/积分/JS 报错
const { spawn } = require('child_process');
const http = require('http');
const fs = require('fs');
const WebSocket = (() => { try { return require('ws'); } catch (e) { return require('/Users/cruisewang/.hermes/cache/scratch/cdp/node_modules/ws'); } })();

const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const PORT = 9334;
const UDD = '/Users/cruisewang/.hermes/cache/scratch/cdp-profile-ord';
const OUT = '/Users/cruisewang/mezastar-family/screenshots';
const sleep = ms => new Promise(r => setTimeout(r, ms));

function getJSON(path) {
  return new Promise((res, rej) => {
    const r = http.get({ host: 'localhost', port: PORT, path }, x => {
      let b = ''; x.on('data', d => b += d); x.on('end', () => { try { res(JSON.parse(b)); } catch (e) { rej(e); } });
    });
    r.on('error', rej);
  });
}

async function main() {
  const proc = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${UDD}`,
    '--window-size=820,1180', '--hide-scrollbars', '--no-first-run', '--no-default-browser-check',
    '--autoplay-policy=no-user-gesture-required', '--mute-audio', 'about:blank'], { stdio: 'ignore' });

  let ver = null;
  for (let i = 0; i < 60; i++) { try { ver = await getJSON('/json/version'); break; } catch (e) { await sleep(300); } }
  if (!ver) throw new Error('chrome 起不来');
  const targets = await getJSON('/json/list');
  const page = targets.find(t => t.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl, { perMessageDeflate: false, maxPayload: 64 * 1024 * 1024 });
  await new Promise(r => ws.on('open', r));
  let id = 0; const waiting = new Map(); const errs = [];
  ws.on('message', m => {
    const j = JSON.parse(m);
    if (j.id && waiting.has(j.id)) { waiting.get(j.id)(j); waiting.delete(j.id); }
    else if (j.method === 'Runtime.exceptionThrown') errs.push(j.params.exceptionDetails.text + ' ' + (j.params.exceptionDetails.exception && j.params.exceptionDetails.exception.description || ''));
  });
  const send = (method, params = {}) => new Promise((res, rej) => {
    const myId = ++id; waiting.set(myId, j => j.error ? rej(new Error(method + ': ' + JSON.stringify(j.error))) : res(j.result));
    ws.send(JSON.stringify({ id: myId, method, params }));
  });
  const ev = async (expr) => {
    const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) throw new Error('JS: ' + JSON.stringify(r.exceptionDetails.exception && r.exceptionDetails.exception.description || r.exceptionDetails));
    return r.result.value;
  };
  const shoot = async (file) => {
    const { data } = await send('Page.captureScreenshot', { format: 'png' });
    fs.writeFileSync(OUT + '/' + file, Buffer.from(data, 'base64'));
    return OUT + '/' + file;
  };

  await send('Page.enable'); await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 820, height: 1180, deviceScaleFactor: 1, mobile: false });
  await send('Emulation.setFocusEmulationEnabled', { enabled: true });

  await send('Page.navigate', { url: 'http://localhost:8765/battle.html' });
  for (let i = 0; i < 100; i++) { if (await ev('document.readyState') === 'complete' && await ev("!!document.querySelector('#toDraft')")) break; await sleep(200); }
  await send('Page.bringToFront');

  await ev(`document.querySelector('#toDraft').click(); 1`);
  await sleep(400);
  for (let p = 0; p < 3; p++) {
    await ev(`document.querySelector('#randPick').click(); 1`);
    await sleep(350);
    await ev(`document.querySelector('#confirmPick').click(); 1`);
    await sleep(450);
  }
  const view = await ev(`document.querySelector('.screen.on') ? document.querySelector('.screen.on').id : 'none'`);
  if (view !== 'scBattle') { await shoot('dbg_ord_stuck.png'); throw new Error('draft 卡住: ' + view); }

  // 登记顺序（players 内部数据）：若可读则读，读不到退化为 DOM
  const picked = await ev(`(()=>{try{return players.map(p=>({name:p.name,cards:p.cards.map(c=>c.name+'|'+c.no)}));}catch(e){return String(e);}})()`);
  await sleep(800);

  const rounds = [];
  for (let r = 1; r <= 3; r++) {
    await ev(`window.__t0 = Date.now(); document.querySelector('#battleBtn').click(); 1`);
    // 立刻抓本轮出场卡
    let cards = null;
    for (let i = 0; i < 40; i++) {
      cards = await ev(`(()=>{const fs=[...document.querySelectorAll('.fighter')]; if(!fs.length) return null; return fs.map(f=>({fname:(f.querySelector('.fname')||{}).textContent, mon:(f.querySelector('.fmon')||{}).textContent}));})()`);
      if (cards && cards.length === 3) break;
      await sleep(50);
    }
    let dur = 0; const t0 = Date.now();
    while (Date.now() - t0 < 120000) {
      dur = await ev(`(()=>{const b=document.querySelector('#nextBtn'); return (b && b.style.display!=='none') ? Date.now()-window.__t0 : 0;})()`);
      if (dur > 0) { dur = dur / 1000; break; }
      await sleep(50);
    }
    const info = await ev(`(()=>{const sb=[...document.querySelectorAll('.sb .v')].map(e=>+e.textContent); return {scores:sb};})()`);
    rounds.push({ round: r, sec: +dur.toFixed(1), scores: info.scores, cards });
    await sleep(800);
    await ev(`document.querySelector('#nextBtn').click(); 1`);
    await sleep(r < 3 ? 1100 : 900);
  }
  const res = await ev(`(()=>{const pods=[...document.querySelectorAll('.pod')].map(p=>p.querySelector('.nm').textContent.trim()+':'+p.querySelector('.sc').textContent.trim());const logs=[...document.querySelectorAll('#logbox div')].map(d=>d.textContent.slice(0,120));const tn=document.querySelector('#tieNote');return {pods, logs, tieNote: tn? {txt: tn.textContent, disp: getComputedStyle(tn).display, h: Math.round(tn.getBoundingClientRect().height)} : null, screen:document.querySelector('.screen.on').id};})()`);
  await sleep(400);
  const shot = await shoot('30_回归_固定顺序_并列说明.png');
  console.log(JSON.stringify({ picked, rounds, res, errs, shot }, null, 2));
  ws.close(); proc.kill('SIGTERM'); await sleep(400); process.exit(0);
}
main().catch(e => { console.log('FAILED', e.message); process.exit(1); });
