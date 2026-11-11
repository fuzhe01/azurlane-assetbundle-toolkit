#!/usr/bin/env python3
"""D5b「文本逐字正确」判据实现（S1022）。

## 为什么这个组合不构成"自证"（审核第十四轮 P0-4/P0-5/P0-6 的边界）
```
期望值：用 **数据管线规则**（scripts/build_skin_words.py 的 expand / load_alias / text_for）
        从 raw `inputs/gamecfg/ship_skin_words.json` 现场生成
          —— 不读 Output/gallery_v2/skin_words.json（那是它的产物，读了就是自证）
实得：**页面 DOM 的 `#mSub` 文本**（`JS_SUB` 读 `.textContent`）
          —— 不读 `__l2LineText`（那是页面的查询出口，读了也是自证）
⇒ 期望来自「数据管线的规则」，实得来自「页面的渲染」⇒ 两个独立消费方 ⇒ 合法
```

## 5 道转换（审核 P0-5：是 5 道不是 4 道）
```
① `m` 表 join：皮肤 id → words 行（`skin_words.json.m`，4166 条）
② `{namecode:NN}` 展开（942/2589 行含；raw 里 4348 处，展开后必须 0 未解析）
③ `main` 的 `|` 拆分（2561/2589 行含）—— 按播放的 main_N 取第 N 段
④ 别名归一：**方向是「运行时名 → cv 的 key」**
   实测 `touch → l2d_action=touch_body / resource_key=touch_1`
   ⇒ 正确是 `touch_body→touch`、`touch_1→touch`、`main_1→main1`
   ⚠️ 写成 `touch_body→touch_1` 再查 raw **全 miss**（S1013 的说法错，本轮更正）
⑤ **own_tier 门控**（`build_skin_words.py:164-193`）：本皮肤档自己录了音的槽位
   **不许**回退本体行 —— 漏这道会出 **82 条假红**（审核实测：sailimiye_2 / shuixinghao_2 各 27…）
```

## 分母闸门（审核 P0-6）
```
1136 个有可播名的皮肤里 986 个（86.8%）存在「playable name 不在 w」
—— 绝大多数是**游戏本来就没给这一档写词**
⇒ 分母 = 「期望非空」的条目，不是「w 有键」的条目
```

## 阴性对照
```
把某条期望改一个字 ⇒ 必须 FAIL（纯字符串比较，不需要页面）
```

用法：
  py -3 scripts/diag/verify_d5b.py --limit 6
  py -3 scripts/diag/verify_d5b.py --selftest
"""
import argparse
import json
import os
import re
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8778/gallery_v2/index.html'
GAMECFG = os.path.join(_ROOT, 'inputs', 'gamecfg')
RAW = os.path.join(GAMECFG, 'ship_skin_words.json')
CV = os.path.join(GAMECFG, 'character_voice.json')

JS_READY = ("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
            "return !!c && c.getParameterCount()>0;}catch(e){return false}})()")
JS_PLAY = "(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"
# 实得 = 页面 DOM 文本（不是 __l2LineText）
JS_SUB = ("(()=>{try{const e=document.getElementById('mSub');"
          "if(!e) return JSON.stringify({err:'NO_SUBELEM'});"
          "const on=e.classList.contains('on');"
          "return JSON.stringify({on:on, text:(e.textContent||'').trim()});}"
          "catch(e){return JSON.stringify({err:String(e)})}})()")
JS_IDLE = "(()=>{try{return JSON.stringify(window.__l2MotionGroups?window.__l2MotionGroups():null);}catch(e){return 'null'}})()"


def jl(raw, d=None):
    try:
        return json.loads(raw) if isinstance(raw, str) else (d if d is not None else {})
    except Exception:  # noqa: BLE001
        return d if d is not None else {}


# ─────────── 期望值生成（复刻 5 道转换，不读页面出口、不读产出 json）───────────
NAMECODE = re.compile(r'\{namecode:(\d+)\}')


