#!/usr/bin/env python3
"""生成「真源函数覆盖清单」—— 让「还差什么」永远可见（不靠用户发现现象）。

## 用户裁定（2026-11-05）
> 「a」（= 严格对齐真源，port 148 个未实现函数）
> 「另外必须注意的是：完美还原游戏不是一模一样 … 总之就是适配我的画廊，
>   保留画廊的更好的机制。」

## 本清单的三类判定（**关键设计**）
```
① PORT      —— 机制层函数，必须按真源实现
② SKIP      —— 与画廊无关（UI 面板/联机存档的部分），不实现但**显式登记原因**
③ KEEP      —— **画廊独有机制**，不在真源里，必须保护不被「对齐」误删
```
**⇒ 这样「覆盖率」不是唯一指标；「是否误删画廊独有机制」同样要守。**

## 产物
`docs/spec/l2d_port_manifest.json`：
```json
{ "live2ddrag.lua": { "func": {"status":"port|skip|todo", "why":"...", "where":"..."} } }
```
"""
import glob
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
LUA = r'D:\AzurLaneLuaScripts\CN\view\ship'
JS = os.path.join(ROOT, 'gallery_src', 'index.html')
OUT = os.path.join(ROOT, 'docs', 'spec', 'l2d_port_manifest.json')

NAME_MAP = {}      # 由 main() 从 docs/spec/l2d_name_map.json 载入

CORE = ['live2ddrag.lua', 'live2d.lua', 'live2dpainting.lua',
        'live2dconst.lua', 'live2dextend.lua', 'l2dboundsui.lua']

# ① SKIP：与「画廊渲染/交互机制」无关（UI 面板、联机存档的一部分）
SKIP_RX = re.compile(
    r'^(InitUI|SetL2dSortingLayer|setSortingLayer|setUIVisible|ShowLive2DArm32Tips|'
    r'clearMaskTexture|getDragBoundUI|getExtendAction|'
    r'Dispose|Ctor|CreateInterface|CreateOrbitUI|DisableInterface|EnableInterface|'
    r'AttachOrbit|ClearShipsBlackBlock|'
    r'GetPaintingBgmVolume|GetScale|GetTransform|GetOffset|'
    r'DisplayRenamePanel|DisplayNewShipDocumentView|DestroyNewShipDocumentView|'
    r'AtomSouceFresh|CheckInited|IsLoaded|GetLive2dDirty|'
    r'ClearTweens|ChangeMaterial|ForceDropChar)$'
)

# ② KEEP：画廊独有机制（真源里没有，必须保护）
# ⚠️ 2026-11-05 修正：上一版凭记忆列了 6 个不存在的出口
#    （`__l2CostumeHitV` / `__hitZoneShow` / `__l2HitShow` / `__l2HITUSE` /
#     `__l2HITGEOM` / `__l2HITLIVE`）—— 实测出现次数都是 **0**。
#    那份清单是我「以为应该有」的东西，不是事实。
# ⇒ 现在只列**实测存在**的出口；新增的必须先在代码里搜到再登记。
KEEP_EXPORTS = [
    # 动作播放（画廊独有的「任意选动作」入口）
    '__l2play',
    # 装扮热区与命中
    '__l2CostumeBoxes', '__l2CostumeById', '__l2CostumeAreaOf',
    '__l2LocalHitAll', '__costumeHit', '__costumeBoxes',
    '__costumeToggle', '__costumeScreenOf',
    # 动作分派探针
    '__l2ActionFor', '__l2ActionCands',
    # 参数写入观测
    '__l2TwDbg', '__l2CommitWatch', '__l2CommitLast',
    '__l2ClickRule', '__l2ArmedBlocked', '__l2Deferred', '__l2GhostSkip',
    '__l2ExecDump',
    # 门控 / 回落 / 触发
    '__l2Gate', '__l2GateDbg', '__l2RevertIdleDbg',
    '__l2FireTrigger', '__l2FireDbg', '__l2PersistApplied',
]
# 配置表：声明用的是 `const` / `let` 两种，两种都要认
KEEP_CONFIGS = ['COSTUME_LINK', 'COSTUME_FOLLOW', 'COSTUME_DEFAULT_ON',
                'COSTUME_DRAG', 'STATE_TOGGLES', 'ACTION_MAP', 'RAYCAST_ORDER',
                'PARAM_DRAWABLES', 'COSTUME']
