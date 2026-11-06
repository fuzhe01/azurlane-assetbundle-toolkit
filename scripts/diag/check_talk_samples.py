#!/usr/bin/env python3
"""§364 核实：全库到底有没有「有静态图 + 有 tap 语音 + 有该 tap 的正文」的皮肤。

## 为什么查（第 6 步 4 条失败里 2 条是这个）
```
talk_verify 挑样条件（L102-104）：
  if(text){ if(!out.paint && sk.image) out.paint=sk.key;
            if(!out.spine && sp.has(sk.key)) out.spine=sk.key;
            if(!out.live2d && l2.has(sk.key)) out.live2d=sk.key; }
⇒ 需要同时满足：① `e.tap[slot]` 存在 ② `w[slot]` 正文非空 ③ `sk.image` 非空
⇒ 实测 `{"paint":null, "spine":null, "live2d":"kubo_2", "total":264}`

⇒ 若全库**确实没有**这样的组合 ⇒ 这两条判据该改成「环境跳过」而不是 FAIL
⇒ 若**有**但挑不到 ⇒ 挑样判据错（真缺陷）
```

## 本脚本算三组交集
```
A. 有 tap 语音（e.tap 非空）且该 tap 有正文
B. A ∩ 有静态图（sk.image）
C. A ∩ 是 spine 皮肤（spineSkins 含该 key）
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts')

ROOT = r'D:\azurlane-assetbundle-toolkit'
G = os.path.join(ROOT, 'Output', 'gallery_v2')


def main():
    # 与 talk_verify 同源的三份数据
    idx = json.load(open(os.path.join(G, 'index.json'), encoding='utf-8'))
    sv = json.load(open(os.path.join(G, 'skin_voice.json'), encoding='utf-8'))
    sw = json.load(open(os.path.join(G, 'skin_words.json'), encoding='utf-8'))
    words = sw.get('w') or {}
    idmap = sw.get('m') or {}

    ships = idx.get('ships') or []
    nA = nB = nC = 0
    exB, exC = [], []
    nTapTotal = nTapWithText = 0
    for s in ships:
        for sk in (s.get('skins') or []):
            key = sk.get('key')
            if not key:
                continue
            e = sv.get(key) or {}
            tap = e.get('tap') or {}
            if not tap:
                continue
            nTapTotal += 1
            sid = idmap.get(key)
            w = words.get(sid) or {}
            hit = None
            for slot in ('touch_body', 'touch_special', 'touch_head'):
                if tap.get(slot) and (w.get(slot) or ''):
                    hit = slot
                    break
            if not hit:
                continue
            nTapWithText += 1
            nA += 1
            if sk.get('image'):
                nB += 1
                if len(exB) < 5:
                    exB.append((key, hit, s.get('name')))
            sp = s.get('spineSkins') or []
            if key in sp:
                nC += 1
                if len(exC) < 5:
                    exC.append((key, hit, s.get('name')))

    print('=== 全库交集统计 ===')
    print(f'  有 tap 语音的皮肤                      : {nTapTotal}')
    print(f'  其中该 tap 有正文（= A 集合）           : **{nA}**')
    print(f'  A ∩ 有静态图 sk.image（= paint 样本池） : **{nB}**')
    print(f'  A ∩ 是 spine 皮肤（= spine 样本池）     : **{nC}**')
    print()
    if exB:
        print('  paint 候选示例:')
        for x in exB:
            print('   ', x)
    if exC:
        print('  spine 候选示例:')
        for x in exC:
            print('   ', x)

    print('\n=== 判定 ===')
    if nB == 0 and nC == 0:
        print('  ✅ 全库**确实没有**这样的组合 ⇒ 两条判据应改为「环境跳过」')
    else:
        print(f'  ❌ 有候选（paint {nB} / spine {nC}）但挑不到 ⇒ **挑样判据错**，要修')
    return 0


if __name__ == '__main__':
    sys.exit(main())