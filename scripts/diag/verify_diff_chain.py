"""端到端验证 H1/H2/#1/#2/#4 的完整链路（审核要求：不能只测部件）。

## 审核的批评
```
「改对了部件，整机不工作」
H1 的 URL 修好了，但预热调用点 skinKey 恒为空 ⇒ fetch 一次都不发
```
## 本脚本的判据（静态可判定部分）
```
① 预热调用点的 skinKey 来源必须是 sk.key（不是 __l2SkinKey）
② 写端 key 与读端 skinKey 必须同源
③ __l2MotionTime 必须用 _timingOf（不是 userTimeSeconds / 墙钟）
④ __l2play 必须触发换组重预热
⑤ 真 HTTP：URL 模板 200
```
"""
import io
import re
import sys
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
IDX = ROOT + r'\gallery_src\index.html'
DATA = ROOT + r'\gallery_src\l2d_hud_data.js'

src = io.open(IDX, encoding='utf-8').read()
data = io.open(DATA, encoding='utf-8').read()
# 剥块注释（避免被说明文字骗）
src_nc = re.sub(r'/\*.*?\*/', '', src, flags=re.S)
data_nc = re.sub(r'/\*.*?\*/', '', data, flags=re.S)

pass_ = 0
fail = 0


def ok(n):
    global pass_
    pass_ += 1
    print('  ok   ' + n)


def bad(n, d=''):
    global fail
    fail += 1
    print('  FAIL ' + n + ('  ' + d if d else ''))


def check(n, cond, d=''):
    if cond:
        ok(n)
    else:
        bad(n, d)


print('=== ① 预热调用点用 sk.key（不是 __l2SkinKey）===')
# 找 renderLive2D 里的预热调用
m = re.search(r'__l2WarmMotion3\(String\(sk\.key\)', src_nc)
check('★ 预热调参用 String(sk.key)', bool(m),
      '应出现 __l2WarmMotion3(String(sk.key), ...)')

# 确认老的 __l2SkinKey 调用已不在预热路径
old_pat = re.search(r'const sk = .*__l2SkinKey.*\n.*if\(sk\) __l2WarmMotion3', src_nc)
check('★ 老的 __l2SkinKey 预热路径已移除', old_pat is None,
      '仍存在 const sk = __l2SkinKey(); if(sk) WarmMotion3')

print()
print('=== ② 写端/读端 skinKey 同源 ===')
# 写端（__l2play 包装里）
w = re.search(r'im2\.settings\.name', src_nc)
check('★ 写端(play包装)用 settings.name', bool(w),
      '应出现 im2.settings.name')

# 读端（l2d_hud_data 的 currentSkinKey）
r_ = re.search(r'im\.settings\.name', data_nc)
check('★ 读端(currentSkinKey)用 settings.name', bool(r_),
      '应出现 im.settings.name')

# 且有 __l2WarmMotion3(String(sk.key)) 与 settings.name 一致性的依据
check('★ renderLive2D 的 sk.key 用于预热（与 settings.name 同源）',
      bool(re.search(r'__l2WarmMotion3\(String\(sk\.key\)', src_nc)))

print()
print('=== ③ __l2MotionTime 用 _timingOf（不是死字段）===')
mt = re.search(r'window\.__l2MotionTime\s*=\s*function\s*\(\)\s*\{(.*?)\n\s*\}',
               src_nc, re.S)
if mt:
    body = mt.group(1)
    check('★ 用 _timingOf', '_timingOf' in body, 'body 里没有 _timingOf')
    check('★ 用 _curEntry', '_curEntry' in body, 'body 里没有 _curEntry')
    check('★ 不再引用 userTimeSeconds', 'userTimeSeconds' not in body,
          '仍引用 vendor 不存在的字段')
    check('★ 不再引用 state.currentMotion', 'currentMotion' not in body,
          '仍引用 vendor 不存在的字段')
    check('★ 不再用墙钟差 __l2MotionStartedAt', '__l2MotionStartedAt' not in body,
          '仍用墙钟')
    check('★ 返回 elapsed', 'elapsed' in body, 'body 里没有 elapsed')
else:
    bad('找到 __l2MotionTime 定义', '正则未命中')

print()
print('=== ④ __l2play 触发换组重预热 ===')
pw = re.search(r'__l2PlayWarmHook', src_nc)
check('★ 存在 __l2PlayWarmHook', bool(pw))
if pw:
    seg = src_nc[pw.start():pw.start() + 1800]
    check('★ 换组时检查 cache', '__l2Motion3Cache' in seg)
    check('★ 缺键时调 __l2WarmMotion3', '__l2WarmMotion3(' in seg)
    check('★ 包装后返回原函数结果', 'return r' in seg)

print()
print('=== ⑤ 真 HTTP：URL 模板 ===')
m2 = re.search(r"const url\s*=\s*'([^']+)'\s*\+\s*skinKey", src_nc)
if m2:
    tpl = m2.group(1)
    check('★ 模板是 ../Live2D/', tpl == '../Live2D/', 'got ' + repr(tpl))
    real = 'http://127.0.0.1:8777/Live2D/aerbien_3/motion/idle.motion3.json'
    try:
        with urllib.request.urlopen(real, timeout=10) as r:
            raw = r.read()
        check('★ 真 HTTP 200', r.status == 200, 'status=' + str(r.status))
        check('★ 字节数 > 100KB', len(raw) > 100000, str(len(raw)))
    except Exception as e:
        bad('★ 真 HTTP 200', str(e)[:70])
else:
    bad('找到 URL 模板', '正则未命中')

print()
print('=== ⑥ 缓存键格式两端一致 ===')
# 写端 key 拼接
wk = re.search(r"const key = skinKey \+ '\|' \+ group", src_nc)
check('★ 写端 key = skinKey|group', bool(wk))
# 读端 key 拼接
rk = re.search(r"cache\[skinKey \+ '\|' \+ group\]", data_nc)
check('★ 读端 key = skinKey|group', bool(rk))

print()
print('=' * 60)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 60)
sys.exit(0 if fail == 0 else 1)