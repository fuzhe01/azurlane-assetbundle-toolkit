#!/usr/bin/env python3
"""S471 决定性验证：headClick 在 aersasi_3 上失败，是否由 §461 初始化 Override 引起？

## 方法（A/B 二分）
```
A 组（当前）：index.html 含 §461 初始化 Override（md5 6ac5ecac…）
B 组（回退）：把 §461 那一段临时移除（其余不变）⇒ 跑 headClick
判据：
  · 若 A 红 B 也红 ⇒ **与 §461 无关**（既有问题）
  · 若 A 红 B 绿 ⇒ §461 引入 ⇒ 必须修
```

## 为什么只跑 headClick 不跑全量
```
interact_verify 全量 6 个模型约 8 分钟；但 headClick 在 aersasi_3 上是第 3 个
⇒ 用 INTV_MODELS 环境变量（若支持）限定；否则跑全量但只看 headClick 结果
```
"""
import hashlib
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
IDX = os.path.join(ROOT, 'gallery_src', 'index.html')
BAK = IDX + '.bak-s471'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(IDX)
    print('当前 index.html md5: %s' % before)

    text = io.open(IDX, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 定位 §461 块的起止（从 S461 注释行到 `      }` 结束）
    si = ei = None
    for i, l in enumerate(lines):
        if 'S461' in l and '初始化 Override' in l and '═══' in l:
            si = i
            break
    if si is None:
        print('FAIL: cannot find S461 block start')
        return 1
    # 从 si 往下找 `if(!_initOvDone[sk.key]){` 之后的收尾
    j = si
    while j < len(lines) and 'if(!_initOvDone[sk.key]){' not in lines[j]:
        j += 1
    if j >= len(lines):
        print('FAIL: cannot find init guard')
        return 1
    # 从 j 开始配对大括号
    depth = 0
    k = j
    while k < len(lines):
        depth += lines[k].count('{') - lines[k].count('}')
        if depth <= 0 and k > j:
            ei = k
            break
        k += 1
    if ei is None:
        print('FAIL: cannot find block end')
        return 1
    print('S461 块: L%d ~ L%d（%d 行）' % (si + 1, ei + 1, ei - si + 1))

    # 备份 + 移除
    io.open(BAK, 'w', encoding='utf-8', newline='').write(text)
    lines[si:ei + 1] = ['      /* S471 A/B 对照：临时移除 §461 初始化 Override */']
    io.open(IDX, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('已移除；新 md5 %s' % md5(IDX))

    # 部署
    r = subprocess.run([sys.executable, 'scripts/deploy_gallery.py'], cwd=ROOT,
                       capture_output=True, text=True, encoding='utf-8',
                       errors='replace', creationflags=0x08000000)
    print('deploy: %s' % (r.stdout or '').strip().split('\n')[-1][:80])

    # 语法检查
    r2 = subprocess.run([sys.executable, 'scripts/diag/check_js_balance.py'], cwd=ROOT,
                        capture_output=True, text=True, encoding='utf-8',
                        errors='replace', creationflags=0x08000000)
    print('js_balance: %s' % (r2.stdout or '').strip().split('\n')[-1][:80])

    print('')
    print('=' * 74)
    print('现在请手动跑: python scripts/diag/interact_verify.py')
    print('然后执行: python scripts/diag/fix_s471_restore.py  以恢复原文')
    print('=' * 74)
    return 0


if __name__ == '__main__':
    sys.exit(main())