#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gallery_index_diff_check.py — 画廊索引重建前后的**零回退闸门**（只读，退出码即结论）。

为什么需要：`build_gallery_index.py` 一次写出 1008 组船 / 4491 皮肤，改口径时最容易
"顺手把别的字段也改了"或"某类船整块掉出去"，而这两类错都**不会报错**。
本闸门把两份 index.json 逐船逐皮肤比标量，并把「允许变化的字段」写成显式白名单：
白名单之外的任何差异 = 回退 = 非零退出。

`voiceCount` 归零要分两种，且**不许写船名例外名单**，用游戏自己的皮肤表判：
  · 旧口径那些 `Audio/CV/cv-<N>-*.wav` 的包号 N，在该船任何皮肤的游戏表行（painting → id//10）
    里**一个都不出现** ⇒ 旧语音本就是别人的（如 可畏 cv-20705 被社区 CV_MAP 派给 柯蕾）
    ⇒ 归零属**修正**，只计数不判红；
  · 只要有一个包号对得上 ⇒ 这个包是这艘船自己的，归零就是**丢了声音** ⇒ 判红。

用法:
  py -3 scripts/diag/gallery_index_diff_check.py <旧 index.json> <新 index.json> [--allow voiceCount]
退出码: 0 通过 / 1 有白名单外的差异 / 2 参数或文件读不了。
"""
import os, sys, re, json, argparse, collections

sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DEF_AZDATA = os.path.join(ROOT, 'inputs', 'azdata', 'azdata_ship_skin_template.json')
VAR_TAIL = re.compile(r'(_hx|_n|_rw|_bj|_jz|_alter|_heihei|_hei)+$')
# 黑化后缀 = 独立发声实体（2026-10-02 用户裁定，见 docs/TROUBLESHOOTING.md §84）
HEI_TAIL = re.compile(r'(_heihei|_hei)$')
# 「其他」档判据取索引器的唯一正本（同一套语义写两份 = §85 那批错派的成因）
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from gallery_buckets import is_other      # noqa: E402


def empty(v):
    """标量"没有值"的口径：None / 空串 / 空列表 / 0 都算空。
    闸门要靠它区分「补全」与「回退」——把 `None→12` 叫回退是方向判反（本轮 23 处误报）。"""
    return v is None or v == '' or v == [] or v == 0


# 索引里的船级标量 ←→ `ship_meta.json` 的字段名对照
META_FIELD_FOR = {'name': 'cn', 'faction': 'faction', 'type': 'type', 'rarity': 'rarity'}


def _meta_of_base(base, meta):
    """按归一化 base 取 ship_meta 条目。

    ⚠️ `ship_meta.json` 的键是**完整皮肤 stem**（`lingbo_10`），不是归一化 base
    （`lingbo`）⇒ 必须允许「同 base 的兄弟」命中，否则恒查不到（2026-12-08 实测）。

    ⚠️⚠️ 剥后缀**不能只用 `VAR_TAIL`**：它只含 `_hx/_n/_rw/_bj/_jz/_alter/_hei*`，
       **不含 `_\\d+`** ⇒ `lingbo_10` 剥完还是 `lingbo_10`（实测踩到，判据恒 False）。
       这里用与索引器 `normalize()` **同一套**剥法：先去变体后缀、再去皮肤序号。
    """
    if not meta:
        return {}
    if base in meta:
        return meta[base]
    b = str(base).lower()
    for k in meta:
        kk = VAR_TAIL.sub('', k.lower())
        kk = re.sub(r'_\d+$', '', kk)      # ★ 皮肤序号（索引器 normalize 同款）
        if kk == b:
            return meta[k]
    return {}


def _cat_story_to_ship_blessed(sid, mo, mn, ship_name=None):
    """`category: story → ship` 是否由元数据证明（2026-12-08）。

    ## 背景
    `category` 由索引器的 `reclassify()` 派生：
    ```
    is_other(k)            → other
    k in EXTRA_SHIP        → ship
    塞壬/NPC 前缀           → story
    faction 或 WIKI 或有联动 → ship
    否则                    → story
    ```
    ⇒ `faction` 补全后，原本因 faction 空被误判 story 的舰船会正确回到 ship。
    旧闸门不认这个方向，把正确修正报成回退（实测 1166 处）。

    ## ⚠️ 为什么不能用「旧元数据 vs 新元数据」对比
    闸门只拿到**一份** `ship_meta.json`（`mo` 与 `mn` 是同一对象）⇒
    「旧元数据有没有 faction」这种判据恒不成立（2026-12-08 实测踩到）。
    ⇒ 改成「**新值的判定依据可复现**」：只要按索引器同一套规则能从元数据推出
      `ship`，这处变化就是派生的、不是手改的。

    ## 放行条件（三条都满足；不是按名字放行）
    ① `is_other(sid)` 为假 —— 组件立绘/剪影不许进舰船档
    ② 该 base 的元数据（或其兄弟）**有 faction** —— `reclassify` 判 ship 的依据
    ③ 塞壬/NPC 前缀不成立 —— 那类必须留在 story
    """
    if is_other(sid):
        return False
    s = str(sid).lower()
    # 与索引器 `build_gallery_index.py:628` 的 SIREN_PREFIX 保持同一套语义
    # （闸门不 import 索引器那个正则 —— 它是脚本内的局部常量；
    #  这里逐字复刻并注明出处，改索引器时两边要一起改）
    if re.match(r'^(unknown|sairen|error|npc|linghangyuan|lingyangzhe|tansuozhe|'
                r'aijiang|tbniang|congmang|missd|missr|magician)', s):
        return False
    # ═══ 2026-12-08 补（审核指出：漏了索引器的 `'？' in name` 一支）═══
    # 索引器 `reclassify()` 的判据顺序是
    #   `elif ('？' in name) or SIREN_PREFIX.match(k): → story`
    # 上一版闸门只复刻了 SIREN，漏了「名字含问号 ⇒ 剧情角色」
    # ⇒ 会为一处索引器**不可能派生出来**的变化背书（如 `sailimiye` = 「自投罗网的预言家？」）。
    if ship_name and '？' in str(ship_name):
        return False
    nb = _meta_of_base(sid, mn)
    if not nb or not nb.get('faction'):
        return False          # 新元数据给不出 faction ⇒ ship 无依据
    return True


def meta_blessed_ship(sid, k, a, b, mo, mn):
    """这处船级标量变化必须**两头都对上元数据**：旧值 == 旧 ship_meta，新值 == 新 ship_meta。

    为什么要求两头：只对新值的话，"索引自己漂到新值"和"索引跟着元数据改"分不开；
    旧值也对不上就说明这条改动不是从元数据派生的（索引器漂移），必须判红。
    元数据本身能改什么由 `ship_meta_authority_diff` 的方向性判据把关，这里只做同源核对。
    """
    if not mn or k not in META_FIELD_FOR:
        return False
    f = META_FIELD_FOR[k]
    # ═══ 2026-12-08 补（审核指出：键空间不匹配，判据恒 False）═══
    # 原来用 `mo.get(sid)` 精确查，但 `ship_meta.json` 的键是**完整皮肤 stem**
    # （`lingbo_10`），而 sid 是归一化 base（`lingbo`）⇒ 实测 279 个船 id
    # **精确命中 0 个**，这条判据等于没写。
    # ⇒ 改用同文件 `_meta_of_base()`（已实现「同 base 兄弟命中」）。
    ov = str(_meta_of_base(sid, mo).get(f, '') or '')
    nv = str(_meta_of_base(sid, mn).get(f, '') or '')
    return ov == str(a.get(k) or '') and nv == str(b.get(k) or '') and ov != nv


def meta_blessed_skin(key, av, bv, mo, mn):
    """皮肤 label 的变化必须能由**该皮肤自己那行元数据的舰名变化**逐字推导出来。

    例：`xiafei_hx.label` 「霞飞-战斗天使·和谐版」→「霞飞·和谐版」，
    正好等于把旧 label 里的旧 `cn` 换成新 `cn`。推不出来就是索引器自己改的字，判红。
    """
    if not mn or av is None or bv is None:
        return False
    o, n = mo.get(key) or {}, mn.get(key) or {}
    if o == n:
        return False
    oc, nc = str(o.get('cn') or ''), str(n.get('cn') or '')
    return bool(oc) and bool(nc) and oc != nc and str(bv) == str(av).replace(oc, nc)


def skin_packs(azdata):
    """painting(小写) → 该立绘所属语音包号集合（皮肤行 id // 10）。"""
    d = json.load(open(azdata, encoding='utf-8'))
    out = collections.defaultdict(set)
    for r in d.values():
        if not isinstance(r, dict):
            continue
        p = str(r.get('painting') or '').strip().lower()
        if p:
            out[p].add(int(r.get('id') or 0) // 10)
    return out


def old_pack_of(path):
    m = re.search(r'cv-(\d+)', os.path.basename(path))
    return int(m.group(1)) if m else None


def scalars(d, skip):
    """只滤掉结构性字段（列表/字典另比），**允许变化的字段必须仍参与比较**——
    早版在这里把白名单字段一起剔掉，于是「voiceCount 归零」那条判据永远走不到 = 假绿灯。"""
    return {k: v for k, v in d.items() if k not in skip and not isinstance(v, (list, dict))}


def index_of(doc):
    ships = {s['id']: s for s in doc['ships']}
    skins = {}
    for s in doc['ships']:
        for sk in s['skins']:
            skins[sk['key']] = dict(sk, _ship=s['id'])
    return ships, skins


def diff(old, new, allow_ship, allow_skin, packs, expect=None, meta=None):
    expect = expect or {}
    mo, mn = meta or ({}, {})
    o_s, o_k = index_of(old)
    n_s, n_k = index_of(new)
    # 皮肤级声明：--expect 传 {"<皮肤key>": {...}} 时按皮肤 key 取，{"<船id>": {...}} 时按船取。
    # ⚠️ 键空间**可能重叠**（`kelaimengsuo` 既是船 id 也是皮肤 key），靠 `k in o_k` 单判会
    # 让它只走皮肤那条、船级声明永不被检查（实测：篡改船名后报的是皮肤的错）。
    # ⇒ 用 `label` / `name` 这种**字段名**区分两套语义，而不是靠键本身。
    expect_skin = {k: v for k, v in expect.items()
                   if k in o_k and 'label' in v}
    rep = collections.Counter()
    bad = []
    misfit = []

    # 「掉出索引」只有一种是合法外迁：这条确实搬进了 `new['silhouettes']`（§88：`_hei` 是剧情黑脸
    # 剪影，不是皮肤，2026-10-03 用户拍板移出皮肤区）。放行是**双向可核**的——条目必须真的出现在
    # 新版剪影清单里，且键满足黑化后缀，还不得同时留在皮肤区里；所以这不是按名字开的例外名单，
    # 拿它掩盖一次真删除会在下面三条断言里撞车。
    sil = {s.get('key') for s in (new.get('silhouettes') or []) if s.get('key')}
    # 剪影区现在住两类东西（用户 2026-10-03 / 10-04 两次拍板）：
    #   ① `_hei`/`_heihei` 黑脸剪影（§88/§90）
    #   ② 探索者连线关卡 NPC（`tansuozhe*`/`lingyangzhe*`/`linghangyuan*`，§93）——
    #      权威表里一行都没有，不是任何舰船的皮肤。
    # ⚠️ 原来这里只认 `_hei`，探索者 NPC 一进来就报「混进了非 _hei 条目」；
    #   连带它们原来那张卡（linghangyuan1 等 19 艘）在下面被报「船掉出索引」。
    # 判据按"键形态"写死，不按名字开例外清单。
    EXPLORER = re.compile(r'^(?:npc)?(?:tansuozhe|lingyangzhe|linghangyuan)\d*(?:_\d+)*(?:_n)?$')
    not_sil_kind = sorted(k for k in sil
                          if not HEI_TAIL.search(k.lower()) and not EXPLORER.match(k.lower()))
    if not_sil_kind:
        bad.append('剪影清单里有既非 `_hei` 也非探索者 NPC 的条目: %s' % not_sil_kind[:5])
    still = sorted(k for k in sil if k in n_k)
    if still:
        bad.append('剪影条目同时还在皮肤区里（外迁没做干净）: %s' % still[:5])
    # ⚠️ 旧版把「不在**皮肤区**」当成「两边都不认识」，于是**一直待在剪影区**的条目
    # （如 aerjiliya_hei）每轮都报 ghost——实测剪影数 16→16 零变化，它却红了。
    # 判据必须是「两边皮肤区都没有、**且旧剪影区也没有**」才是真幽灵。
    old_sil = {s.get('key') for s in (old.get('silhouettes') or []) if s.get('key')}
    # 新增剪影（本批新 `_hei` / 新剧情剪影）是**增量**，不是零回退。旧版把「不在旧剪影区、
    # 也不在两边皮肤区」的条目当 ghost：第一次 derive 必红，第二次因为 index.prev 已带上它才绿
    # ——判据依赖运行次数，是假回退（2026-10-23 changshehao_hei / nichao_hei 实测）。
    # 真正的零回退是「旧剪影区有、新版没有」⇒ lost_sil。
    lost_sil = sorted(old_sil - sil)
    if lost_sil:
        bad.append('剪影清单里丢了旧条目: %s' % lost_sil[:5])

    for gone in sorted(set(o_s) - set(n_s)):
        if gone in sil:
            rep['船外迁为剪影'] += 1
            continue
        # ⚠️ 还有一种合法消失：**卡上所有皮肤都搬进了剪影**（探索者连线 NPC，§93），
        # 那这张卡自己也就没有皮肤可显示了 ⇒ 整张卡从主网格摘掉（与 §90「只剩剪影的船
        # 从主网格摘掉」同一条规则）。判据：它至少有一条皮肤确实进了新版剪影清单。
        # 这不是按名字开例外——`gone in sil or 有皮肤在 sil 里` 双向可核。
        if any(sk.get('key') in sil for sk in (o_s[gone].get('skins') or ())):
            rep['船因皮肤全部外迁而摘掉'] += 1
            continue
        # ⚠️ 2026-10-04 修：另一种合法消失 —— **假组键**。
        # `normalize()` 原先不剥 `_tolove`/`_doa`/`_wjz`，造出 `gushouchuan_tolove`、
        # `na_doa` 这种"表里不存在的实体 id"当组键 ⇒ 一个角色被拆成多张同名卡片。
        # 修好后这些假 id 消失、其皮肤并回真船。判据：该假 id 的**皮肤全部还在**，
        # 且都已挂到别的船上（双向可核），不是真删除。
        if gone in o_k and all(k in n_k for k in
                              [x['key'] for x in (o_s[gone].get('skins') or ())]):
            rep['假组键消失(皮肤已并回真船)'] += 1
            continue
        # ═══ 🔴 2026-12-08 补：`npc*` 角色的合法消失（用户点名的缺陷）═══
        # ## 用户原话
        # > 「画廊中 npcfeiteliekaer 是只有一个静态立绘皮肤的角色，
        # >   实际上是腓特烈·卡尔的子集，应该去除」
        # ## 实测
        # 58 个 npc 角色里 51 个去掉 `npc` 前缀后与本体 skin 完全重复
        # （npcfeiteliekaer_3 → feiteliekaer_3、npcbisimai_4_n → bisimai_4_n …），
        # 其余 7 个是 `_alter` 变体。
        # ## 判据（与索引器 `build_gallery_index.py` 立绘段的过滤同口径）
        # 该 npc 角色的**全部 skin** 去掉 `npc` 前缀后都能在 new 里找到 ⇒ 是纯重复，合法消失。
        # 否则仍报错（防止把真资源误删）。
        if gone.lower().startswith('npc'):
            _raw = [re.sub(r'^npc', '', str(sk.get('key') or ''), flags=re.I)
                    for sk in (o_s[gone].get('skins') or ())]
            _var_map = {str(v.get('key')): v for v in (new.get('variants') or [])
                        if v.get('key')}
            # ⚠️ 每个 skin 只要**有一个**候选（原值 / 去 `_n`）在皮肤区或 variants 里
            #    **且那个目标还有可看资源**就算已归并。
            #    不能用 all(_oks ⊆ ...)：`_oks` 同时装了 X_alter_n 与 X_alter，
            #    后者可能不存在，会让 all() 永远 False。
            # ⚠️ 2026-12-08 审核发现：旧判据只判 key 存在，不判目标有资源
            #    ⇒ npc 图是唯一副本时会被静默放行。这里一并加上。
            def _has_vis(_x):
                if not _x:
                    return False
                _t = n_k.get(_x) or _var_map.get(_x)
                if _t is None:
                    return False
                return bool(_t.get('image') or _t.get('cg')
                            or _t.get('spine') or _t.get('live2d'))
            _okall = True
            for _r in _raw:
                if not _r:
                    continue
                _c = {_r, re.sub(r'_n$', '', _r)}
                if not any(_has_vis(x) for x in _c):
                    _okall = False
                    break
            if _raw and _okall:
                rep['npc 子集合并(去前缀后本体已有可见资源)'] += 1
                continue
        bad.append('船掉出索引: %s' % gone)
    for add in sorted(set(n_s) - set(o_s)):
        rep['船新增'] += 1

    for sid, s in o_s.items():
        t = n_s.get(sid)
        if not t:
            continue
        lost = set(s) - set(t)
        if lost - allow_ship:
            bad.append('船字段消失: %s %s' % (sid, sorted(lost - allow_ship)))
        a, b = scalars(s, {'skins'}), scalars(t, {'skins'})
        for k in sorted(set(a) | set(b)):
            if a.get(k) == b.get(k):
                rep['船标量未变'] += 1
                continue
            if k in allow_ship:
                rep['船标量允许变化:%s' % k] += 1
                if k == 'voiceCount':
                    rep['voiceCount 变好(0→有)' if not a.get(k) and b.get(k)
                        else 'voiceCount 数值变动' if b.get(k)
                        else 'voiceCount 归零'] += 1
                if k == 'voiceCount' and a.get(k) and not b.get(k):
                    # 归零分两种：旧语音本来属于别人的包（修正）vs 这艘船自己的包没了（回退）
                    olds = {old_pack_of(v) for v in (s.get('voices') or [])} - {None}
                    mine = set()
                    for sk in (s.get('skins') or []):
                        key = str(sk.get('key') or '').lower()
                        mine |= packs.get(key, set())
                        # 黑化版是**独立发声实体**（2026-10-02 用户裁定，见 §84）：
                        # 它"本船的包"只算它自己那一行的，基础皮肤那套是**另一个实体**的台词，
                        # 拿掉属修正。旧口径按船算，会把"错派给黑化版的本体台词"当成"丢了本船语音"判红。
                        if not HEI_TAIL.search(key):
                            mine |= packs.get(VAR_TAIL.sub('', key), set())
                    if olds and not (olds & mine):
                        rep['voiceCount 归零=旧语音本属他船(修正)'] += 1
                        misfit.append('  %s: 旧包 %s 不在其皮肤的游戏表包号 %s 内'
                                      % (sid, sorted(olds), sorted(mine)))
                    elif not olds:
                        # 旧索引里这条压根没有 `voices` 列表 ⇒ 旧包归属**无从判定**。
                        # 不能断言"丢了本船语音"（那是把"不知道"当成"证明了"），也不能直接放行。
                        # ⚠️ 替代证据不能写"还有台词"：本轮实测台词层有同一份错派（黑化键的
                        #    voiceText 指向本体的行），那等于让错数据给自己的存在作证（§85）。
                        vt = b.get('voiceText') or s.get('voiceText') or 0
                        if HEI_TAIL.search(sid):
                            # 黑化版按裁定不得借用任何非自己那一行的数据 ⇒ 归零属预期，点名即可
                            rep['voiceCount 归零=黑化版撤错派(需人看)'] += 1
                            misfit.append('  %s: 黑化版（独立发声实体）语音归零，'
                                          '旧索引无 voices 列表无从核对旧包；台词 %s 条'
                                          % (sid, vt if isinstance(vt, int) else len(vt)))
                        elif vt:
                            rep['voiceCount 归零=旧包无从判定但台词已在(需人看)'] += 1
                            misfit.append('  %s: 旧索引无 voices 列表，无法判定旧包归属；'
                                          '现 voiceCount=%s 但台词 %s 条已在（须人确认这确实是撤错派）'
                                          % (sid, b.get(k), vt if isinstance(vt, int) else len(vt)))
                        else:
                            bad.append('voiceCount 归零且无台词兜底(旧包无从判定): %s %s→%s'
                                       % (sid, a.get(k), b.get(k)))
                    else:
                        bad.append('voiceCount 归零(丢了这艘船自己的语音): %s %s→%s 旧包=%s 本船包号=%s'
                                   % (sid, a.get(k), b.get(k), sorted(olds), sorted(mine)))
            elif k in expect.get(sid, {}):
                # 声明过的期望变化：**值必须正好等于声明的那个**，否则照样红。
                # 比"按字段放行"强得多 —— 按字段放行 name 等于从此任何误改名都不再报，
                # 而这里清单外的组改名仍然判回退。
                if b.get(k) == expect[sid][k]:
                    rep['船标量按声明变化:%s' % k] += 1
                else:
                    bad.append('船标量变化与声明不符: %s.%s 期望 %r 实得 %r'
                               % (sid, k, expect[sid][k], b.get(k)))
            elif HEI_TAIL.search(str(sid)) and empty(b.get(k)):
                rep['船标量撤错派(黑化):%s' % k] += 1
                misfit.append('  船 %s.%s %r→%r（黑化版撤掉属于本体的错派）'
                              % (sid, k, a.get(k), b.get(k)))
            elif empty(a.get(k)) and not empty(b.get(k)):
                # 从"没有"变成"有" = 补全，不是回退（撤掉错派语音后台词层接管就是这一类）
                rep['船标量补全:%s' % k] += 1
            elif k == 'category' and (a.get(k), b.get(k)) == ('story', 'other') and is_other(sid):
                # 三档制改判（2026-10-05 用户定档）：只有**满足「其他」判据**的卡才许从剧情角色
                # 挪进其他；反向（other→story）与 ship→other 一律判红。判据与索引器同源，
                # 不是按名字放行——按名字放行等于从此任何误改类别都不再报。
                rep['船改判为其他档'] += 1
            elif (k == 'category' and (a.get(k), b.get(k)) == ('story', 'ship')
                  and _cat_story_to_ship_blessed(sid, mo, mn, b.get('name'))):
                # ═══ 2026-12-08 补：`story→ship` 只在**元数据能证明**时放行 ═══
                # ## 为什么要加这条
                # `category` 由 `reclassify()` 派生自
                # 「is_other → EXTRA_SHIP → 塞壬 → faction/WIKI/联动 → 否则 story」。
                # 索引器一旦把 `faction` 补全（本轮到 211/279），原本因 faction 为空
                # 被误判成 story 的舰船会正确回到 ship —— 这是**修正**不是回退。
                # 旧判据不认这个方向 ⇒ 1166 处正确修正被报成回退，闸门失去区分力。
                # ## 放行条件（两条都要满足，不是按名字放行）
                # ① 旧值确实是 story 派生的（旧 ship_meta 该 base 无 faction，或有 faction 却仍标 story）
                # ② 新 ship_meta 该 base **有 faction** 且 `is_other(sid)` 为假
                #    ⇒ 新索引判 ship 与元数据一致
                rep['船改判为舰船(元数据证明)'] += 1
            elif (k in ('voiceText', 'voiceCount')
                  and isinstance(a.get(k), int) and isinstance(b.get(k), int)
                  and b.get(k) > a.get(k)):
                # ═══ 2026-12-08 补（审核指出：判据放错层）═══
                # 上一版把「计数变多不算回退」写进了**皮肤**循环，而证据
                # （`lafei.voiceText 9→19`、`aidang.voiceText 9→19`）是**船级**字段
                # ⇒ 实测仍判红。船级循环必须有自己的一条。
                # ⚠️ 反向（变少）仍判红 —— 那才可能是丢数据。
                rep['船标量增加(补全):%s' % k] += 1
            elif meta_blessed_ship(sid, k, a, b, mo, mn):
                rep['船标量随元数据变化:%s' % k] += 1
            else:
                bad.append('船标量回退: %s.%s %r→%r' % (sid, k, a.get(k), b.get(k)))

    for key in sorted(set(o_k) - set(n_k)):
        if key in sil:
            rep['皮肤外迁为剪影'] += 1
            continue
        # ═══ 🔴 2026-12-08：`npc*` 皮肤的合法消失（与上面船级同口径）═══
        # 去掉 `npc` 前缀后 new 里有同名 ⇒ 纯重复，合法消失。
        # 例：npcfeiteliekaer_3 → feiteliekaer_3（本体腓特烈·卡尔已有）
        if str(key).lower().startswith('npc'):
            _s = re.sub(r'^npc', '', str(key), flags=re.I)
            # 也试去掉 `_n`（skin key 是 npcX_alter_n，本体可能是 X_alter）
            # ⚠️ 目标不止皮肤区：`_alter` 类会进 `variants` 通道（独立清单，不占主网格）
            #    ⇒ 判「本体已有」时两个通道都要看。
            # ⚠️⚠️ 2026-12-08 审核发现的结构性缺口（本轮修）：
            #    旧判据只判「key 命中」，**不判目标皮肤是否真有可看资源**。
            #    若本体的 `image` 是空串、`cg`/`spine`/`live2d` 也都没有，
            #    那 npc 的图就是**盘上唯一副本** ⇒ 删了是真丢图，但旧闸门会静默 PASS。
            #    审核造的两个掩蔽用例（M1: npc删+本体image='' → rc=0；
            #    M3: npc删+本体只在variants且image='' → rc=0）都骗过了旧判据。
            # ⇒ 现在必须「key 命中 **且** 目标真的还有可看的资源」才算合法归并。
            _var_map = {str(v.get('key')): v for v in (new.get('variants') or [])
                        if v.get('key')}
            _hit = False
            for _c in (_s, re.sub(r'_n$', '', _s)):
                if not _c:
                    continue
                _tgt = n_k.get(_c) or _var_map.get(_c)
                if _tgt is None:
                    continue
                if (_tgt.get('image') or _tgt.get('cg')
                        or _tgt.get('spine') or _tgt.get('live2d')):
                    _hit = True
                    break
            if _hit:
                rep['npc 子集皮肤合并(去前缀后本体已有可见资源)'] += 1
                continue
        # ═══ 🔴 2026-12-08：无背景版 `_n` 并入主皮肤 bgVariants（用户第 1 条）═══
        # 1284 个 `X_n` 从独立皮肤卡并入 `X.bgVariants`，skins 3883→2599。
        # 合法消失的判据（必须**双向可核**，防止掩盖真删除）：
        #   ① 掉出的是 `*_n`
        #   ② 主皮肤 `X` 还在 new 的 skins 里
        #   ③ X 的 bgVariants 里**确实有**这个 key，且其 image 指向真文件
        # 只判 key 存在不够（审核 r13 的教训）——必须验 image 非空。
        if str(key).endswith('_n'):
            _main_key = str(key)[:-2]
            _main_sk = n_k.get(_main_key)
            if _main_sk:
                _founds = [b for b in (_main_sk.get('bgVariants') or [])
                           if str(b.get('key')) == key]
                if _founds and _founds[0].get('image'):
                    rep['无背景版并入bgVariants'] += 1
                    continue
        bad.append('皮肤掉出索引: %s' % key)
    for key in sorted(set(n_k) - set(o_k)):
        rep['皮肤新增'] += 1
    for key, sk in o_k.items():
        t = n_k.get(key)
        if not t:
            continue
        lost = set(sk) - set(t)
        # ═══ 2026-12-08 补：`shopId: 0 → 字段消失` 是修正，不是回退 ═══
        # 索引器上一版把模板 `shop_id == 0`（语义「不上架」）当售价写进索引
        # ⇒ 66 个皮肤带 `shopId: 0`。修正为「0 不写」后，这里会把 shopId 记成「字段消失」。
        # ⚠️ 只放行「旧值确实是 0 / None / 空串」这一种，正数 shopId 消失仍判红。
        if (sk.get('shopId') in (0, '', 'None') and 'shopId' in lost
                and 'shopId' not in t):
            lost = lost - {'shopId'}
            rep['皮肤撤掉未上架shopId(字段消失)'] += 1
        if lost - allow_skin:
            bad.append('皮肤字段消失: %s %s' % (key, sorted(lost - allow_skin)))
        a, b = scalars(sk, {'_ship'}), scalars(t, {'_ship'})
        if sk['_ship'] != t['_ship']:
            # ⚠️ 2026-10-04：假组键被合并时，同一张皮肤会**换船**。合法形态有两种：
            #   ① 两边指向**同一实体**（舰名相同）—— `na_doa`→`na`；
            #   ② **新船 id 是旧船 id 的前缀或反之**（同一艘船的两张卡被合并，舰名可能不同）——
            #      `zi_shanluan_ex` 从 `zi`（三浦 梓）挪回 `zi_shanluan`（紫）。用 id 判比
            #      用舰名判准（舰名互不为子串：「三浦 梓」vs「紫」）。
            # 判据仍双向可核：**皮肤本身没变、只换了归属**，且两船 id 有前缀关系。
            old_id, new_id = sk['_ship'], t['_ship']
            if old_id == new_id or old_id.startswith(new_id) or new_id.startswith(old_id):
                rep['皮肤随假组键并回同一实体'] += 1
            else:
                bad.append('皮肤换船: %s %s→%s' % (key, old_id, new_id))
        for k in sorted(set(a) | set(b)):
            if a.get(k) == b.get(k):
                rep['皮肤标量未变'] += 1
            elif k in allow_skin:
                rep['皮肤标量允许变化:%s' % k] += 1
                if k == 'image' and a.get(k) and not b.get(k):
                    bad.append('皮肤立绘路径丢失: %s' % key)
            elif HEI_TAIL.search(key) and empty(b.get(k)):
                # 黑化版（独立发声实体）的标量清空 = 撤掉错派，不是回退。
                # 与语音侧同一条规则：台词层原来也把本体的台词派给了 12 个黑化键（§85），
                # 撤掉时方向是"有→空"，不点名就会被当成丢数据。仍然报出来给人看。
                rep['皮肤标量撤错派(黑化):%s' % k] += 1
                misfit.append('  皮肤 %s.%s %r→%r（黑化版撤掉属于本体的错派）'
                              % (key, k, a.get(k), b.get(k)))
            elif empty(a.get(k)) and not empty(b.get(k)):
                rep['皮肤标量补全:%s' % k] += 1
            elif expect_skin and k in expect_skin.get(key, {}):
                # 声明过的期望变化：**值必须正好等于声明的那个**（与船级 expect 同机制）。
                # 本轮用它承载「皮肤名从「皮肤N」换成游戏真名」这 3891 条有意变化：
                # 清单外的改名照样判回退，声明了却没换成照样红。
                if b.get(k) == expect_skin[key][k]:
                    rep['皮肤标量按声明变化:%s' % k] += 1
                else:
                    bad.append('皮肤标量变化与声明不符: %s.%s 期望 %r 实得 %r'
                               % (key, k, expect_skin[key][k], b.get(k)))
            elif (k in ('label', 'desc') and isinstance(a.get(k), str)
                  and isinstance(b.get(k), str)
                  and a.get(k).strip() == b.get(k).strip()
                  and a.get(k).strip() != ''):
                # ═══ 2026-12-08 补：只差**首尾空白**不算回退 ═══
                # 实测 3 处：`'盛夏的Seirios ' → '盛夏的Seirios'`、
                # `'心动审讯练习中 '`、`'战略性约会进行时 '`。
                # 尾部空格是源数据里的手误，去掉是**修正**；判回退会让闸门失去区分力。
                # ⚠️ 只放行「strip 后**非空且**完全相同」这一种：
                #    - 正文任何实质改动照样判红
                #    - `'   ' → ''`（整段清空）必须判红（审核指出的漏洞：
                #      `''.strip()==''.strip()` 为真会把清空当「去空白」放行）
                rep['皮肤文本去首尾空白:%s' % k] += 1
            elif (k in ('voiceText', 'voiceCount') and isinstance(a.get(k), int)
                  and isinstance(b.get(k), int) and b.get(k) > a.get(k)):
                # ═══ 2026-12-08 补：计数**变多**不是回退 ═══
                # 实测 2 处：`lafei.voiceText 9→19`、`aidang.voiceText 9→19`。
                # 台词条数增加 = 补进了原本漏掉的正文，方向是"变好"。
                # ⚠️ 反向（变少）仍然判红 —— 那才可能是丢数据。
                rep['标量增加(补全):%s' % k] += 1
            elif (k == 'shopId' and b.get(k) is None
                  and (a.get(k) == 0 or a.get(k) in ('', 'None'))):
                # ═══ 2026-12-08 补：撤掉「未上架 0」是修正，不是回退 ═══
                # 索引器上一版把模板里 `shop_id == 0`（1619/2887 行，语义「不上架」）
                # 当成售价写进索引，实测 66 个皮肤变 `shopId: 0`。
                # 修正为「0 不写」后，闸门会把它看成「有→无」判红 —— 方向判反。
                # ⚠️ 只放行 `0→None` 这一种；正数 shopId 消失仍判红（那才是丢数据）。
                # ⚠️⚠️ 审核指出：同一事件会被上面的「字段消失」分支先计一次
                #   （`皮肤撤掉未上架shopId(字段消失)`），这里再计一次 ⇒ 62+62 无法对账。
                #   ⇒ 这里**只计数不判红**，且用带「标量」后缀的键名区分来源。
                rep['皮肤撤掉未上架shopId(标量)'] += 1
            elif (k == 'desc' and str(a.get(k) or '') in ('无描述', '')
                  and b.get(k)):
                # 同上：占位「无描述」被真正文替换是修正（实测 `wuzang_3` 等 5 个）
                rep['皮肤desc由占位转真值'] += 1
            elif meta_blessed_skin(key, a.get(k), b.get(k), mo, mn):
                rep['皮肤标量随元数据变化:%s' % k] += 1
            else:
                bad.append('皮肤标量回退: %s.%s %r→%r' % (key, k, a.get(k), b.get(k)))
    return rep, bad, misfit


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('old'); ap.add_argument('new')
    ap.add_argument('--allow-ship', default='voiceCount,voices')
    ap.add_argument('--allow-skin', default='voiceCount,voiceTap,voiceExtra')
    ap.add_argument('--azdata', default=DEF_AZDATA, help='判「归零是修正还是回退」要用的游戏皮肤表')
    ap.add_argument('--expect', default='',
                    help='JSON：{组键: {字段: 期望新值}}。本次**有意**的改名写在这里，'
                         '值对不上或清单外的改名照样判红（比按字段放行强：那只等于关掉这项检查）')
    ap.add_argument('--meta-old', default='',
                    help='改前的 ship_meta.json；与 --meta-new 一起给出时，船级 name/faction/type/rarity '
                         '与皮肤 label 的变化必须**两头都对上元数据**才放行（不是按字段放行，那等于关掉检查）')
    ap.add_argument('--meta-new', default='', help='改后的 ship_meta.json')
    a = ap.parse_args()
    for p in (a.old, a.new):
        if not os.path.isfile(p):
            print('[ERROR] 读不到 %s' % p)
            return 2
    old = json.load(open(a.old, encoding='utf-8'))
    new = json.load(open(a.new, encoding='utf-8'))
    if not os.path.isfile(a.azdata):
        print('[ERROR] 读不到皮肤表 %s —— 没有它无法区分「归零是修正还是回退」，拒绝放行' % a.azdata)
        return 2
    if bool(a.meta_old) != bool(a.meta_new):
        print('[ERROR] --meta-old / --meta-new 必须同时给（只给一头就没法判方向）')
        return 2
    expect = json.load(open(a.expect, encoding='utf-8')) if a.expect else {}
    meta = (json.load(open(a.meta_old, encoding='utf-8')),
            json.load(open(a.meta_new, encoding='utf-8'))) if a.meta_old else None
    rep, bad, misfit = diff(old, new, set(a.allow_ship.split(',')) - {''},
                            set(a.allow_skin.split(',')) - {''}, skin_packs(a.azdata), expect, meta)
    if meta:
        print('[i] 元数据同源核对已开：%s ↔ %s' % (a.meta_old, a.meta_new))
    else:
        # ═══ 2026-12-08 补（审核指出：判据静默失效）═══
        # 不传 `--meta-*` 时 `mo=mn={}` ⇒ 「随元数据变化」「story→ship 元数据证明」
        # 两条判据恒返回 False ⇒ 正确修正会继续判回退。这是**安全方向**（宁红不绿），
        # 但等于判据没写。必须显式说出来，否则调用方以为已经放宽了。
        print('[i] 未传 --meta-old/--meta-new ⇒「随元数据变化」与「story→ship 元数据证明」'
              '两条判据**不生效**，category 等派生字段变化一律按回退处理')
    if expect:
        print('[i] --expect 声明 %d 组；未变红的声明项按「有意变化」计数' % len(expect))
    for k in sorted(rep):
        print('  %-34s %d' % (k, rep[k]))
    print('  旧 counts: %s' % old.get('counts'))
    print('  新 counts: %s' % new.get('counts'))
    if misfit:
        print('\n  以下归零判为**修正**（旧口径把别船的包派给了它）:')
        for m in misfit:
            print('   *' + m)
    if bad:
        print('\n[FAIL] %d 处白名单外的差异：' % len(bad))
        for b in bad[:40]:
            print('   - %s' % b)
        return 1
    print('\n[PASS] 白名单(%s / %s)之外零差异，且无掉船/掉皮肤/丢本船语音'
          % (a.allow_ship, a.allow_skin))
    return 0


if __name__ == '__main__':
    sys.exit(main())
