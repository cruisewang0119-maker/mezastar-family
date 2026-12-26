// 验证并列排名：同分时按三轮总剩血排名 + 结算页备注
const { spawn } = require('child_process');
const http = require('http'), fs = require('fs');
const WebSocket = (() => { try { return require('ws'); } catch (e) { return require('/Users/cruisewang/.hermes/cache/scratch/cdp/node_modules/ws'); } })();
const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const PORT = 9334, UDD = '/Users/cruisewang/.hermes/cache/scratch/cdp-profile2';
const OUT = '/Users/cruisewang/mezastar-family/screenshots';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const getJSON = p => new Promise((res, rej) => { http.get({ host: 'localhost', port: PORT, path: p }, x => { let b = ''; x.on('data', d => b += d); x.on('end', () => { try { res(JSON.parse(b)); } catch (e) { rej(e); } }); }).on('error', rej); });

(async () => {
  const proc = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${UDD}`,
    '--window-size=820,1180', '--hide-scrollbars', '--no-first-run', '--no-default-browser-check', '--mute-audio', 'about:blank'], { stdio: 'ignore' });
  let ver = null; for (let i = 0; i < 60; i++) { try { ver = await getJSON('/json/version'); break; } catch (e) { await sleep(300); } }
  const page = (await getJSON('/json/list')).find(t => t.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl, { perMessageDeflate: false });
  await new Promise(r => ws.on('open', r));
  let id = 0; const waiting = new Map(); const errs = [];
  ws.on('message', m => { const j = JSON.parse(m); if (j.id && waiting.has(j.id)) { waiting.get(j.id)(j); waiting.delete(j.id); } else if (j.method === 'Runtime.exceptionThrown') errs.push(JSON.stringify(j.params.exceptionDetails.text)); });
  const send = (method, params = {}) => new Promise((res, rej) => { const i = ++id; waiting.set(i, j => j.error ? rej(new Error(method + ' ' + JSON.stringify(j.error))) : res(j.result)); ws.send(JSON.stringify({ id: i, method, params })); });
  const ev = async e => { const r = await send('Runtime.evaluate', { expression: e, returnByValue: true, awaitPromise: true }); if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails)); return r.result.value; };
  await send('Page.enable'); await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 820, height: 1180, deviceScaleFactor: 1, mobile: false });
  await send('Emulation.setFocusEmulationEnabled', { enabled: true });
  await send('Page.navigate', { url: 'http://localhost:8765/battle.html' });
  for (let i = 0; i < 100; i++) { if (await ev('document.readyState') === 'complete') break; await sleep(200); }
  await send('Page.bringToFront');
  // 造一局三人同分 6/6/6，剩血分别 12 / 40 / 25
  const out2 = await ev(`(()=>{
    players.forEach((p,i)=>{ p.name=['爸爸','猕猴桃','小橙子'][i]; p.cards=CARDS.slice(i*3,i*3+3); });
    show('scResult'); scores=[6,6,6]; hpTotal=[12,40,25]; logLines=['第 1 轮：测试行'];
    finish();
    return { pods:[...document.querySelectorAll('.pod')].map(p=>p.querySelector('.nm').textContent.trim()+' | '+p.querySelector('.sc').textContent.trim()),
             note: document.querySelector('#logbox').textContent.includes('并列'), log: document.querySelector('#logbox').textContent.slice(-120) };
  })()`);
  await sleep(600);
  const { data } = await send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(OUT + '/28_收尾_并列按剩血排名.png', Buffer.from(data, 'base64'));
  console.log(JSON.stringify({ out: out2, errs }, null, 2));
  ws.close(); proc.kill('SIGTERM'); await sleep(400); process.exit(0);
})().catch(e => { console.log('FAILED', e.message); process.exit(1); });
