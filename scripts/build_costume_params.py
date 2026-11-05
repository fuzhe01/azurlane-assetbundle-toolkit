#!/usr/bin/env python3
"""从**真源**生成换装参数表（costume_params.json）。

## 为什么重写（2026-11-03）

旧版 `export_costume_params.py` 靠「值域扫描 + 名称语义命中 + drawable 映射」推断，
产物 `costume_params.json` 在盘上**根本不存在** ⇒ 前端「换装」区永远是空的。
（用户报告：换装参数没生效入口、需要在特定动作页点击才行。）

真源其实一直都在：`ship_l2d.json` 的 `parameter` 字段就是**游戏里可被互动区驱动的参数**，
经 `build_ship_l2d_map.py` 导出为 `ship_l2d_map.json` 的 `kind=='circle'`（点按切档）
与 `kind=='drag'`（拖动调值）条目。它自带：
  · `param`     参数名
  · `draw`      驱动它的判定区名（可反查语义）
  · `range`     值域（真源给出，不用扫）
  · `smooth`    过渡时长（默认 100ms）
  · `target`    档位目标值（点按时的目标）

⇒ 本脚本只做**转格式**，不做任何推断。

## 判据（可证伪）

  · 条目的 `param` 必须在该模型 motion3 的曲线里出现过——否则它不驱动任何可见件，
    放进面板只会得到「拖了没反应」（用户明确要求：**无效的选项要去掉**）。
  · 排除逐帧驱动参数（眨眼/视线/呼吸/角度）：它们由运行时和鼠标控制，
    面板钉住会破坏表现。

输出 `Output/gallery_v2/costume_params.json`：
    { 模型key: [ {id, label, kind, lo, hi, def, draw, smooth, target}, ... ] }
"""
import os
import sys
import json
import glob
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

MAP_PATH = os.path.join(P.OUT, 'gallery_v2', 'ship_l2d_map.json')
META_PATH = os.path.join(P.OUT, 'gallery_v2', 'l2d_runtime_meta.json')
# 🔴 2026-11-05：**真正的「驱动证据」表**（参数 → 它驱动哪些 drawable）。
# 为什么加：旧判据用「motion3 曲线里出现过」判断「是否驱动可见件」，维度错了两层
# （曲线缺失 ≠ 不驱动；映射表才是直接证据）。详见 `build()` 里的长注释。
# ⚠️ 该表只覆盖 84/264 模型（其余模型没跑过映射探测）⇒ 缺表时回退旧曲线判据。
PARAM_DRAWABLES_PATH = os.path.join(P.OUT, 'gallery_v2', 'param_drawables.json')
DST = os.path.join(P.OUT, 'gallery_v2', 'costume_params.json')

# 逐帧驱动参数：不进换装面板（钉住会破坏眨眼/呼吸/视线跟随）
EXCLUDE_RE = (
    'eyeball', 'eyeopen', 'eyelopen', 'eyeropen', 'breath', 'angle',
    'bodyangle', 'cheek', 'brow', 'mouthform', 'eyeform', 'paramangle',
)

# 官方中文名里的占位串（实测存在），不当缺失、也不当可读标签
PLACEHOLDER_NAMES = {'=====', '====', '----', '---', '===', '=', '-', ''}


def load_display_names():
    """模型 → {参数ID: 官方中文名}。缺文件时返回空 dict（不硬失败）。"""
    if not os.path.isfile(META_PATH):
        return {}
    try:
        meta = json.load(open(META_PATH, encoding='utf-8'))
    except Exception:
        return {}
    out = {}
    for k, v in meta.items():
        pn = v.get('params') or {}
        if pn:
            out[k.lower()] = pn
    return out


def pick_label(param, cnmap):
    """优先官方中文名，其次内部 ID。占位名回落 ID。"""
    nm = (cnmap or {}).get(param)
    if nm and nm.strip() not in PLACEHOLDER_NAMES:
        return nm.strip()
    return param


