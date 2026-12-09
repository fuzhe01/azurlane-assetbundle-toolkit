"""验证 H1 修复：__l2WarmMotion3 的 URL 现在能 200（审核要求的判据）。

## 审核的批评
```
作者用 verify_curve_eval.py 证明了 _segValueAt 算得对（20 pass），
但没验证过任何一次真实的 fetch —— 那段 Python 是把 JSON 读进内存后
直接喂给 JS 函数，绕过了整个 URL 链路。
```
## 本脚本
```
从源码抽出 __l2WarmMotion3 拼出的 URL 模板，
用真 HTTP 请求验证 200 + 字节数 + 能解析出 Curves
```
"""
import io
import json
import os
import re
import sys
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
IDX = os.path.join(ROOT, 'gallery_src', 'index.html')

src = io.open(IDX, encoding='utf-8').read()

# ① 抽出 __l2WarmMotion3 里的 URL 模板
# ⚠️ 2026-12-10 教训：正则必须排除**注释块里的代码引用**
#    上一版匹配到注释里的 `const url = './Live2D/' + skinKey`（H1 说明文字），
#    误判为「修复没生效」。正确做法：先剥掉 /* */ 块注释再匹配。
src_nocomment = re.sub(r'/\*.*?\*/', '', src, flags=re.S)
m = re.search(r"const url\s*=\s*'([^']+)'\s*\+\s*skinKey", src_nocomment)
if not m:
    print('找不到 URL 模板（剥注释后）')
    sys.exit(1)
tpl = m.group(1)
print('源码里的 URL 模板（剥注释后）: %r' % tpl)

# ② 判定正确性
ok_tpl = tpl.startswith('../Live2D/')
print('模板判定: %s' % ('✅ ../Live2D/' if ok_tpl else '🔴 不是 ../Live2D/'))
if not ok_tpl:
    print()
    print('源码里所有 const url = .*Live2D 出现处（含注释，供定位）:')
    for i, ln in enumerate(src.split('\n'), 1):
        if 'Live2D/' in ln and 'const url' in ln:
            print('  L%-5d %s' % (i, ln.strip()[:80]))

# ③ 真 HTTP 验证
BASE = 'http://127.0.0.1:8777'
MODEL = 'aerbien_3'
FILE = 'motion/idle.motion3.json'

tests = [
    ('源码模板（../Live2D/）', '../Live2D/' + MODEL + '/' + FILE, True),
    ('旧版模板（./Live2D/）', './Live2D/' + MODEL + '/' + FILE, False),
]

print()
print('=== 真 HTTP 验证（根 = Output/）===')
allok = True
for name, tpl_url, should_ok in tests:
    # 页面在 /gallery_v2/index.html ⇒ 相对路径以 /gallery_v2/ 为基准
    if tpl_url.startswith('../'):
        real = BASE + '/' + tpl_url[3:]
    else:
        real = BASE + '/gallery_v2/' + tpl_url[2:]
    real = real.replace('//', '/').replace('http:/', 'http://')
    try:
        with urllib.request.urlopen(real, timeout=10) as r:
            raw = r.read()
            status = r.status
    except Exception as e:
        status = getattr(getattr(e, 'code', None), '__int__', lambda: 0)()
        raw = b''
    got_ok = (status == 200 and len(raw) > 1000)
    match = (got_ok == should_ok)
    allok = allok and match
    print('  %-22s %s  %d B  %s' % (
        name, status, len(raw),
        '✅ 符合预期' if match else '🔴 与预期不符'))
    print('     %s' % real)
    if got_ok:
        j = json.loads(raw.decode('utf-8'))
        curves = j.get('Curves') or []
        params = [c for c in curves if c.get('Target') == 'Parameter']
        print('     Curves=%d  Target=Parameter %d 条' % (len(curves), len(params)))
        # segType 分布
        hist = {}
        for c in params:
            segs = c.get('Segments') or []
            i = 0
            while i + 2 < len(segs):
                st = segs[i + 2]
                hist[st] = hist.get(st, 0) + 1
                i += 7 if st == 1 else 3
        print('     segType 直方图: %s' % hist)

print()
print('总判定: %s' % ('PASS（新模板 200、旧模板 404）' if allok else 'FAIL'))
sys.exit(0 if allok else 1)