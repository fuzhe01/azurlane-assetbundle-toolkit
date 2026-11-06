#!/usr/bin/env python3
"""§323 修活缺陷：`my.off` 解绑的名字与 `on` 不一致 ⇒ 监听泄漏。

## 缺陷（子代理审核发现）
```
注册：`mdl.internalModel.on('afterMotionUpdate', stateApply)`   （§311 改的，L9189）
解绑：`mdl.internalModel.off('beforeModelUpdate', stateApply)`  （L11101，**没跟着改**）
⇒ stateApply **永远不会被解绑**
⇒ 切皮肤 / 切标签后旧 stateApply 留在旧 model 上，每帧多跑一份
   · 若旧 core 已 destroy ⇒ 写入被 catch 吞掉（无症状，但每帧白跑）
   · 若 core 仍存活 ⇒ **串写**（两代 stateApply 同时裁决同一批参数）
```

**这是「一行修复带出的新缺陷」——§311 改了 on，没同步改 off。**

## 本脚本
```
只改 L11101 的 `off('beforeModelUpdate', stateApply)` → `off('afterMotionUpdate', stateApply)`
⚠️ 不顺手改其它监听：`_pinT` / `_frz` / 视线 beforeModelUpdate / 口型 ticker
   那些仍在 beforeModelUpdate（各有归属），需要逐个核实，不在本次范围
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

OLD = "try{mdl.internalModel.off('beforeModelUpdate', stateApply);}catch(e){}"
NEW = ("/* §323：名字必须与 on 一致 —— §311 把 on 改成 afterMotionUpdate 时漏改这里，"
       "导致 stateApply 永不解绑、每帧多跑一份 */\n"
       "      try{mdl.internalModel.off('afterMotionUpdate', stateApply);}catch(e){}")


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if "off('afterMotionUpdate', stateApply)" in text:
        print('⊘ 已修')
        return 0
    if OLD not in text:
        print('✗ 锚点不存在')
        return 1
    if text.count(OLD) != 1:
        print(f'✗ 锚点出现 {text.count(OLD)} 次')
        return 1
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text.replace(OLD, NEW, 1))
    print(f'✅ 已修  md5 {before} → {md5(P)}')
    # 顺带列出其它在 my.off 里解绑的名字，供下一步核实
    for i, l in enumerate(text.split('\n')):
        if '.off(' in l:
            print(f'   其它 off: L{i+1}  {l.strip()[:110]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())