def curve_params(model_key):
    """该模型 motion3 里出现过的全部参数名（= 会驱动可见件的参数）。"""
    out = set()
    mdir = os.path.join(P.OUT, 'Live2D', model_key, 'motion')
    if not os.path.isdir(mdir):
        return out
    for f in glob.glob(os.path.join(mdir, '*.motion3.json')):
        if 'bak' in os.path.basename(f):
            continue
        try:
            d = json.load(open(f, encoding='utf-8'))
        except Exception:
            continue
        for c in d.get('Curves', []):
            cid = str(c.get('Id') or '').replace('Parameters/', '')
            if cid:
                out.add(cid)
    return out


def build():
    smap = json.load(open(MAP_PATH, encoding='utf-8'))
    # 驱动证据表（缺文件时为空 dict ⇒ 所有模型都回退旧曲线判据，行为与之前一致）
    param_drawables = {}
    if os.path.isfile(PARAM_DRAWABLES_PATH):
        try:
            param_drawables = json.load(open(PARAM_DRAWABLES_PATH, encoding='utf-8')) or {}
        except Exception:
            param_drawables = {}
    disp = load_display_names()
    result = {}
    stats = {'total': 0, 'kept': 0, 'no_curve': 0, 'excluded': 0,
             'cn': 0, 'no_cn': 0, 'no_l2d': 0, 'no_driver': 0}

    # 🔴 2026-11-05：**前置条件 —— 该模型必须真的存在 Live2D 产物。**
    #
    # 为什么加（`lafei` 的教训）：
    #   `ship_l2d.json` 里 `lafei` 有 48 行配置（全 `kind=action`），
    #   其中 2 行被判定成 `circle`/`drag` ⇒ 生成了 2 条装扮参数
    #   （`Param54 → TouchDrag20`、`touch_drag21 → TouchDrag21`）。
    #   但 `lafei` 的 `ship_l2d_id = **None**`、源包 `files/AssetBundles/live2d/`
    #   里**只有 lafei_4 / lafeier_2 / lafeiii_3，没有 lafei**
    #   ⇒ **该皮肤根本没有 Live2D 资源**（是静态立绘皮肤）。
    #   ⇒ 那 2 条是**伪条目**：声明了装扮参数，但没有模型可以挂。
    #   ⇒ 后果：前端 `buildCosGeo` 用 `PARAM_DRAWABLES` 查不到该模型（无驱动件映射），
    #     热区建不出来，面板里却列出 2 个点不动的开关。
    # ⚠️ 判据用**磁盘产物存在性**（`Output/Live2D/<key>`），不用 `ship_l2d_id` ——
    #    后者是运行期字段，与我们能不能生成产物无关（产物还取决于源包是否真有 moc3）。
    l2d_root = os.path.join(P.OUT, 'Live2D')
    have_l2d = (set(d for d in os.listdir(l2d_root)
                    if os.path.isdir(os.path.join(l2d_root, d)))
                if os.path.isdir(l2d_root) else set())

    for key, rows in sorted(smap.items()):
        if key not in have_l2d:
            stats['no_l2d'] += 1
            continue      # 无 Live2D 产物 ⇒ 不产出装扮参数（避免伪条目）
        have = curve_params(key)
        cnmap = disp.get(key.lower()) or {}
        out = []
        seen = set()
        for e in rows:
            p = e.get('param')
            if not p or p in seen:
                continue
            if e['kind'] not in ('circle', 'drag'):
                continue
            stats['total'] += 1
            low = p.lower()
            if any(x in low for x in EXCLUDE_RE):
                stats['excluded'] += 1
                continue
            # ═══ 🔴 2026-11-05 全局修：「驱动证据」改用 `PARAM_DRAWABLES`，不再只看 motion3 曲线 ═══
            #
            # ## 旧判据（用错维度）
            # ```python
            # if have and p not in have:   # have = 该模型 motion3 里出现过的参数名
            #     stats['no_curve'] += 1; continue
            # ```
            # 设计意图是对的（第 23-24 行注释：「参数不驱动任何可见件，放进面板只会
            # 得到『拖了没反应』，无效的选项要去掉」）。
            # **但「motion3 曲线里没出现过」≠「不驱动可见件」。**
            #
            # ## 实测反例（本轮全库扫描）
            # ```
            #   模型              参数             motion3曲线    PARAM_DRAWABLES
            #   tianlangxing_5   touch_drag15      ✗ 不在        ✅ 驱动 1 件
            #   xingdengbao_2    touch_drag12      ✗ 不在        ✅ 驱动 26 件
            #   qisheng_2        touch_drag2       ✗ 不在        ✅ 驱动 10 件
            #   xinnong_3        touch_drag2       ✗ 不在        ✅ 驱动 17 件
            #   zhaohe_3         touch_drag1       ✗ 不在        ✅ 驱动 3 件
            # ```
            # 这 5 个模型的装扮参数（带官方中文名：`左鞋子`/`右鞋子`/`丝袜`/`眼罩`/`尾巴`）
            # **因为一条用错维度的判据被整体剔除** ⇒ 用户「点了没反应」的又一类成因。
            #
            # ## 新判据（优先用真正的驱动证据，缺映射时才回退曲线判据）
            # ```
            # ① 该模型有 `param_drawables` 映射表 ⇒ **以它为准**：
            #      映射里有该参数且非空 ⇒ 保留（这是「真的驱动可见件」的直接证据）
            #      映射里没有          ⇒ 剔除
            # ② 无 `param_drawables`（该模型没跑过映射探测）⇒ 回退旧判据（曲线里出现过）
            # ⚠️ 为什么不能只用 ②：`param_drawables` 覆盖 84/264，其余模型只能靠曲线兜底。
            # ⚠️ 为什么不能只用 ①：那 180 个无映射的模型会全部清空（见 §266 的覆盖审计）。
            pmap = param_drawables.get(key) or None
            if pmap is not None:
                if not (pmap.get(p) or []):
                    stats['no_driver'] += 1
                    continue
            else:
                if have and p not in have:
                    stats['no_curve'] += 1
                    continue
            rng = e.get('range')
            if not (isinstance(rng, list) and len(rng) == 2):
                rng = [0, 1]
            label = pick_label(p, cnmap)
            if label != p:
                stats['cn'] += 1
            else:
                stats['no_cn'] += 1
            out.append({
                'id': p,
                'label': label,
                'kind': 'switch' if e['kind'] == 'circle' else 'slider',
                'lo': rng[0],
                'hi': rng[1],
                'def': rng[0],
                'draw': e.get('draw'),
                'smooth': e.get('smooth'),
                'target': e.get('target'),
            })
            seen.add(p)
            stats['kept'] += 1
        if out:
            result[key] = out

    return result, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()

    if not os.path.isfile(MAP_PATH):
        sys.exit(f'缺 {MAP_PATH}：先跑 scripts/build_ship_l2d_map.py')

    data, stats = build()
    print('模型 %d 个 / 条目 %d' % (len(data), stats['kept']))
    print('  候选 %d → 保留 %d（排除逐帧 %d / 无曲线 %d）'
          % (stats['total'], stats['kept'], stats['excluded'], stats['no_curve']))
    print('  无 Live2D 产物而跳过 %d 个模型（避免产出伪装扮条目，如 lafei）'
          % stats['no_l2d'])
    print('  官方中文名 %d 条 / 回落内部ID %d 条' % (stats['cn'], stats['no_cn']))
    # 展示带中文名的样例（用户可直接核对用词是否与游戏一致）
    shown = 0
    for k in sorted(data):
        cn = [x for x in data[k] if x['label'] != x['id']]
        if cn and shown < 6:
            print('  %-20s %s' % (k, ', '.join('%s=%s' % (x['id'], x['label']) for x in cn[:3])[:90]))
            shown += 1

    if args.check:
        print('（--check，未写盘）')
        return 0

    os.makedirs(os.path.dirname(DST), exist_ok=True)
    with open(DST, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
    print('\n产物: %s (%.1f KB)' % (DST, os.path.getsize(DST) / 1024))
    return 0


if __name__ == '__main__':
    sys.exit(main())
