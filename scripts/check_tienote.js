// 验证并列说明条（#tieNote）：三种分数情形 — 6/6/6、8/5/5（第2/3名并列）、8/6/4（无并列）
const { spawn } = require('child_process');
const http = require('http'), fs = require('fs');
const WebSocket = (() => { try { return require('ws'); } catch (e) { return require('/Users/cruisewang/.hermes/cache/scratch/cdp/node_modules/ws'); } })();
const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const PORT = 9335, UDD = '/Users/cruisewang/.hermes/cache/scratch/cdp-profile3';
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
  for (let i = 0; i < 100; i++) { if (await ev('document.readyState') === 'complete' && await ev("typeof finish==='function'")) break; await sleep(200); }
  await send('Page.bringToFront');

  const cases = [
    { tag: '6/6/6', sc: [6,6,6], hp: [12,40,25], shot: '31_并列说明_666.png' },
    { tag: '8/5/5', sc: [8,5,5], hp: [200,15,60], shot: '32_并列说明_855.png' },
    { tag: '8/6/4', sc: [8,6,4], hp: [200,120,10], shot: null },
  ];
  const results = [];
  for (const c of cases) {
    const out = await ev(`(()=>{
      players.forEach((p,i)=>{ p.name=['爸爸','猕猴桃','小橙子'][i]; p.cards=CARDS.slice(i*3,i*3+3); });
      scores=${JSON.stringify(c.sc)}; hpTotal=${JSON.stringify(c.hp)}; logLines=['第 1 轮：测试行','第 2 轮：测试行','第 3 轮：测试行'];
      finish();
      const tn=document.querySelector('#tieNote'); const r=tn.getBoundingClientRect();
      const lb=document.querySelector('#logbox').getBoundingClientRect();
      return { case:'${c.tag}', pods:[...document.querySelectorAll('.pod')].map(p=>p.querySelector('.nm').textContent.trim()+' '+p.querySelector('.sc').textContent.trim()),
        noteText: tn.textContent, noteDisp: getComputedStyle(tn).display, noteTop: Math.round(r.top), noteH: Math.round(r.height),
        logTop: Math.round(lb.top), inViewport: r.top>=0 && r.bottom<=1180,
        logScrollable: document.querySelector('#logbox').scrollHeight > document.querySelector('#logbox').clientHeight + 2 };
    })()`);
    await sleep(400);
    if (c.shot) { const { data } = await send('Page.captureScreenshot', { format: 'png' }); fs.writeFileSync(OUT + '/' + c.shot, Buffer.from(data, 'base64')); out.shot = c.shot; }
    results.push(out);
  }
  console.log(JSON.stringify({ results, errs }, null, 2));
  ws.close(); proc.kill('SIGTERM'); await sleep(400); process.exit(0);
})().catch(e => { console.log('FAILED', e.message); process.exit(1); });
