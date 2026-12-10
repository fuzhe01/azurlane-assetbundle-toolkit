"""确定「HUD 12 组」应该是什么：从代码注释 + SIREN 参考反推。

## 已知
```
l2d_hud_data.js:1045 注释：「总装：一轮读全部 12 组」
collect() 实际返回：
  有载荷 10：machine / motion / state / diff / tap / view / override / paramList / play / palette
  空占位 4：zones / carried / rings / dots
  元数据 3：t / skinKey / group
```

## 问题
```
「12」到底指哪 12 个？
  10 + 2（从 4 个占位里选 2）？
  还是 10 + zones/carried/rings/dots 里的某两个？
  还是曾经有 12 个、后来砍了 2 个？
```

## 本脚本
```
① 全文搜 "12 组" / "十二组" / 相关注释，看有没有明确清单
② 搜 collect 的历史版本（git log），看字段增减
③ 列 SIREN 侧对应的概念，判断哪 2 个最可能是被漏掉的
```


## ⚠️ 本脚本是**清单工具，不是验证**
```
不做断言、不断言真伪、退出码恒 0（除非环境不可用）。
它的输出需要人读，不能当"通过"的凭据。
若要看真正的验证，请跑 verify_*.py。
```
"""
import io
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'


def sh(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', cwd=ROOT)
    return (r.stdout or '') + (r.stderr or '')


print('=== ① 全文搜「12 组」类表述 ===')
for f in ['gallery_src/l2d_hud_data.js', 'gallery_src/l2d_hud_panel.js',
          'gallery_src/l2d_hud.js']:
    p = ROOT + '\\' + f.replace('/', '\\')
    try:
        txt = io.open(p, encoding='utf-8', errors='replace').read()
    except OSError:
        continue
    for m in re.finditer(r'.{0,50}(12\s*组|十二组|12 个组).{0,50}', txt):
        line = txt[:m.start()].count('\n') + 1
        print('  %s:%d  %s' % (f, line, m.group(0).strip()[:90]))

print()
print('=== ② git 历史：collect 返回字段的变化 ===')
log = sh('git log --oneline -12 -- gallery_src/l2d_hud_data.js')
print(log[:600])

print()
print('=== ③ 各版本的 return 块字段（抽样）===')
for h in ['HEAD', 'HEAD~3', 'HEAD~6', 'HEAD~9']:
    src = sh('git show %s:gallery_src/l2d_hud_data.js' % h)
    if not src or 'fatal' in src[:100]:
        print('  %s: 取不到' % h)
        continue
    i = src.find('return {')
    if i < 0:
        print('  %s: 无 return {' % h)
        continue
    seg = src[i:i + 1500]
    keys = []
    for m in re.finditer(r'^\s{6,10}([a-zA-Z_][\w]*)\s*:', seg, re.M):
        k = m.group(1)
        if k not in keys:
            keys.append(k)
    print('  %-8s %d 个: %s' % (h, len(keys), ', '.join(keys[:18])))

print()
print('=== ④ SIREN 侧对应概念（判断哪 2 个缺失）===')
for rel in [r'.diag\ref_siren\SIREN-main\src\l2d\orchestrator.js',
            r'.diag\ref_siren\SIREN-main\src\l2d\fx\ring.js',
            r'.diag\ref_siren\SIREN-main\src\l2d\fx\colorPatches.js']:
    p = ROOT + '\\' + rel.replace('/', '\\')
    try:
        txt = io.open(p, encoding='utf-8', errors='replace').read()
    except OSError:
        print('  %s 不存在' % rel)
        continue
    # 找导出的函数名
    names = re.findall(r'export\s+(?:function|const)\s+(\w+)', txt)
    print('  %-24s 导出: %s' % (rel.split('\\')[-1], ', '.join(names[:8]) or '（无）'))