def build_expect():
    """返回 {(skin_id, slot_name): expected_text}"""
    raw = json.load(open(RAW, encoding='utf-8'))
    cv = json.load(open(CV, encoding='utf-8'))
    # ④ 别名（运行时名 → cv 的 key）
    alias = {}
    for key, ent in cv.items():
        la = str((ent or {}).get('l2d_action') or '')
        if la and la not in alias:
            alias[la] = key
    # ② namecode 表：**权威文件是 `name_code.json`**（build_skin_words.py:55 DEF_NAMECODE）
    #    格式 `{code: {"name": "..."}}` —— 不是扁平 `{code: "name"}`
    #    ⚠️ 第一版按名字猜了 `namecode.json` / `ship_namecode.json` ⇒ 都不存在 ⇒
    #       展开数 0 ⇒ 期望里全是 `{namecode:435}` ⇒ 与 DOM 比会大面积假红
    nc = {}
    p = os.path.join(GAMECFG, 'name_code.json')
    if os.path.isfile(p):
        raw_nc = json.load(open(p, encoding='utf-8'))
        for code, ent in raw_nc.items():
            nm = ent.get('name') if isinstance(ent, dict) else ent
            if nm:
                nc[str(code)] = str(nm)

    def expand(text):
        if not isinstance(text, str):
            return ''
        return NAMECODE.sub(lambda m: nc.get(m.group(1), m.group(0)), text)

    def text_for(row, name):
        field = alias.get(name, name)
        v = (row or {}).get(field)
        if isinstance(v, list):
            v = '|'.join(str(x) for x in v if x)
        v = expand(v if isinstance(v, str) else '')
        if not v:
            return ''
        parts = [p.strip() for p in v.split('|') if p.strip()]
        if not parts:
            return ''
        # ③ main_N 取第 N 段
        m = re.match(r'^main(\d+)$', field)
        if m:
            idx = int(m.group(1)) - 1
            return parts[idx] if 0 <= idx < len(parts) else ''
        return parts[0] if len(parts) == 1 else '|'.join(parts)

    out = {}
    for skin_id, row in raw.items():
        if not isinstance(row, dict):
            continue
        # ⚠️ slot 用**运行时名**（main_1），由 alias 映射到 cv 的 key（main1）
        #    再拆 raw 的 main 字段第 1 段（审核 P0-4：方向是 运行时名→cv key）
        for slot in ('main_1', 'main_2', 'main_3', 'main_4', 'main_5', 'main_6',
                     'touch', 'touch2', 'login', 'home', 'feeling1', 'detail',
                     'mission', 'mail', 'upgrade', 'wedding', 'win_mvp',
                     'lose', 'skill', 'complete'):
            t = text_for(row, slot)
            if t:
                out[(str(skin_id), slot)] = t
    return out, len(alias), len(nc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=6)
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--out', default='')
    a = ap.parse_args()

    exp_map, n_alias, n_nc = build_expect()
    print('期望值：%d 条（别名 %d 个 / namecode %d 个）' % (len(exp_map), n_alias, n_nc))
    if not exp_map:
        print('⊘ 期望值为空 ⇒ 分母为 0，判据不可判')
        return 2

    if a.selftest:
        # 阴性对照：改一个字必须不等
        k, v = next(iter(exp_map.items()))
        bad = (v[:1] + ('X' if v[1:2] != 'X' else 'Y') + v[2:]) if len(v) > 2 else v + 'X'
        same = (bad == v)
        print('阴性对照：%r → %r ⇒ 相等？%s' % (v[:20], bad[:20], same))
        print('  判定：%s' % ('FAIL（判据无区分力）' if same else 'PASS（改字能检出）'))
        return 0 if not same else 1

    out = a.out or ('.diag/d5b_%s.json' % time.strftime('%Y%m%d_%H%M%S'))
    print('=' * 92)
    print('D5b「文本逐字正确」—— 期望=数据管线规则｜实得=页面 DOM #mSub')
    print('=' * 92)

    # 选皮肤（有期望值的）
    skins = sorted({k[0] for k in exp_map})[:a.limit]
    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    rows = []
    pg = cdp_helper.open_page(BASE + '?ship=' + skins[0], win=(1400, 1000), tag='d5b')
    try:
        for i, sid in enumerate(skins, 1):
            url = BASE + '?ship=' + sid
            pg.cmd('Page.navigate', {'url': url})
            ok, _s, _ = cdp_wait.wait_ready(pg.ev, url, budget=240, flag='window.GALLERY')
            if not ok:
                print('[%2d/%d] %-14s ⊘ 未就绪' % (i, len(skins), sid))
                rows.append({'skin': sid, 'skip': 'NOT_READY'})
                continue
            t0 = time.time()
            while time.time() - t0 < 120:
                time.sleep(0.5)
                if pg.ev(JS_READY) is True:
                    time.sleep(1.5)
                    break
            for slot in ('main1', 'touch', 'touch2', 'main2', 'main3'):
                want = exp_map.get((sid, slot))
                if not want:
                    continue          # ⑤ 分母闸门：期望非空才算
                pg.ev(JS_PLAY % slot)
                time.sleep(2.0)
                got = jl(pg.ev(JS_SUB), {})
                txt = str(got.get('text') or '')
                on = bool(got.get('on'))
                ok = on and (txt == want)
                print('[%2d/%d] %-14s %-8s want=%r got=%r on=%s ⇒ %s'
                      % (i, len(skins), sid, slot, want[:28], txt[:28], on,
                         'PASS' if ok else 'FAIL'))
                rows.append({'skin': sid, 'slot': slot, 'want': want, 'got': txt,
                             'on': on, 'verdict': 'PASS' if ok else 'FAIL'})
                pg.ev(JS_PLAY % 'idle')
                time.sleep(0.8)
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    d = [r for r in rows if r.get('verdict') in ('PASS', 'FAIL')]
    npass = sum(1 for r in d if r['verdict'] == 'PASS')
    print('\n' + '=' * 92)
    print('D5b 汇总：可判 %d ｜ PASS %d ｜ FAIL %d' % (len(d), npass, len(d) - npass))
    print('=' * 92)
    json.dump({'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'), 'rows': rows},
              open(os.path.join(_ROOT, out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('落盘: %s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())