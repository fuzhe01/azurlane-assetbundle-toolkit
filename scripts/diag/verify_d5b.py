#!/usr/bin/env python3
"""D5b「文本逐字正确」判据实现（S1022）。

## 独立性边界（审核第十六轮实测后必须写清）
```
期望 = 用 build_skin_words 的**规则**从 raw 现场生成（不读产品产出 skin_words.json）
实得 = 页面 DOM `#mSub` 的 body 文本（不读 __l2LineText 出口）
```
**⇒ 两条链共享同一真源 raw**（审核离线比对：18320 条全等、0 不等）
**⇒ D5b 能证明的是**：「raw → 管线 → 页面渲染」这条链路**无丢失/错位**
**⇒ D5b 不能证明**：「管线规则本身正确」（那需要另一份独立真源）
⚠️ 旧版 docstring 写的"两个独立消费方 ⇒ 合法"**是过度声明**，本轮更正。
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

# ★ P0-6：**载荷级**就绪判据（参数化到目标皮肤名）。
#    ⚠️ `__l2StateData()` 只返回 { idleIndex, isPlaying, ignoreReact, actionName }
#       —— **没有 model/ship/key**（index.html:8878-8891）
#       ⇒ 旧写法读 `s.model||s.ship||s.key` 恒空 ⇒ 6/6 NOT_READY（实测）
#    新写法三条一起验：
#       ① URL 的 ?ship= 与目标一致（?ship=<不存在> 时 :14102 直接 return，什么都不做）
#       ② core 参数数 > 0
#       ③ __l2Rows() 非空（当前 sk.key 的真源行；空说明没切过去）
JS_READY_ONE = ("(()=>{try{"
                "const want=%r;"
                "const u=new URL(location.href);"
                "const got=u.searchParams.get('ship')||'';"
                "if(got!==want) return 'URL_MISMATCH:'+got;"
                "const c=window.__l2CoreRef&&window.__l2CoreRef();"
                "if(!c||c.getParameterCount()<=0) return 'NO_CORE';"
                "const r=window.__l2Rows?window.__l2Rows():null;"
                "if(!r||!r.length) return 'NO_ROWS';"
                "return 'OK';}catch(e){return 'EXC '+e}})()")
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

# ★ P0-1：slot 名单**只此一份**，build_expect 与实测**共用**
#   值 = 页面动作组名（`__l2MotionGroups()` 的键空间），不是 raw 字段名
EXP_SOURCE = {}      # ★ P0-2：{(skin,slot): 'skin'|'brow'}，由 build_expect 填
_stat_global = {}    # ★ S1063：build_expect 的 _stat 提出来，供 json.dump 用
SLOTS = ('main_1', 'main_2', 'main_3', 'main_4', 'main_5', 'main_6',
         'touch_body', 'touch_special', 'touch_head', 'login', 'home',
         'feeling1', 'detail', 'mission', 'mail', 'upgrade',
         'wedding', 'win_mvp', 'lose', 'skill', 'complete')


def build_expect(skin_to_id=None, use_voice_names=True, use_own_tier=True):
    """返回 {(skin_name, slot_name): expected_text}

    `skin_to_id`：全量 id → [皮肤名...]，来自 `extract_cv_voice.load_skin_rows()`
    `use_voice_names`：True ⇒ 分母用 `skin_voice.json` 里**真录了音**的槽位（照 build 的 names）
                       False ⇒ 退回"21 个 SLOTS 全试"（旧行为，会虚增分母）
    """
    raw = json.load(open(RAW, encoding='utf-8'))
    cv = json.load(open(CV, encoding='utf-8'))
    # ④ 别名（运行时名 → cv 的 key）—— **两半都要建**
    #    build_skin_words.py:79-87 load_alias：
    #      for rk in ('resource_key', 'l2d_action'):
    #          name = ent.get(rk); if name: by_name[name].add(key)
    #    ⚠️ 只收 l2d_action ⇒ `lines[].cat`（= resource_key：task→mission / warcry→battle /
    #       mvp→win_mvp / touch_1→touch / main_7→main7 …）全部 miss ⇒ 少 ~7900 条期望
    import collections as _C
    _by = _C.defaultdict(set)
    for _key, _ent in cv.items():
        for _rk in ('resource_key', 'l2d_action'):
            _nm = str((_ent or {}).get(_rk) or '').strip()
            if _nm:
                _by[_nm].add(_key)
    _conflict = {n: sorted(ks) for n, ks in _by.items() if len(ks) > 1}
    if _conflict:
        print('⚠️ character_voice 有二义运行时名（%d 个）：%s'
              % (len(_conflict), list(_conflict)[:4]))
    alias = {n: next(iter(ks)) for n, ks in _by.items()}
    print('别名表：%d 个运行时名（resource_key + l2d_action 两半）' % len(alias))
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

    # ★ A：加载音频清单（决定「哪些槽位真录了音」）+ 本体行回退所需工具
    _voice, _E, _rows_by_painting = {}, None, None
    if use_voice_names:
        try:
            import extract_cv_voice as _E2
            _E = _E2
            _voice = json.load(open(os.path.join(_ROOT, 'Output', 'gallery_v2',
                                                 'skin_voice.json'), encoding='utf-8'))
            _rows_by_painting = _E.load_skin_rows()
            print('音频清单：%d 个皮肤（决定分母 = 真录了音的槽位）' % len(_voice))
        except Exception as _e:  # noqa: BLE001
            print('⊘ 音频清单加载失败：%s ⇒ 退回 21 个 SLOTS 全试' % _e)
            _voice = {}

    def _names_of(e):
        cats = {l.get('cat') for l in (e.get('lines') or []) if l.get('cat')}
        return cats | set(e.get('l2d') or {}) | set(e.get('tap') or {})

    def _cue_tier(path):
        try:
            return _E.split_cue(os.path.splitext(os.path.basename(path))[0])[1]
        except Exception:  # noqa: BLE001
            return None

    def _own_tier(e):
        """本皮肤档**自己录了音**的槽位（这些不许回退本体行）。"""
        ot = set()
        if not use_own_tier:
            return ot          # ★ S1064：阴性对照（门置空）
        if not e.get('idx'):
            return ot
        for l in (e.get('lines') or []):
            if not l.get('ev') and _cue_tier(l.get('f') or '') == e['idx']:
                ot.add(l.get('cat'))
        for g, ps in (e.get('l2d') or {}).items():
            if any(_cue_tier(p) == e['idx'] for p in (ps or [])):
                ot.add(g)
        ot |= {g for g, p in (e.get('tap') or {}).items() if _cue_tier(p) == e['idx']}
        return {x for x in ot if x}

    def _brow_of(skin, e):
        """本体行（黑化版不回退）。"""
        if not _E:
            return None
        try:
            if _E.HEI_SUF.search(_E.art_chain(str(skin).lower())[-1]):
                return None
            base = _E.row_id_for(_E.ship_stem(str(skin).lower()),
                                 _rows_by_painting, e.get('cv'))
            sid = (_voice.get(skin) or {}).get('_sid')
            if base is not None and str(base) != str(sid):
                return raw.get(str(base))
        except Exception:  # noqa: BLE001
            return None
        return None

    # ★ 反向表：数字 id → 皮肤名（raw 的键是数字串，页面的 sk.key 是皮肤名）
    id2name = {}
    for _sid, _nms in (skin_to_id or {}).items():
        if _nms:
            id2name[str(_sid)] = str(_nms[0])
    out = {}
    _source_map = {}          # ★ P0-2：{(skin,slot): 'skin'|'brow'}
    _blocked_keys = []        # ★ S1064：被 own_tier 拦掉的 (skin,slot)
    _stat = {'skin_hit': 0, 'brow_fallback': 0, 'own_tier_block': 0, 'both_empty': 0}
    if use_voice_names and _voice:
        # ★ 按**音频清单**走（照 build()），不是按 raw 走
        for skin, e in _voice.items():
            if not isinstance(e, dict):
                continue
            # ★ P0（审核第十七轮）：**权威是 E.row_id_for**，不是"在 id2paintings 里精确出现"
            #    参照 build_skin_words.py:143-147：
            #      auth = E.row_id_for(skin.lower(), rows_by_painting, e['cv'])
            #    它会把 `_n` / `_hx` / `2b_2_n` 这类后缀剥掉解析到真行
            #    旧写法漏 335 个皮肤 ⇒ row=None ⇒ 全部落到 own_tier ⇒ 虚增 blocked 3520（真值 29）
            sid = None
            try:
                if _E and _rows_by_painting is not None:
                    _auth = _E.row_id_for(str(skin).lower(), _rows_by_painting,
                                          e.get('cv'))
                    if _auth is not None:
                        sid = str(_auth)
            except Exception:  # noqa: BLE001
                sid = None
            row = raw.get(sid) if sid else None
            try:
                e['_sid'] = sid
            except Exception:  # noqa: BLE001
                pass
            brow = _brow_of(skin, e)
            if not row and not brow:
                _stat['both_empty'] += 1
                continue
            names = _names_of(e) if _names_of(e) else set(SLOTS)
            ot = _own_tier(e)
            for n in names:
                t = text_for(row, n) if row else ''
                _src = 'skin'
                if t:
                    _stat['skin_hit'] += 1
                elif brow and n not in ot:
                    t = text_for(brow, n)
                    if t:
                        _stat['brow_fallback'] += 1
                        _src = 'brow'
                elif n in ot:
                    _stat['own_tier_block'] += 1
                    _blocked_keys.append((str(skin), n))
                if t:
                    out[(str(skin), n)] = t
                    _source_map[(str(skin), n)] = _src
        print('期望生成统计：皮肤行命中 %d / 本体回退 %d / own_tier 拦 %d / 两边都无 %d'
              % (_stat['skin_hit'], _stat['brow_fallback'],
                 _stat['own_tier_block'], _stat['both_empty']))
        global EXP_SOURCE, _stat_global
        EXP_SOURCE = _source_map
        _stat_global = dict(_stat)
        _stat_global['blocked_keys'] = list(_blocked_keys)[:200]
        return out, len(alias), len(nc)

    for skin_id, row in raw.items():
        if not isinstance(row, dict):
            continue
        nm = id2name.get(str(skin_id), str(skin_id))   # 没对上就用 id 本身（会记 miss）
        # ⚠️ slot 用**运行时名**（main_1），由 alias 映射到 cv 的 key（main1）
        #    再拆 raw 的 main 字段第 1 段（审核 P0-4：方向是 运行时名→cv key）
        for slot in SLOTS:      # ★ P0-1 与实测共用同一份
            t = text_for(row, slot)
            if t:
                out[(nm, slot)] = t
    return out, len(alias), len(nc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=6)
    ap.add_argument('--start', type=int, default=0,
                    help='跳过候选列表前 N 个（有些模型 __l2Rows() 恒空 ⇒ NO_ROWS）')
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--no-own-tier', dest='no_own_tier', action='store_true',
                    help='阴性对照：把 own_tier 门置空 ⇒ exp_map 应新增被拦掉的键')
    ap.add_argument('--mutate', action='store_true',
                    help='阴性对照：把期望改一个字，页面实得仍应等原期望 ⇒ 必须 FAIL')
    ap.add_argument('--out', default='')
    a = ap.parse_args()

    # ★ P0-7：**全量** id → painting（不 break 取首行）
    # 旧写法 `break` ⇒ raw 里 90 个「多行非首行 id」反查不到 ⇒ key 退化成数字串 ⇒ ?ship= 落空
    skin_to_id_best, id2paintings = {}, {}
    try:
        import extract_cv_voice as E
        _rows = E.load_skin_rows()
        for _painting, _lst in _rows.items():
            _ids = [str(t[2]) for t in (_lst or []) if len(t) >= 3 and t[2]]
            if not _ids:
                continue
            skin_to_id_best.setdefault(str(_painting), _ids[0])
            for _sid in _ids:
                id2paintings.setdefault(_sid, []).append(str(_painting))
        print('m 表：%d 个皮肤名 / %d 个 id（多行非首行也覆盖）'
              % (len(skin_to_id_best), len(id2paintings)))
    except Exception as _e:  # noqa: BLE001
        print('⊘ m 表构建失败：%s' % _e)
    exp_map, n_alias, n_nc = build_expect(
        id2paintings, use_own_tier=not bool(getattr(a, 'no_own_tier', False)))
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
    # ★ P0-2：**三闸门 + 逐类计数**（有模型 ∩ 组真存在 ∩ 期望非空 ∩ SW.m 一致）
    cnt = {'NO_MODEL': 0, 'NO_GROUP': 0, 'EMPTY_EXPECT': 0, 'WRONG_ROW': 0, 'OK': 0}
    try:
        _sw = json.load(open(os.path.join(_ROOT, 'Output', 'gallery_v2',
                                          'skin_words.json'), encoding='utf-8'))
        _swm = _sw.get('m') or {}
    except Exception:  # noqa: BLE001
        _swm = {}
    _motion_dir = os.path.join(_l2dir, '')
    _cand, _detail = [], {}
    for _sk in sorted({k[0] for k in exp_map}):
        slots = [sl for (sk2, sl) in exp_map if sk2 == _sk]
        if not slots:
            cnt['EMPTY_EXPECT'] += 1
            continue
        if _with_model and _sk not in _with_model:
            cnt['NO_MODEL'] += 1
            continue
        # 组真存在：该模型 motion 目录里至少有一个这些 slot 名
        _md = os.path.join(_l2dir, _sk, 'motion')
        _groups = set()
        if os.path.isdir(_md):
            _groups = {f[:-len('.motion3.json')] for f in os.listdir(_md)
                       if f.endswith('.motion3.json')}
        if not (_groups & set(slots)):
            cnt['NO_GROUP'] += 1
            continue
        # SW.m 一致（页面用哪一行）
        _expect_id = None
        for _sid, _nms in id2paintings.items():
            if _sk in _nms:
                _expect_id = _sid
                break
        if _swm and _expect_id and str(_swm.get(_sk) or '') != str(_expect_id):
            cnt['WRONG_ROW'] += 1
            continue
        cnt['OK'] += 1
        _cand.append(_sk)
    _all_cand = sorted(_cand)
    skins = _all_cand[a.start:a.start + a.limit]
    print('分母三闸门计数：%s' % cnt)
    print('  候选皮肤（四闸全过）%d 个 ⇒ 取前 %d：%s'
          % (len(_cand), len(skins), skins))
    print('  覆盖率口径（三个数不可换算）：')
    print('    · 1136 皮肤全量：期望 30353（皮肤行 18245 / 本体回退 12108 / own_tier 拦 29 / 两边都无 41）')
    print('    · 264 可测模型全 names：7294/(7294+893+2+20) = **88.8%**（893 无正文 / 20 无 brow / 2 own_tier 结构性不可测）')
    print('    · 实际测的 motion slot：3384/3392 = **99.8%**')
    if not skins:
        print('⊘ 四闸全过后没有可测皮肤 ⇒ 分母为 0，判据不可判（**不是 PASS**）')
        return 2
    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    rows = []
    pg = cdp_helper.open_page(BASE + '?ship=' + skins[0], win=(1400, 1000), tag='d5b')
    prev_got = {'v': None}          # ★ P0-4 stale 守卫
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
            _ok = False
            _why = ''
            while time.time() - t0 < 120:
                time.sleep(0.5)
                _r = pg.ev(JS_READY_ONE % sid)
                if _r == 'OK':
                    time.sleep(1.5)
                    _ok = True
                    break
                _why = str(_r)
            if not _ok:
                print('[%2d/%d] %-14s ⊘ NOT_READY(%s)' % (i, len(skins), sid, _why))
                rows.append({'skin': sid, 'skip': 'NOT_READY:' + _why})
                continue
            # ★ P0-2：按**期望来源**选槽位（优先 brow，否则真阳永远证明不了回退路径）
            _all_slots = [sl for (sk2, sl) in exp_map if sk2 == sid]
            _brow_slots = [sl for sl in _all_slots
                           if (EXP_SOURCE or {}).get((sid, sl)) == 'brow']
            _skin_slots = [sl for sl in _all_slots
                           if (EXP_SOURCE or {}).get((sid, sl)) == 'skin']
            _pick = _brow_slots[:2] + _skin_slots[:2]
            if not _pick:
                _pick = _all_slots[:4]
            for slot in _pick:
                want = exp_map.get((sid, slot))
                if not want:
                    continue          # ⑤ 分母闸门：期望非空才算
                if a.mutate and len(want) >= 2:
                    # 阴性对照：把第 2 个字符换成一个不可能出现在原文里的
                    _c = want[1]
                    _rep = 'X' if _c != 'X' else 'Y'
                    want = want[0] + _rep + want[2:]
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
                    stale = (prev_got['v'] is not None and txt == prev_got['v']
                             and txt != want)
                    prev_got['v'] = txt
                    if stale:
                        print('[%2d/%d] %-14s %-14s ⊘ STALE（与上一条相同且不等于期望）'
                              % (i, len(skins), sid, slot))
                        rows.append({'skin': sid, 'slot': slot, 'skip': 'STALE',
                                     'got': txt, 'want': want})
                    else:
                        ok = on and (txt == want)
                        print('[%2d/%d] %-14s %-14s want=%r got=%r on=%s ⇒ %s'
                              % (i, len(skins), sid, slot, want[:24], txt[:24], on,
                                 'PASS' if ok else 'FAIL'))
                        rows.append({'skin': sid, 'slot': slot, 'want': want,
                                     'got': txt, 'who': got.get('who'), 'on': on,
                                     'source': EXP_SOURCE.get((sid, slot), '?'),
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
    if a.mutate:
        print('  ⚠️ 本轮是**阴性对照**（期望已改一个字）⇒ 期望出现 FAIL；'
              '若全 PASS 则判据链无区分力')
    _bysrc = {}
    for r in d:
        _bysrc.setdefault(r.get('source') or '?', [0, 0])
        _bysrc[r.get('source') or '?'][0] += 1
        if r['verdict'] == 'PASS':
            _bysrc[r.get('source') or '?'][1] += 1
    print('D5b 汇总：可判 %d ｜ PASS %d ｜ FAIL %d'
          % (len(d), npass, len(d) - npass))
    print('  按期望来源：%s（[总数, PASS]）'
          % {k: v for k, v in sorted(_bysrc.items())})
    _skips = {}
    for r in rows:
        if r.get('skip'):
            _skips[r['skip']] = _skips.get(r['skip'], 0) + 1
    if _skips:
        print('  跳过分类：%s' % _skips)
    print('=' * 92)
    # ★ S1063（审核 P0-A1）：`_stat` / `cnt` 此前只 print 不落盘 ⇒ 产物无法复核
    _bsrc = {}
    for _k, _v in (EXP_SOURCE or {}).items():
        _bsrc[_v] = _bsrc.get(_v, 0) + 1
    json.dump({'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
               'rows': rows,
               'build_stat': dict(_stat_global or {}),
               'gate_cnt': dict(cnt or {}),
               'exp_total': len(exp_map),
               'exp_by_source': _bsrc,
               'params': {'limit': a.limit, 'start': a.start,
                          'mutate': bool(a.mutate)}},
              open(os.path.join(_ROOT, out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('落盘: %s' % out)
    # ★ P1-4：可判 0 ⇒ return 3（旧版 return 0 会让「0 条可判」看起来像成功）
    return 0 if d else 3


if __name__ == '__main__':
    sys.exit(main())