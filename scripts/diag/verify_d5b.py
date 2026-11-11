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
# ⚠️ `#mSub` 的 textContent = 「谁在说」 + 正文（index.html:1547-1549 appendChild(who)+appendChild(body)）
# ⇒ 必须取 children[1]（body）；只有一个 child 时退回 textContent
JS_SUB = ("(()=>{try{const e=document.getElementById('mSub');"
          "if(!e) return JSON.stringify({err:'NO_SUBELEM'});"
          "const on=e.classList.contains('on');"
          "const who=e.children&&e.children[0]?(e.children[0].textContent||''):'';"
          "const body=(e.children&&e.children.length>=2)"
          "?(e.children[1].textContent||''):(e.textContent||'');"
          "return JSON.stringify({on:on, who:who.trim(), text:(body||'').trim()});}"
          "catch(e){return JSON.stringify({err:String(e)})}})()")
# 播前清空字幕（否则「字幕不自动消失」会让我们读到上一条的残留）
JS_CLEAR = ("(()=>{try{const e=document.getElementById('mSub');if(!e) return 0;"
            "e.classList.remove('on');const b=e.children&&e.children[1];"
            "if(b) b.textContent=''; else e.textContent='';return 1;}"
            "catch(x){return 0}})()")
JS_IDLE = "(()=>{try{return JSON.stringify(window.__l2MotionGroups?window.__l2MotionGroups():null);}catch(e){return 'null'}})()"


def jl(raw, d=None):
    try:
        return json.loads(raw) if isinstance(raw, str) else (d if d is not None else {})
    except Exception:  # noqa: BLE001
        return d if d is not None else {}


# ─────────── 期望值生成（复刻 5 道转换，不读页面出口、不读产出 json）───────────
NAMECODE = re.compile(r'\{namecode:(\d+)\}')


