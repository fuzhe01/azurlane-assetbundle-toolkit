#!/usr/bin/env python3
"""verify_l2d_expression.py — 验证 Live2D 画廊的**表情面板**（建议 §5.3）。

## 真源依据（`view/helper/shipexpressionhelper.lua`）
```lua
:117  setImageSprite(..., GetSpriteFromAtlas("paintingface/" .. name, idx))
:105  idx 为空 ⇒ setActive(false)   （隐藏）
```

## 关键语义（决定了判据形态）
```
表情**不是 Live2D 参数**，不写 core
它是从 `paintingface/<painting>` 图集取名为 "1"/"2" 的 **2D sprite**
画廊实现 = 绝对定位的 <img> overlay
⇒ 判据必须落在"**图片真的加载了**"（naturalWidth>0），
  而不是"函数返回了 true"（那只是状态标签，会恒绿）
```

## 命名空间错位（S1091 修的坑）
```
`curSkin.key`      = `dunkeerke_2`     （页面 skin key）
`expression` 表键  = `dunkeerke` / `dunkeerke_3`   ← **不是同一命名空间**
`Paintingface` 文件 = `dunkeerke_1.png` / `dunkeerke_2.png` …
⇒ 必须三级回退：painting → key → 去尾号前缀
```

## 用法
```
py -3 scripts/diag/verify_l2d_expression.py                 # 用默认两个样本
py -3 scripts/diag/verify_l2d_expression.py --ship ougen_8  # 指定样本
```

## 判据（阳性 + 阴性，缺一不可）
```
✅ 阳性：真存在的索引 ⇒ 图片 naturalWidth > 0（载荷，不是标签）
✅ 阴性①：不存在的索引 '99' ⇒ overlay 被移除（区分力）
✅ 阴性②：空索引 '' ⇒ 隐藏（真源 :105）
```
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

DEFAULT_URL = 'http://127.0.0.1:8778/gallery_v2/index.html'

JS_KEYS = ("(()=>{try{return JSON.stringify(window.__l2ExprKeys?window.__l2ExprKeys():null)}"
           "catch(e){return 'EXC'}})()")
JS_LIST = ("(()=>{try{return JSON.stringify(window.__l2ExprList?window.__l2ExprList():null)}"
           "catch(e){return 'EXC'}})()")
JS_SET = ("(()=>{try{return String(window.__l2ExprSet?window.__l2ExprSet(%r):'NO_FN')}"
          "catch(e){return 'EXC '+e}})()")
JS_IMG = ("(()=>{try{const st=window.__l2ExprState; if(!st||!st.el) return 'NO_IMG';"
          "return JSON.stringify({src:st.el.src.split('/').pop(),w:st.el.naturalWidth});}"
          "catch(e){return 'EXC'}})()")


def _has_img(r):
    """判据落在载荷：图片真的解码出来（naturalWidth>0）。"""
    return isinstance(r, str) and r.startswith('{') and '"w":' in r and '"w":0' not in r


def check(pg, ship, label):
    import cdp_helper
    url = DEFAULT_URL + '?ship=' + ship
    pg = cdp_helper.open_page(url, win=(1400, 1000), tag='exprv')
    rows = []
    try:
        time.sleep(5)
        keys = pg.ev(JS_KEYS)
        lst = pg.ev(JS_LIST)
        print('=== %s  ship=%s ===' % (label, ship))
        print('  候选键: %s' % keys)
        print('  表情清单: %s' % lst)
        nonempty = isinstance(lst, str) and lst not in ('null', '[]')
        rows.append(('清单非空', nonempty, lst))

        got = False
        for idx in ('1', '2'):
            pg.ev(JS_SET % idx)
            time.sleep(0.8)
            r = pg.ev(JS_IMG)
            h = _has_img(r)
            got = got or h
            rows.append(('阳性 set(%s)' % idx, h, r))
            print('  %s 阳性 set(%r) ⇒ %s' % ('✅' if h else '⛔', idx, r))
        rows.append(('阳性组总体出图', got, ''))
        print('  ⇒ 阳性组: %s' % ('✅ 出图' if got else '⛔ 全无图'))

        pg.ev(JS_SET % '99')
        time.sleep(1.2)
        r = pg.ev(JS_IMG)
        rows.append(("阴性 set('99') 被移除", r == 'NO_IMG', r))
        print('  %s 阴性 set(\'99\') ⇒ %s' % ('✅' if r == 'NO_IMG' else '⛔', r))

        pg.ev(JS_SET % '')
        time.sleep(0.5)
        r2 = pg.ev(JS_IMG)
        rows.append(("阴性 set('') 隐藏", r2 == 'NO_IMG', r2))
        print('  %s 阴性 set(\'\') ⇒ %s' % ('✅' if r2 == 'NO_IMG' else '⛔', r2))
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', action='append', default=None,
                    help='测试样本（可多次）；默认 dunkeerke + ougen_8')
    ap.add_argument('--out', default=None, help='结果 json 落地路径')
    a = ap.parse_args()

    ships = a.ship or ['dunkeerke', 'ougen_8']
    labels = {'dunkeerke': '三级回退样例', 'ougen_8': '直接命中样例'}

    import cdp_helper  # noqa: F401
    allrows = {}
    for s in ships:
        allrows[s] = check(None, s, labels.get(s, s))

    print('\n=== 汇总 ===')
    bad = 0
    for s, rows in allrows.items():
        n_ok = sum(1 for _, ok, _ in rows if ok)
        n = len(rows)
        if n_ok != n:
            bad += 1
        print('  %-16s %d/%d' % (s, n_ok, n))

    if a.out:
        json.dump(allrows, open(a.out, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        print('→ %s' % a.out)

    print('\n结论: %s' % ('全部通过' if bad == 0 else '%d 个样本未通过' % bad))
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())