#!/usr/bin/env python3
"""静态自检：抽出 battle.html / index.html 的内联 JS 做语法检查，并核对语音素材。"""
import os, re, subprocess, json

ROOT = os.path.expanduser('~/mezastar-family')

def check(html_name):
    html = open(os.path.join(ROOT, html_name)).read()
    scripts = re.findall(r'<script>(.*?)</script>', html, re.S)
    if not scripts:
        print(html_name, '没有内联 script'); return
    big = max(scripts, key=len)
    tmp = f'/tmp/{html_name}.js'
    open(tmp, 'w').write(big)
    r = subprocess.run(['node', '--check', tmp], capture_output=True, text=True)
    print(f'{html_name}: 内联 JS {len(big)} 字符 → ' +
          ('语法 OK' if r.returncode == 0 else '语法错误:\n' + r.stderr[:400]))

def voices():
    d = os.path.join(ROOT, 'assets/voice')
    keys = ['start','awaken','crit','dodge','super','weak','ko','win','undo']
    ok, miss = [], []
    for k in keys:
        p = os.path.join(d, k + '.m4a')
        (ok if os.path.exists(p) and os.path.getsize(p) > 3000 else miss).append(k)
    print(f'语音素材: {len(ok)}/{len(keys)} 就绪' + (f'，缺 {miss}' if miss else ''))
    # 抽查一条的容器格式
    r = subprocess.run(['afinfo', os.path.join(d, 'crit.m4a')], capture_output=True, text=True)
    for line in r.stdout.splitlines():
        if 'Data format' in line or 'estimated duration' in line:
            print('  ', line.strip())

def main():
    for h in ('battle.html', 'index.html'):
        check(h)
    voices()
    # types.js 抽查
    t = open(os.path.join(ROOT, 'data/types.js')).read()
    d = json.loads(t[t.index('=') + 1:].strip().rstrip(';'))
    dual = sum(1 for v in d.values() if len(v.get('ms') or []) > 1)
    print(f'types.js: {len(d)} 张卡，其中双招式 {dual} 张')

if __name__ == '__main__':
    main()