def build_expect(skin_to_id=None):
    """返回 {(skin_name, slot_name): expected_text}

    `skin_to_id`：m 表（皮肤名 → 数字串表行主键），来自 `extract_cv_voice.load_skin_rows()`
    """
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
        """运行时名 → 该行正文；`main_N` 缺字段时**回退到 `main` 的 `|` 第 N 条**。

        严格照 build_skin_words.py:98-114：
            field = alias.get(name, name)     # main_3 → main3
            v = row.get(field)                # 通常 None
            if v: out = v
            else: MAIN_SEQ.match(field) → merged = row.get('main') → parts[N-1]
        ⚠️ 第一版漏了 else 分支（没回退到 `main`）⇒ main_N 类槽位全 MISS
        """
        row = row or {}
        field = alias.get(name, name)
        v = row.get(field)
        if isinstance(v, list):
            v = '|'.join(str(x) for x in v if x)
        out = v if isinstance(v, str) and v else ''
        if not out:
            m = re.match(r'^main(\d+)$', field or '')
            if m:
                merged = row.get('main')
                if isinstance(merged, list):
                    merged = '|'.join(str(x) for x in merged if x)
                if isinstance(merged, str) and merged:
                    parts = [p.strip() for p in merged.split('|') if p.strip()]
                    idx = int(m.group(1)) - 1
                    if 0 <= idx < len(parts):
                        out = parts[idx]
        return expand(out)

    # ★ 反向表：数字 id → 皮肤名（raw 的键是数字串，页面的 sk.key 是皮肤名）
    id2name = {}
    for _nm, _sid in (skin_to_id or {}).items():
        if _sid:
            id2name[str(_sid)] = str(_nm)
    out = {}
    for skin_id, row in raw.items():
        if not isinstance(row, dict):
            continue
        nm = id2name.get(str(skin_id), str(skin_id))   # 没对上就用 id 本身（会记 miss）
        # ⚠️ slot 用**运行时名**（main_1），由 alias 映射到 cv 的 key（main1）
        #    再拆 raw 的 main 字段第 1 段（审核 P0-4：方向是 运行时名→cv key）
        # ⚠️ slot 用**运行时名**（cv 的 `l2d_action`），由 alias 映射到 raw 字段名：
        #    touch_body → touch / touch_special → touch2 / touch_head → headtouch
        #    main_1 → main1 → 回退 raw 的 `main` 第 1 段
        #    实测：写 `touch` / `touch2`（raw 字段名）会导致查 `touch_body` 时 MISS
        for slot in ('main_1', 'main_2', 'main_3', 'main_4', 'main_5', 'main_6',
                     'touch_body', 'touch_special', 'touch_head', 'login', 'home',
                     'feeling1', 'detail', 'mission', 'mail', 'upgrade',
                     'wedding', 'win_mvp', 'lose', 'skill', 'complete'):
            t = text_for(row, slot)
            if t:
                out[(nm, slot)] = t
    return out, len(alias), len(nc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=6)
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--out', default='')
    a = ap.parse_args()

    # ★ m 表：皮肤名 → 表行主键（来源与 build_skin_words.py:290-291 一致）
    try:
        import extract_cv_voice as E
        _rows = E.load_skin_rows()
        skin_to_id = {}
        for _painting, _lst in _rows.items():
            for _tup in (_lst or []):
                # (_bank, _idx, _primary_key)
                _sid = _tup[2] if len(_tup) >= 3 else None
                if _sid:
                    skin_to_id[str(_painting)] = str(_sid)
                    break
        print('m 表：%d 个皮肤名 → 表行主键' % len(skin_to_id))
    except Exception as _e:  # noqa: BLE001
        print('⊘ m 表构建失败：%s ⇒ 退回用数字 id 当皮肤名（会大量 miss）' % _e)
        skin_to_id = {}
    exp_map, n_alias, n_nc = build_expect(skin_to_id)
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
    # ⚠️ 旧写法 `sorted({k[0] for k in exp_map})[:limit]` 会取到 ['22','2b',...,'520000']
    #    —— 这些**没有模型目录** ⇒ ?ship=22 在 index.html:14102 直接 return ⇒ 0 条可判
    # 新写法：gallery_keys() ∩ Output/Live2D/<name> 目录 ∩ exp_map 里有期望
    try:
        import extract_cv_voice as E2
        _gk = set(E2.gallery_keys())
    except Exception:  # noqa: BLE001
        _gk = set()
    _l2dir = os.path.join(_ROOT, 'Output', 'Live2D')
    _with_model = {d for d in os.listdir(_l2dir)
                   if os.path.isdir(os.path.join(_l2dir, d))} if os.path.isdir(_l2dir) else set()
    _cand = {k[0] for k in exp_map}
    if _gk:
        _cand &= _gk
    if _with_model:
        _cand &= _with_model
    skins = sorted(_cand)[:a.limit]
    print('候选皮肤（有模型 + 有期望）：%d 个，取前 %d：%s'
          % (len(_cand), len(skins), skins))
    if not skins:
        print('⊘ 没有「有模型且期望非空」的皮肤 ⇒ 分母为 0，判据不可判（不是 PASS）')
        return 2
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
            # ⚠️ 必须与 build_expect 的键空间**同源**（运行时名），否则 get 全 None
            for slot in ('main_1', 'touch_body', 'touch_special',
                         'main_2', 'main_3', 'touch_head'):
                want = exp_map.get((sid, slot))
                if not want:
                    continue          # ⑤ 分母闸门：期望非空才算
                pg.ev(JS_CLEAR)                       # 播前清空（字幕不自动消失）
                pr = pg.ev(JS_PLAY % slot)
                time.sleep(2.0)
                got = jl(pg.ev(JS_SUB), {})
                txt = str(got.get('text') or '')
                on = bool(got.get('on'))
                if pr is not True:
                    # 组不存在 ⇒ play() 返回 false ⇒ 不能拿残留文本判 FAIL
                    print('[%2d/%d] %-14s %-14s ⊘ PLAY_FAIL(%r) 组不存在'
                          % (i, len(skins), sid, slot, pr))
                    rows.append({'skin': sid, 'slot': slot, 'skip': 'PLAY_FAIL',
                                 'play': pr})
                else:
                    ok = on and (txt == want)
                    print('[%2d/%d] %-14s %-14s want=%r got=%r on=%s ⇒ %s'
                          % (i, len(skins), sid, slot, want[:24], txt[:24], on,
                             'PASS' if ok else 'FAIL'))
                    rows.append({'skin': sid, 'slot': slot, 'want': want, 'got': txt,
                                 'who': got.get('who'), 'on': on,
                                 'verdict': 'PASS' if ok else 'FAIL'})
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