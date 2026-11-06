#!/usr/bin/env python3
"""打印 vendor 里 `beforeModelUpdate` 之前的完整代码段，判断谁在动参数。

## 为什么要这一条
```
已确认顺序：afterMotionUpdate → saveParameters → expression → eyeBlink → physics → pose
            → beforeModelUpdate → model.update() → loadParameters()
⇒ 若把我们的写入挪到 afterMotionUpdate，**后面这 4 个还会动参数**
⇒ 必须知道：它们动的是「哪些参数」，会不会覆盖玩家的开关参数
```
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
VENDOR = os.path.join(ROOT, 'gallery_src', 'vendor', 'live2d',
                      'pixi-live2d-display-cubism4-patched.js')

NEEDLE = '"beforeModelUpdate"'


def main():
    t = open(VENDOR, encoding='utf-8', errors='ignore').read()
    i = t.find(NEEDLE)
    if i < 0:
        print('找不到 beforeModelUpdate')
        return 1

    print('=' * 100)
    print('beforeModelUpdate 之前 1400 字符（原样）')
    print('=' * 100)
    seg = t[max(0, i - 1400):i + 60]
    # 按行折断以便阅读（vendor 是压缩过的，手动在 ; 后换行）
    out = []
    cur = ''
    for ch in seg:
        cur += ch
        if ch in ';{}':
            out.append(cur.strip())
            cur = ''
    if cur.strip():
        out.append(cur.strip())
    for line in out:
        if line:
            print('  ' + line[:150])

    print('\n' + '=' * 100)
    print('搜「这 4 个环节里有谁用 setParameterValue / addParameterValue」')
    print('=' * 100)
    # 在 afterMotionUpdate 到 beforeModelUpdate 之间找写参数调用
    a = t.find('"afterMotionUpdate"')
    b = i
    if a > 0 and b > a:
        mid = t[a:b]
        import re
        for m in re.finditer(r'(setParameterValue\w*|addParameterValue\w*|multiplyParameterValue\w*)',
                             mid):
            s = mid[max(0, m.start() - 60):m.end() + 40].replace('\n', ' ')
            print('  …' + s[-100:])
    return 0


if __name__ == '__main__':
    sys.exit(main())
