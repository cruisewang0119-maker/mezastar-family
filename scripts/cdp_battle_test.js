// 用 CDP 驱动本地 Chrome：跑 3 轮对战，量时长/积分，并抓「闪开啦！/暴击！」画面
const { spawn } = require('child_process');
const http = require('http');
const fs = require('fs');
const WebSocket = (() => { try { return require('ws'); } catch (e) { return require('/Users/cruisewang/.hermes/cache/scratch/cdp/node_modules/ws'); } })();

const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const PORT = 9333;
const UDD = '/Users/cruisewang/.hermes/cache/scratch/cdp-profile';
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
  let id = 0; const waiting = new Map(); const events = [];
  ws.on('message', m => {
    const j = JSON.parse(m);
    if (j.id && waiting.has(j.id)) { waiting.get(j.id)(j); waiting.delete(j.id); }
    else if (j.method) events.push(j);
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

  await send('Page.enable');
  await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 820, height: 1180, deviceScaleFactor: 1, mobile: false });
  await send('Emulation.setFocusEmulationEnabled', { enabled: true });
  const errs = [];
  ws.on('message', m => { const j = JSON.parse(m); if (j.method === 'Runtime.exceptionThrown') errs.push(JSON.stringify(j.params.exceptionDetails.text || j.params.exceptionDetails)); });

  await send('Page.navigate', { url: 'http://localhost:8765/battle.html' });
  for (let i = 0; i < 100; i++) { if (await ev('document.readyState') === 'complete' && await ev("typeof renderDraft==='function'||!!document.querySelector('#toDraft')")) break; await sleep(200); }
  await send('Page.bringToFront');

  // 选卡：三人各随机 3 张
  await ev(`document.querySelector('#toDraft').click(); 1`);
  await sleep(400);
  for (let p = 0; p < 3; p++) {
    await ev(`document.querySelector('#randPick').click(); 1`);
    await sleep(350);
    await ev(`document.querySelector('#confirmPick').click(); 1`);
    await sleep(450);
  }
  const view = await ev(`document.querySelector('.screen.on') ? document.querySelector('.screen.on').id : 'none'`);
  console.log('进入界面:', view);
  if (view !== 'scBattle') {
    console.log('未进入对战界面，截图', await shoot('dbg_stuck.png'));
    throw new Error('draft 流程卡住: ' + view);
  }
  await sleep(1200);

  // 逐轮打
  const rounds = [];
  let gotMiss = false, gotCrit = false, box = {};
  for (let r = 1; r <= 3; r++) {
    await ev(`window.__t0 = Date.now(); document.querySelector('#battleBtn').click(); 1`);
    let dur = 0;
    const t0 = Date.now();
    while (Date.now() - t0 < 90000) {
      dur = await ev(`(()=>{const b=document.querySelector('#nextBtn'); return (b && b.style.display!=='none') ? Date.now()-window.__t0 : 0;})()`);
      if (dur > 0) dur = dur / 1000;
      if (dur > 0) break;
      const kinds = await ev(`(()=>{const o={};document.querySelectorAll('.ft.miss,.ft.critTag').forEach(e=>{const r=e.getBoundingClientRect();o[e.className]={w:Math.round(r.width),h:Math.round(r.height),top:Math.round(r.top),left:Math.round(r.left),right:Math.round(r.right),fs:getComputedStyle(e).fontSize};});return o;})()`);
      const ks = Object.keys(kinds);
      if (ks.length && (box.minLeft === undefined || Math.min(box.minLeft, ...ks.map(k => kinds[k].left)) < box.minLeft)) box.minLeft = Math.min(box.minLeft === undefined ? 1e9 : box.minLeft, ...ks.map(k => kinds[k].left));
      if (ks.length && !gotMiss && kinds['ft miss big']) {
        box.miss = kinds['ft miss big']; gotMiss = true;
        box.missShot = await shoot('21_对战_闪避_大字.png');
      } else if (ks.length && !gotCrit && kinds['ft critTag big']) {
        box.crit = kinds['ft critTag big']; gotCrit = true;
        box.critShot = await shoot('22_对战_暴击_金屏.png');
      } else if (ks.length && !box.anyShot && r === 1) {
        box.any = kinds; box.anyShot = await shoot('dbg_fx.png');
      }
      await sleep(50);
    }
    // 本轮结算
    const info = await ev(`(()=>{const sb=[...document.querySelectorAll('.sb .v')].map(e=>+e.textContent);return {scores:sb, log:[...document.querySelectorAll('#logbox b')].length};})()`);
    rounds.push({ round: r, sec: +dur.toFixed(1), scores: info.scores });
    await sleep(900);
    if (r === 1) await shoot('23_本轮结算_新版.png');
    await ev(`document.querySelector('#nextBtn').click(); 1`);
    await sleep(r < 3 ? 1200 : 900);
  }
  // 结果页
  const res = await ev(`(()=>{const pods=[...document.querySelectorAll('.pod')].map(p=>p.querySelector('.nm').textContent.trim()+':'+p.querySelector('.sc').textContent.trim());const logs=[...document.querySelectorAll('#logbox div')].map(d=>d.textContent.slice(0,90));return {pods, logs, screen:document.querySelector('.screen.on').id};})()`);
  await sleep(500);
  const finalShot = await shoot('24_最终排名_新版.png');

  console.log(JSON.stringify({ rounds, res, box, finalShot, errs }, null, 2));
  ws.close(); proc.kill('SIGTERM');
  await sleep(500);
  process.exit(0);
}
main().catch(async e => { console.log('FAILED', e.message); process.exit(1); });
