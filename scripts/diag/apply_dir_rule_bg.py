"""把 98 张（commonbg 87 + helpbg 11）按目录规则写入 labels。

## 为什么只写这 98 张
```
commonbg/ 在游戏里就是「界面背景」（主界面/建造/商城/活动页背景）——
           它们是 UI 底图，不是剧情场景，**结构上没有角色**。
helpbg/   是「帮助页底图」，同理。
⇒ 这是**结构性事实**，不依赖图像识别，可以自动判 0。
```

## 为什么不写另外 24 张
`loadingbg/`（18）+ `bg/bg_wuaihuilang_*`（6）需要图像判断，
而我的判据体检结果是 **召回 83% / 精确 58%**（F1 0.68）——
精确率不够，会自动把约 40% 的无角色图误标成有角色。
虽然「误标有角色」比「漏掉」安全（默认视图只隐藏无角色），
但用户要求的是准确标注，所以这 24 张留人工。

## 用法
```
py -3 scripts/diag/apply_dir_rule_bg.py          # 预览
py -3 scripts/diag/apply_dir_rule_bg.py --apply  # 写入
```
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
RAW = os.path.join(ROOT, 'Output', 'Raw')
CF = os.path.join(ROOT, 'inputs', 'gamecfg', 'bg_char_flags.json')

DIR_RULES = {
    'commonbg': '界面底图（主界面/建造/商城/活动页，结构上无角色）',
    'helpbg': '帮助页底图（结构上无角色）',
}

cf = json.load(io.open(CF, encoding='utf-8'))
labels = cf.get('labels') or {}

on_disk = set()
for d in os.listdir(RAW):
    p = os.path.join(RAW, d)
    if not os.path.isdir(p):
        continue
    for f in os.listdir(p):
        if f.endswith('.png'):
            on_disk.add(f'{d}/{f[:-4]}')

todo = sorted(k for k in on_disk
              if k not in labels and k.split('/')[0] in DIR_RULES)
print(f'可自动判定的（目录规则）: {len(todo)}')
from collections import Counter
print(f'  按目录: {dict(Counter(k.split("/")[0] for k in todo))}')

left = sorted(k for k in on_disk
              if k not in labels and k.split('/')[0] not in DIR_RULES)
print(f'需人工判定: {len(left)}')
for k in left:
    print(f'    {k}')

if '--apply' not in sys.argv:
    print('\n（预览模式，未写入。加 --apply 执行）')
    sys.exit(0)

for k in todo:
    labels[k] = 0
cf['labels'] = labels
cf['counts'] = {'rows': len(labels),
                'has': sum(1 for v in labels.values() if v == 1),
                'no': sum(1 for v in labels.values() if v == 0)}
cf['dir_rule_applied'] = {
    'commonbg / helpbg → 0': len(todo),
    'note': ('目录规则：commonbg 是界面底图、helpbg 是帮助页底图，'
             '结构上无角色。其余 24 张（loadingbg 18 + bg/wuaihuilang 6）'
             '需人工判定，未在此写入。'),
}
io.open(CF, 'w', encoding='utf-8', newline='\n').write(
    json.dumps(cf, ensure_ascii=False, indent=1))
print(f'\n[APPLY] 写入 {len(todo)} 条')
print(f'  counts: rows={len(labels)} has={cf["counts"]["has"]} no={cf["counts"]["no"]}')
print(f'  仍缺: {len(left)} 张需人工')