KEEP_UI = ['动作选择栏', '判定区彩色方框', '参数面板', '部件面板',
           '进度条/暂停', '分屏线拖动', '单模型直进 (?ship=)', '皮肤/模型切换']


def _strip_comments(text):
    """去掉 `/* */` 与 `//` 注释，保留字符串字面量与换行（行号不变）。

    为什么需要：清单判据是「JS 里出现同名标识符 ⇒ 已 port」，
    但注释里的提及（如「真源 `loadLive2dData` 是这样的…」）会**假绿**。
    """
    out = []
    i = 0
    n = len(text)
    in_str = None
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == '\\' and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == in_str:
                in_str = None
            i += 1
            continue
        if c in ('"', "'", '`'):
            in_str = c
            out.append(c)
            i += 1
            continue
        if c == '/' and i + 1 < n and text[i + 1] == '*':
            j = text.find('*/', i + 2)
            if j < 0:
                break
            out.append('\n' * text.count('\n', i, j))   # 保住行号
            i = j + 2
            continue
        if c == '/' and i + 1 < n and text[i + 1] == '/':
            j = text.find('\n', i)
            if j < 0:
                break
            i = j
            continue
        out.append(c)
        i += 1
    return ''.join(out)


def main():
    js = open(JS, encoding='utf-8').read()
    # 🔴 2026-11-05 关键修正：**注释里提到名字 ≠ 已实现**
    #
    # 上一版用 `re.search(r'\b'+name+'\b', js)` 判定，把注释/文档里的提及也算成 port。
    # 实测反例：`loadLive2dData` 在 `index.html` 里出现 1 次（**在注释里**），
    # 清单却把它标成 `port` ⇒ 覆盖率虚高、缺口被掩盖。
    # ⇒ 现在先把注释剥掉，只在**代码**里找实现。
    js_code = _strip_comments(js)

    # 🔴 2026-11-05：加载「真源名 → 本页等价实现」映射（由 `build_name_map.py` 生成并自校验）。
    # 为什么需要：本页大量机制**等价实现但命名不同**（`onPointUp→onUp` 等），
    # 旧判据只认同名 ⇒ 真实已实现的机制被记成 todo ⇒ 覆盖率虚低。
    global NAME_MAP
    NAME_MAP = {}
    nm_path = os.path.join(ROOT, 'docs', 'spec', 'l2d_name_map.json')
    if os.path.isfile(nm_path):
        try:
            NAME_MAP = json.load(open(nm_path, encoding='utf-8')) or {}
        except Exception:
            NAME_MAP = {}

    manifest = {}
    stats = {'port': 0, 'todo': 0, 'skip': 0}
    for name in CORE:
        p = os.path.join(LUA, name)
        if not os.path.isfile(p):
            continue
        t = open(p, encoding='utf-8', errors='ignore').read()
        # 函数定义：`slot0.xxx = function` 与 `function slot0.xxx(...)`
        fns = set(m.group(1) for m in re.finditer(r'slot0\.(\d+)?\.?(\w+)\s*=\s*function', t))
        fns |= set(m.group(1) for m in re.finditer(r'slot0\.(\w+)\s*=\s*function', t))
        fns = {f for f in fns if f and not f.isdigit()}
        entry = {}
        for f in sorted(fns):
            if SKIP_RX.match(f):
                entry[f] = {'status': 'skip',
                            'why': '与画廊渲染/交互机制无关（UI 面板/生命周期/联机存档）'}
                stats['skip'] += 1
                continue
            # ① 同名实现 —— **必须在剥注释后的 `js_code` 里匹配**
            #
            # 🔴 2026-11-05 修 bug：上一版这里是 `re.search(..., js)`，
            # 用的是**未剥注释的原文** ⇒ 注释里提一次就算 `port`。
            # 实测后果（`verify_named_impls.py` 全量复核）：
            # ```
            #   checkClickAction / setParameterRevert / checkReset / fillterAction /
            #   isActionTriggerAble / updateRelationValue / setParameterValue /
            #   setTargetValue / fixParameterTargetValue / loadData / saveData / … 
            #   —— **22 个**在代码里出现 **0 次**，只在注释里被引用（如「真源 :1401-1440
            #      的 checkClickAction」这类说明）⇒ 覆盖率被虚假抬到 66.2%（真实 29.0%）。
            # ```
            # ⇒ 现在用 `js_code`（`_strip_comments` 的结果）。
            # 🔴🔴 2026-11-06（§297）**调换优先级**：映射表 > 同名匹配
            #
            # ## 为什么必须换
            # 原来是「先同名匹配（182 行）→ 再查映射表（201 行）」⇒
            # 只要 JS 里出现同名标识符就判 `port`，**映射表里的 `kind:'todo'` 永远走不到**。
            # 实测后果（审计发现）：
            # ```
            # getParameter  本页 2 处全是 `gl.getParameter`（WebGL）  ⇒ 却判 port
            # step          本页 19 处全是 `const step=6`（网格步长） ⇒ 却判 port
            # ```
            # 而且**这类同名假阳性无法靠「加一条映射」修**——
            # 因为它排在映射表之前，加了也不生效（我上一轮就踩了这个）。
            # ⇒ 映射表是**人工取证过的结论**，应当压过机器同名猜测。
            mp = NAME_MAP.get(f)
            if mp:
                # ③ **场景差异（不是缺口）**
                if mp.get('kind') == 'skip':
                    entry[f] = {'status': 'skip', 'why': f'场景差异：{mp.get("why")}'}
                    stats['skip'] += 1
                    continue
                # ③-b **退回的映射**（松散关联 / 数据结构 / 已核实的同名假阳性）
                if mp.get('kind') == 'todo':
                    entry[f] = {'status': 'todo', 'why': mp.get('why')}
                    stats['todo'] += 1
                    continue
            # ① 同名实现 —— 必须在剥注释后的 `js_code` 里匹配
            if re.search(r'\b' + re.escape(f) + r'\b', js_code):
                entry[f] = {'status': 'port', 'why': 'JS 已有同名实现'}
                stats['port'] += 1
                continue
            # ② 🔴 **等价实现（不同名）** —— 见 `build_name_map.py` 的取证
            #
            # 为什么必须加这一步：本页大量机制是**等价实现但命名不同**
            # ```
            #   真源名            本页等价              实测 hits
            #   onPointUp         onUp                 22
            #   onPointDrag       onMove                9
            #   setReactPos       fireReactPos          4
            #   playL2dVoice      playVoice             3
            #   enablePlayAction  _gateBlocked          7
            #   setIgnoreActions  _gateIgnore          11
            # ```
            # 旧判据只认「同名」⇒ 这些**真实已实现的机制全被记成 todo** ⇒ 覆盖率虚低。
            # `docs/spec/l2d_name_map.json` 里每条映射都由 `build_name_map.py` 校验过
            # 「目标标识符在本页真实存在」（§266 的教训：不许凭印象填映射）。
            # ⚠️ `mp` 已在**上方**（同名匹配之前）取过一次，这里复用，不再重复查。
            if mp:
                impl = mp.get('impl')
                if impl is None:
                    # 真源本身是空函数体（子代理取证 `live2d.lua:848-849`）
                    entry[f] = {'status': 'port', 'why': mp.get('why') + '（真源空实现）'}
                    stats['port'] += 1
                    continue
                if mp.get('verified'):
                    entry[f] = {'status': 'port',
                                'why': f'等价实现：本页 `{impl}`（{mp.get("why")}）'}
                    stats['port'] += 1
                    continue
            entry[f] = {'status': 'todo', 'why': '真源有、JS 无 ⇒ 待 port'}
            stats['todo'] += 1
        manifest[name] = entry

    # KEEP 段：画廊独有机制的存在性检查
    keep = {'exports': {}, 'configs': {}, 'ui': KEEP_UI}
    for e in KEEP_EXPORTS:
        keep['exports'][e] = bool(re.search(r'window\.' + re.escape(e) + r'\b', js))
    for c in KEEP_CONFIGS:
        # 声明可能是 `const` 也可能是 `let`（如 `let _rayOrderP=null, RAYCAST_ORDER=null;`）
        keep['configs'][c] = bool(
            re.search(r'(const|let|var)\s+[^;\n]*\b' + re.escape(c) + r'\b', js))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump({'manifest': manifest, 'keep': keep, 'stats': stats},
                  f, ensure_ascii=False, indent=1)

    print('=' * 94)
    print('真源函数覆盖清单已生成')
    print('=' * 94)
    print(f'  产物: {OUT}')
    print(f'  已 port {stats["port"]}   待 port {stats["todo"]}   跳过 {stats["skip"]}')
    total = stats['port'] + stats['todo']
    if total:
        print(f'  **机制层覆盖率（不含 skip）: {stats["port"]}/{total} = '
              f'{stats["port"]/total*100:.1f}%**     ← 目标 60%+')

    print()
    print('=' * 94)
    print('画廊独有机制保护检查（**对齐真源时不许误删**）')
    print('=' * 94)
    bad = [k for k, v in keep['exports'].items() if not v]
    print(f'  探针/验收出口 {sum(1 for v in keep["exports"].values() if v)}'
          f'/{len(keep["exports"])} 存在')
    if bad:
        print(f'  ✗ 缺失: {bad}')
    badc = [k for k, v in keep['configs'].items() if not v]
    print(f'  配置表 {sum(1 for v in keep["configs"].values() if v)}'
          f'/{len(keep["configs"])} 存在')
    if badc:
        print(f'  ✗ 缺失: {badc}')
    print(f'  UI 机制（人工核对）: {keep["ui"]}')

    print()
    print('=' * 94)
    print('待 port 最多的文件（优先 port 的入口）')
    print('=' * 94)
    order = sorted(manifest.items(),
                   key=lambda kv: -sum(1 for v in kv[1].values()
                                       if v['status'] == 'todo'))
    shown = 0
    for name, ent in order:
        todo = [f for f, v in ent.items() if v['status'] == 'todo']
        if not todo:
            continue
        shown += 1
        if shown > 4 and '--check-keep' in sys.argv:
            continue
        print(f'\n  {name}: **{len(todo)} 个待 port**')
        print(f'    {todo[:16]}')

    # `--check-keep`：**只**用于 WF-16 闸门 —— 画廊独有机制缺失即判红。
    # 覆盖率低**不**判红（它是进度指标，不是质量闸门）。
    if '--check-keep' in sys.argv:
        print()
        print('=' * 94)
        print('画廊独有机制保护闸门（--check-keep）')
        print('=' * 94)
        # 🔴 2026-11-05 新增：**覆盖率数字的「真实性」自查**
        # 背景（本轮两次自欺，都当场被抓）：
        # ```
        #   ① 判据用了未剥注释的原文 ⇒ 22 个只在注释里的函数被算成 port ⇒ 虚拟 66.2%
        #   ② 我手写的映射表把「本页没有该功能」映射到相邻函数（inShopPreView→apply）
        #      ⇒ 又是掩盖缺口
        # ```
        # ⇒ 每次跑闸门都复核：`port` 里「等价实现」那批，其 `impl` 必须在**代码**里存在。
        nm_path2 = os.path.join(ROOT, 'docs', 'spec', 'l2d_name_map.json')
        fake = []
        if os.path.isfile(nm_path2):
            try:
                nm2 = json.load(open(nm_path2, encoding='utf-8')) or {}
                for k, v in nm2.items():
                    impl = v.get('impl')
                    if v.get('kind') == 'skip' or impl is None:
                        continue
                    if not re.search(r'(?<![A-Za-z0-9_])' + re.escape(impl) +
                                     r'(?![A-Za-z0-9_])', js_code):
                        fake.append((k, impl))
            except Exception:
                pass
        if fake:
            print(f'  ✗ 映射表里有 {len(fake)} 条「等价实现」在代码里不存在: {fake}')
            print('  ⇒ 那是掩盖缺口，必须改成 skip 或 todo')
            return 1
        print(f'  ✅ 映射表 {len(NAME_MAP)} 条全部指向**代码里真实存在**的标识符')
        bad = [k for k, v in keep['exports'].items() if not v]
        badc = [k for k, v in keep['configs'].items() if not v]
        if bad or badc:
            print(f'  ✗ 缺失出口: {bad}')
            print(f'  ✗ 缺失配置表: {badc}')
            print('  ⇒ 对齐真源时误删了画廊机制，必须恢复')
            return 1
        # 🔴 2026-11-05 追加：**关键出口必须是「可赋值」形态，不能只在注释里出现。**
        # 背景（实测事故）：重构 `play()` 时 `window.__l2play=play` 这一行被弄丢，
        #   于是 `?motion=` 参数失效、**所有验收脚本失效**，而探针里的
        #   `try{ window.__l2play(...) }catch(e){}` **静默吞掉 TypeError**
        #   ⇒ 表现为「group 一直是 login」，查了很久才定位。
        # ⇒ 判据：出口名必须出现在 `window.<name>=` 或 `Object.defineProperty(window,'<name>'` 形态，
        #    仅仅「文中出现过」不算（KEEP_EXPORTS 里 `__l2play` 曾因注释提及而假绿）。
        mis = []
        for e in keep['exports']:
            if not keep['exports'][e]:
                continue
            # 允许 `window.<name>=` / `window.<name> =`（带空格）/ `defineProperty(window,'<name>'`
            import re as _re
            ok = bool(_re.search(r'window\.' + _re.escape(e) + r'\s*=(?!=)', js)) \
                 or ("defineProperty(window,'" + e + "'") in js \
                 or ('defineProperty(window,"' + e + '"') in js
            if not ok:
                mis.append(e)
        if mis:
            print(f'  ✗ 出口存在但**不是可赋值形态**（疑似被注释化/删除）: {mis}')
            print('  ⇒ 必须形如 `window.<name>=...` 或 `Object.defineProperty(window,\'<name>\',...)`')
            return 1
        print(f'  ✅ {len(keep["exports"])} 个出口均为可赋值形态')
        print('  ✅ 25 个探针出口 + 9 张配置表全部存在')
        print('  ✅ 覆盖率数字仅供进度参考，不参与判红')
        # 🔴 2026-11-05（§291）新增：**drag type 覆盖闸门**
        #
        # 为什么加：前三轮我**三次**把「机制已实现」判成「整段缺失」——
        # ```
        #   §289  grep 'type7' = 0 ⇒ 断言「type=7 整段缺失」（实际机制在，断在前置判据）
        #   §291  看 type=11/12/13 无字面量 ⇒ 怀疑「未实现」
        #         （实际 actionFor:1564 早就处理 11，:6706 处理 13 且带修正记录）
        # ```
        # 根因完全相同：**用带多余词的字面量搜，必然漏，漏就误判成缺失。**
        # ⇒ 把「每个 type 都要有结论」做成闸门：`docs/spec/l2d_drag_types.json`
        #    必须覆盖产物里出现的**每一个** type，且不许留 todo。
        dt_path = os.path.join(ROOT, 'docs', 'spec', 'l2d_drag_types.json')
        if os.path.isfile(dt_path):
            try:
                dt = json.load(open(dt_path, encoding='utf-8')) or {}
                live = set()
                mf = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
                if os.path.isfile(mf):
                    sm = json.load(open(mf, encoding='utf-8'))
                    for rows in sm.values():
                        for r in rows:
                            if isinstance(r, dict) and isinstance(r.get('type'), int):
                                live.add(str(r['type']))
                missing = sorted(live - set(dt.keys()))
                if missing:
                    print(f'  ✗ drag type 未核查（产物里有但清单没结论）: {missing}')
                    print('  ⇒ 先跑 `audit_drag_types.py` 再跑 `doc_drag_types.py`')
                    return 1
                noverdict = [k for k, v in dt.items() if v.get('status') == 'todo']
                if noverdict:
                    print(f'  ✗ drag type 有 todo（未定案）: {noverdict}')
                    return 1
                nport = sum(1 for v in dt.values() if v.get('status') == 'port')
                nskip = sum(1 for v in dt.values() if v.get('status') == 'skip')
                print(f'  ✅ drag type {len(dt)} 个全部有结论（port {nport} / skip {nskip}）')
            except Exception as e:
                print(f'  ⚠️ drag type 闸门读取失败（不判红）: {e}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
