#!/usr/bin/env python3
"""S447 阴性对照：向 gallery_src/index.html 注入一个**白名单外的直写**，
确认 verify_core_whitelist.py 会判红（否则那个 PASS 没有区分力）。

## 为什么必须做
```
判据 3 现在报「白名单外 0 处 ⇒ 通过」。
但「通过」必须能被破坏 —— 否则它可能是"扫描器什么都没看到"的假绿。
```
## 做法
```
① 备份 index.html
② 在 paramExec 块**之外**注入一行 core.setParameterValueById('ZZZ_TEST', 1)
③ 跑 verify_core_whitelist.py ⇒ **必须 退出码 1 + 报出 ZZZ_TEST 那行**
④ 还原原文（md5 必须与备份逐字节相同）
```
"""
import hashlib
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
P = os.path.join(ROOT, 'gallery_src', 'index.html')
V = os.path.join(ROOT, 'scripts', 'diag', 'verify_core_whitelist.py')
BAK = P + '.bak-s447'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    io.open(BAK, 'w', encoding='utf-8', newline='').write(
        io.open(P, encoding='utf-8', newline='').read())
    print('备份 md5: %s' % before)

    # 注入点：找一个**确定不在 paramExec 块内**的位置（文件末尾的前 30 行处）
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')
    # paramExec 块起点
    pe = None
    for i, l in enumerate(lines):
        if l.strip().startswith('const paramExec='):
            pe = i
            break
    # 注入到 paramExec 之前 200 行处（一定在块外）
    at = max(0, (pe or len(lines)) - 200)
    lines.insert(at, "    try{ core.setParameterValueById('ZZZ_TEST_S447', 1); }catch(e){}")
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('已注入违规直写到 L%d' % (at + 1))

    # 跑审计
    r = subprocess.run([sys.executable, V], cwd=ROOT, capture_output=True,
                       text=True, encoding='utf-8', errors='replace',
                       creationflags=0x08000000)
    out = (r.stdout or '') + (r.stderr or '')
    red = r.returncode != 0
    caught = 'ZZZ_TEST_S447' in out or str(at + 1) in out
    print('审计退出码: %d  判红=%s  抓到注入行=%s' % (r.returncode, red, caught))
    for l in out.splitlines():
        if 'ZZZ_TEST' in l or '白名单外' in l:
            print('   ', l.strip()[:100])

    # 还原
    io.open(P, 'w', encoding='utf-8', newline='').write(
        io.open(BAK, encoding='utf-8', newline='').read())
    os.remove(BAK)
    after = md5(P)
    print('还原 md5: %s  一致=%s' % (after, after == before))

    print('')
    print('=' * 72)
    ok = red and caught and after == before
    if ok:
        print('✅ 阴性对照通过：注入违规 ⇒ 审计判红并点名；还原后 md5 一致')
    else:
        print('❌ 阴性对照失败：red=%s caught=%s md5_same=%s' % (red, caught, after == before))
    print('=' * 72)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())