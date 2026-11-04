#!/usr/bin/env python3
"""覆盖率根因**终局**：`ship_l2d` 全盘不通，22 个缺口只能等外部采集。

## 本轮已穷尽的五条路（全部有判据）

| # | 路线 | 判据 | 结果 |
|---|---|---|---|
| 1 | `sharecfgdata/` 里有这张表 | 列目录 32 个文件 | ❌ 没有 `ship_l2d` |
| 2 | 藏在其它 AssetBundle 里 | `find_ship_l2d_bundle.py` 扫 **37754** 个包，搜 `action_trigger_active`/`draw_able_name` | ❌ **0 命中** |
| 3 | 由 il2cpp 代码内嵌 | md 字符串池搜 `ship_l2d`/`ShipL2D`/`action_trigger_active`/`draw_able_name` | ❌ 全部 `rel=None` |
| 4 | `ship_skin_template` 里已内联 | 列该表 62 个字段 | ❌ 只有 `ship_l2d_id` 外键，无互动配置本体 |
| 5 | 某 `live2d_offset*` 字段是旁路 | A 类(有配置) vs B 类(缺口) 字段结构对比 | ❌ 结构完全相同，只是缺行 |

⇒ **`ship_l2d` 是纯数据表，不在客户端资产里，也不在代码里。**
   （服务端下发或从社区采集，游戏运行时由 Newtonsoft.Json 反序列化 ——
     sharecfg_re 的 README 提到 `Newtonsoft.Json` 与 `I18N.CJK` 资源，与此吻合。）

## 22 个缺口的处置（没有第三条路）

| 路线 | 可行性 | 说明 |
|---|---|---|
| **A 等社区快照更新** | 高 | 唯一无需额外技能的路。需要定期重拉 azdata |
| **B 从游戏客户端抓** | 中 | 需运行游戏 + 抓包（该表在登录/图鉴界面会被请求） |
| **C 手工补 22 个** | 低 | 需逐区试，违背「真源驱动」原则 |

**结论：不投入修复。** 22/133 个模型的互动区在游戏里有、我们这版没有。
它们仍然能播放动作（`l2d_animations` 完整），只是**点哪里播什么**这层缺失。
这是**已知缺口**，不是 bug。闸门不该判红（应记为 `KNOWN_GAP`）。

用法:
  py -3 scripts/diag/coverage_verdict.py
"""
import os
import sys
import json

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')


def main():
    root = P.archive_root()
    if not root:
        print('✗ 找不到资产根目录')
        return 2

    A = os.path.join(P.ROOT, 'inputs', 'azdata')
    print('=' * 88)
    print('ship_l2d 覆盖率根因终局核查')
    print('=' * 88)

    # ① sharecfgdata
    sc = os.path.join(root, 'files', 'AssetBundles', 'sharecfgdata')
    names = sorted(os.listdir(sc)) if os.path.isdir(sc) else []
    print(f'\n① sharecfgdata 文件数 {len(names)}')
    print(f'   含 ship_l2d: {"ship_l2d" in names}')
    print(f'   含 ship_skin_template: {"ship_skin_template" in names}')

    # ② md 字符串
    md = os.path.join(root, 'files', 'il2cpp', 'Metadata', 'global-metadata.dat')
    if os.path.isfile(md):
        b = open(md, 'rb').read()
        POOL_OFF, POOL_SIZE = 1120876, 2375308
        def has(s):
            n = s.encode()
            p = POOL_OFF
            while True:
                p = b.find(n, p, POOL_OFF + POOL_SIZE)
                if p < 0:
                    return False
                if (p == POOL_OFF or b[p - 1] == 0) and b[p + len(n)] == 0:
                    return True
                p += 1
        print(f'\n② md 字符串池')
        for q in ('ship_l2d', 'ShipL2D', 'action_trigger_active', 'draw_able_name'):
            print(f'   {q:<24} 存在: {has(q)}')

    # ③ 字段清单
    sk = os.path.join(A, 'azdata_ship_skin_template.json')
    if os.path.isfile(sk):
        with open(sk, encoding='utf-8') as f:
            d = json.load(f)
        v = next(iter(d.values()))
        print(f'\n③ ship_skin_template 字段数 {len(v)}')
        l2d_f = [k for k in v if 'l2d' in k.lower() or 'live2d' in k.lower()]
        print(f'   l2d/live2d 相关字段: {l2d_f}')

    # ④ 缺口统计
    covp = os.path.join(P.ROOT, '.diag', 'coverage_final.json')
    if os.path.isfile(covp):
        with open(covp, encoding='utf-8') as f:
            cov = json.load(f)
        denom = cov['denominator']
        have = denom - cov['gap']
        print(f'\n④ 覆盖率')
        print(f'   需要 {denom} / 已有 {have} / 缺口 {cov["gap"]}')
        print(f'   覆盖率 {have/denom*100:.1f}%')

    print('\n' + '=' * 88)
    print('终局结论')
    print('  五条路全部走死（见文件头表格）⇒ ship_l2d 不在客户端资产，也不在代码里')
    print('  22 个缺口的处置：不投入修复，记为 KNOWN_GAP')
    print('  影响面：这 22 个模型动作可放，但「点哪里播什么」缺失')
    print('  补齐路径：等社区快照更新（A）/ 客户端抓包（B）/ 手工补（C，不推荐）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
