#!/usr/bin/env python3
"""Seedance（火山方舟视频生成）调用脚本：建任务 → 轮询 → 下载 mp4。

用法：
  python3 seedance.py gen --prompt "..." --out assets/finisher/ko1.mp4 [--model M] [--duration 5] [--ratio 16:9] [--res 720p] [--audio]
  python3 seedance.py poll <task_id> [--out file.mp4]
"""
import argparse, json, os, sys, time, urllib.request, urllib.error

BASE = 'https://ark.cn-beijing.volces.com/api/v3'


def _load_key():
    """ARK_API_KEY 从环境或 ~/.hermes/.env 读（不写进仓库）。"""
    k = os.environ.get('ARK_API_KEY')
    if k:
        return k
    env = os.path.expanduser('~/.hermes/.env')
    if os.path.exists(env):
        for line in open(env):
            line = line.strip()
            if line.startswith('ARK_API_KEY='):
                return line.split('=', 1)[1].strip().strip('"\'')
    raise SystemExit('缺 ARK_API_KEY：写进 ~/.hermes/.env 或 export 到环境里')


KEY = _load_key()
MODEL = 'doubao-seedance-2-6-261215'          # 默认用最新 pro；便宜可换 2-5-flash-261115 / 2-0-fast-260128


def call(method, path, payload=None, timeout=120):
    url = BASE + path
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {KEY}',
        'User-Agent': 'mezastar-family/1.0',
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode()[:600]
        raise SystemExit(f'HTTP {e.code}: {body}')


def gen(a):
    payload = {
        'model': a.model,
        'content': [{'type': 'text', 'text': a.prompt}],
        'ratio': a.ratio,
        'duration': a.duration,
        'resolution': a.res,
        'watermark': False,
    }
    if a.audio:
        payload['generate_audio'] = True
    if a.seed:
        payload['seed'] = a.seed
    r = call('POST', '/contents/generations/tasks', payload)
    tid = r.get('id')
    print('task_id:', tid, flush=True)
    open('/tmp/seedance_last_task.txt', 'w').write(tid or '')
    if not tid:
        print(json.dumps(r, ensure_ascii=False)[:800]); return
    if a.out:
        download(tid, a.out, a.timeout)


def download(tid, out, timeout=600):
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout:
        r = call('GET', f'/contents/generations/tasks/{tid}')
        st = r.get('status')
        if st != last:
            print(f'  [{int(time.time()-t0)}s] status={st}', flush=True)
            last = st
        if st == 'succeeded':
            url = (r.get('content') or {}).get('video_url')
            if not url:
                print('没有 video_url:', json.dumps(r, ensure_ascii=False)[:500]); return
            os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
            urllib.request.urlretrieve(url, out)
            print(f'✓ 下载完成 {out}  ({os.path.getsize(out)/1024/1024:.2f} MB)')
            print('url(24h有效):', url[:120])
            return
        if st in ('failed', 'cancelled', 'expired'):
            print('失败:', json.dumps(r, ensure_ascii=False)[:600]); return
        time.sleep(8)
    print('超时未完成，task_id:', tid)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    g = sub.add_parser('gen')
    g.add_argument('--prompt', required=True)
    g.add_argument('--out')
    g.add_argument('--model', default=MODEL)
    g.add_argument('--duration', type=int, default=5)
    g.add_argument('--ratio', default='16:9')
    g.add_argument('--res', default='720p')
    g.add_argument('--audio', action='store_true')
    g.add_argument('--seed', type=int)
    g.add_argument('--timeout', type=int, default=900)
    q = sub.add_parser('poll')
    q.add_argument('task_id')
    q.add_argument('--out')
    q.add_argument('--timeout', type=int, default=900)
    a = p.parse_args()
    if a.cmd == 'gen':
        gen(a)
    else:
        download(a.task_id, a.out, a.timeout)
