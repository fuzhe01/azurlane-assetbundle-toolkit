#!/usr/bin/env python3
"""S698 落地审核 P1 的两项收尾物：
  ① 阶段1 五个子项逐项状态
  ② change 通道三条收尾物（影响面 / KNOWN_UNIMPLEMENTED / 启动条件）
并更新 PROJECT_STATUS。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
PS = os.path.join(ROOT, 'PROJECT_STATUS.md')
TD = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')

TD_LINES = [
    '',
    '## S690-S698. 覆盖率归因修正 + 阶段1 逐项状态 + change 通道收尾（2026-11-08）',
    '',
    '### 一、覆盖率 21% 的归因（审核纠正了我一半）',
    '',
    '```',
    '我的原结论：「顶点在 15000+ 单位外、模型宽 28 单位 ⇒ 真源 Raycast 也命中不到',
    '             ⇒ 视觉/游戏都点不到」—— 这个**结论对**，审核接受',
    '',
    '但审核指出我把**两种完全不同的原因**混成了一个：',
    '```',
    '',
    '#### 1. 缺 `hitarea_order` 的模型（数据缺口，不是几何不可达）',
    '',
    '```',
    'S690 独立核实（不采信审核口述，自己跑一遍）：',
    '  hitarea_order.json 总 key = **248**',
    '  index 里 live2d 模型 = **264**',
    '  ⇒ 缺 **16 个（6.1%）**',
    '  缺失名单（我核实与审核给的 16 个**完全一致**，不一致 0）：',
    '    antu_2 / baifeng_3 / benningdun_2 / bunao_3 / chaijun_6 /',
    '    feiteliedadi_3 / **feiteliedadi_4** / feiteliekaer_4 / gangyishawa_3 /',
    '    guanghui_9 / jinluhao_3 / pulimaosi_3 / sailimiye_2 / shi_3 /',
    '    shuixinghao_2 / wuzang_4',
    '',
    '我测的 6 个模型中 **feiteliedadi_4 正是缺的那一个**',
    '⇒ 缺 order ⇒ costumeHitV 裁决退回 `_i`（数组下标），hitAt 的 `c.idx` 失去真源顺序',
    '⇒ **命中集合本身不可信** ⇒ 它的覆盖率数字没有意义',
    '```',
    '',
    '**⇒ 判据：覆盖率必须分两栏**',
    '```',
    '「有 order」248 个 ⇒ 参与覆盖率分母',
    '「缺 order」 16 个 ⇒ **不参与分母**（裁决依据本身不可信）',
    '```',
    '',
    '#### 2. `aersasi_3`（有 67 keys，数据不缺）—— 审核的"重复标记"假设被我实测否定',
    '',
    '```',
    '审核假设：67 hitarea vs moc3 只有 19 个 touch 参数 ⇒ 可能多区共用同一 drawable',
    '',
    'S691 实测（67 个区的 drawable 索引分布）：',
    '  不同 drawable 索引数        = **67**',
    '  **多区共用同一索引的组数**  = **0**',
    '  无效索引（idx<0）           = 0',
    '⇒ **"重复标记"假设不成立**，67 个区各指向不同 drawable',
    '```',
    '',
    '#### 3. 那是什么原因？—— 确认为结构性不可达（含取景排除）',
    '',
    '```',
    'S692 边界分析（wrap 1049x779, ppu=266.67, scale=0.1237, 画布 30x20.4）：',
    '  mdl.getBounds = [30, 53, 1019, 726]  ⇒ 模型自身在视口内',
    '  TouchHead    gx=-379.5  超界 379.5 px',
    '  TouchBody    gx=-112.1  超界 112.1 px',
    '  TouchSpecial gx=-387.6  超界 387.6 px',
    '⇒ 缩小到 60% 后：TouchBody 进视口，Head/Special 仍差 17.9/22.8 px',
    '',
    'S693 扫缩放系数（1.0 / 0.8 / 0.6 / 0.5 / 0.45 / 0.4 / 0.35 / 0.3 / 0.25）：',
    '  K=1.0 → 1/67 (1.5%)',
    '  K=0.8 → 3/67 (4.5%)',
    '  K=0.5 → 5/67 (7.5%)',
    '  K=0.45 ~ 0.25 → **饱和在 5/67 (7.5%)，不再上升**',
    '⇒ 剩下 62 个区**无论怎么缩小都进不了视口**',
    '⇒ 不是取景问题、不是重复标记 ⇒ **确认结构性不可达** ✅',
    '```',
    '',
    '### 二、阶段1 五个子项逐项状态（审核 P1-①：不能整体标 ⚠️）',
    '',
    '| 子项 | 状态 | 取证依据 |',
    '|---|---|---|',
    '| 1.1 A/B 二分定 `paramExec.commit` 落点 | ✅ **已完成** | `verify_core_whitelist.py` 实测 commit 写入点 = L8400（唯一），白名单外直写 0 处 |',
    '| 1.2 快照语义对齐 `RefreshParameterStore` | ⚠️ **部分** | `saveParameters`/`loadParameters` 已调用（§311 实测落点语义），但**三值语义未对齐**——paramExec 只有「每帧覆盖渲染值」 |',
    '| 1.3 真正执行 Override→Multiply→Add 叠加 | ✅ **已完成** | WF-16 第 18 步（`verify_blend_equivalence`）+ 第 19 步（初始化 Override·start_value）均通过 |',
    '| 1.4 门改读参数 target 不读 core | ⚠️ **部分** | `_delayGate`/`_delay` 存在，但产品**全程读 core 渲染值，无 target 概念** |',
    '| 1.5 `afterMotionUpdate` 捕获曲线层 | ✅ **已完成（语义已定）** | §311 实测：写 `beforeModelUpdate` ⇒ 下帧被 revert；写 `afterMotionUpdate` ⇒ 存活 |',
    '',
    '```',
    '⇒ 3 项完成 / 2 项部分',
    '⇒ **2 项部分的同一根因**：paramExec 缺「三值 + per-drag smooth」= 平滑层',
    '   ⇒ 即 change 通道缺口，已记已知缺口',
    '```',
    '',
    '### 三、change 通道三条收尾物（审核 P1-②：否则不算"结束"）',
    '',
    '#### ① 影响面（明确写进 PROJECT_STATUS）',
    '',
    '```',
    '`listener_data.change` 通道当前**不生效**（根因：`execL` 缺陷，见 §583/§584）',
    '影响行数：',
    '  42 条 type=1 + 11 条 type=2 + 7 条 type=3 = **60 行不生效**',
    '（全库 2505 行中占 2.4%；其余 2445 行走其他机制，不受影响）',
    '```',
    '',
    '#### ② spec 表标 KNOWN_UNIMPLEMENTED',
    '',
    '```',
    '80 条 `state_set` 已标 `known_unimplemented: true` + `unimpl_reason`',
    '通过率分母**排除**它们（eval_behavior_spec.py 的 KNOWN_UNIMPL* 机制）',
    '⇒ 当前真通过率 98.7%（147/149），分母只含 PASS+FAIL+ERROR',
    '```',
    '',
    '#### ③ 启动条件（三条全满足才做）',
    '',
    '```',
    '① 数据前提：`smooth` / `revert_smooth` 覆盖率 ≥90%',
    '   ⇒ **已满足**（S673 实测各 2505/2505 = 100%）',
    '   ⚠️ 真实字段名是 `revert_smooth`（不是 `smoothRevert`）；',
    '      `parameterSmoothTime` 是 Lua 变量名，**Lua 变量名 ≠ JSON 字段名**',
    '② 独立验收路径：平滑是 per-param 连续行为，WF-16 的 19 步测不到',
    '   ⇒ **未满足**',
    '③ 隔离前提：能按参数逐个启用（12 行无 action 的装扮参数语义可能与 drag 行不同）',
    '   ⇒ **未满足**',
    '⇒ ②③ 不满足 ⇒ **本轮不启动，记为已知缺口·已归档**',
    '```',
    '',
    '### 四、WF-16 时刻性判据全扫（审核 P0-③ 的结论）',
    '',
    '```',
    'S694 第一版失败：从 WORKFLOWS.md 全文抓 `xxx.py` ⇒ 抓到 **63 个**',
    '  含 CG 导出 / Spine / BGM / 语音（与 WF-16 无关）⇒ 4 处命中全在无关脚本 ⇒ **扫描无效**',
    '  根因：按"文件里出现 xxx.py"抓，而不是按"WF-16 章节内的步骤表"抓',
    '',
    'S695 修正：直接读 `wf16_regression.py` 的 STEPS 表 ⇒ 拿到**准确的 19 个脚本**：',
    '  l2d_ref_diff / l2d_coord_forensics / l2d_inspector_verify / interact_verify /',
    '  hit_verify / talk_verify / check_global_mechanisms / build_port_manifest /',
    '  verify_visible_assert / verify_stopdrag_pos / verify_truth_param /',
    '  verify_main_fallback / verify_circle_drag / verify_clear_save /',
    '  verify_heart_not_pinned / verify_core_whitelist / negctl_core_whitelist /',
    '  verify_blend_equivalence / verify_init_override',
    '',
    '结果：**作为断言条件的时刻性判据 = 0 处**',
    '  （第 15 步那条已在 S688 改成过程性判据 `存在采样点 <= 终值一半`）',
    '',
    'S696 阴性对照（否则"0 处"可能只是扫不到）：',
    '  ① 阳性样本（第15步改造前形态）       ⇒ 命中 2 处断言  ✅ 扫得到',
    '  ② 阴性样本1（过程性判据）            ⇒ 0 处          ✅ 不误报',
    '  ③ 阴性样本2（samples[0] 只用于打印）  ⇒ 0 处断言     ✅ 正确区分',
    '  ④ 真实文件（已改造）                 ⇒ 0 处断言      ✅ 已无时刻性',
    '⇒ 扫描器区分力成立 ⇒ **"0 处"结论可信**',
    '```',
    '',
    '### 五、⇒ 判据（四条，来自本轮）',
    '',
    '```',
    '① **"数据限制"类结论必须查"数据本身是否完整"**',
    '   （审核自评原话）：我看到 feiteliedadi_4 覆盖 4/68 就准备接受"几何不可达"，',
    '   是顺手查了 hitarea_order 才发现它**缺失** ⇒ 缺数据的模型给覆盖率数字没有意义',
    '   ⇒ 判据：报覆盖率前先查「裁决所依赖的元数据是否齐全」，缺的单列不参与分母',
    '',
    '② **"重复标记"这类假设必须实测 drawable 索引，不能靠参数数量推断**',
    '   审核假设 67 hitarea vs 19 touch 参数 ⇒ 疑似重复',
    '   实测：67 个区各指向**不同** drawable，共用组数 = 0 ⇒ 假设否定',
    '',
    '③ **覆盖率低要排除"取景"这一可能，才叫"结构性不可达"**',
    '   扫缩放系数 1.0→0.25，看覆盖率是否饱和：',
    '   K=0.5 到 K=0.25 都停在 5/67 ⇒ 饱和 ⇒ 才是结构性不可达',
    '   若随缩放上升 ⇒ 是取景问题，覆盖率应该用「缩放到全模型可见」测',
    '',
    '④ **扫"某类判据"必须用准确的步骤表定位脚本，不能从文档全文抓**',
    '   第一版抓到 63 个含无关脚本 ⇒ 4 处命中全在无关文件 ⇒ 无效',
    '   正确：读 `wf16_regression.py` 的 STEPS 表 ⇒ 准确的 19 个',
    '   且「0 处」类结论必须配阴性对照（阳性扫得到 / 阴性不误报）',
    '```',
    '',
]


def main():
    # ① TROUBLESHOOTING
    raw = io.open(TD, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    t = raw.replace('\r\n', '\n')
    if '## S690-S698' in t:
        print('TROUBLESHOOTING 已存在')
    else:
        t = t.rstrip('\n') + '\n' + '\n'.join(TD_LINES)
        io.open(TD, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
        print('已追加 S690-S698')

    # ② PROJECT_STATUS：把阶段1 从 ⚠️ 改成逐项表
    pt = io.open(PS, encoding='utf-8', newline='').read()
    pnl = '\r\n' if '\r\n' in pt else '\n'
    pp = pt.replace('\r\n', '\n')
    if '#### 2.10.4 阶段1 逐项状态' in pp:
        print('PROJECT_STATUS 已存在 2.10.4')
    else:
        BLOCK = '''
#### 2.10.4 阶段1 五个子项逐项状态（审核要求：不能整体标 ⚠️）

| 子项 | 状态 | 依据 |
|---|---|---|
| 1.1 A/B 二分定 `paramExec.commit` 落点 | ✅ 已完成 | commit 写入点唯一 = L8400；白名单外直写 0 处 |
| 1.2 快照语义对齐 `RefreshParameterStore` | ⚠️ 部分 | `saveParameters/loadParameters` 已调用，但**三值语义未对齐** |
| 1.3 真正执行 Override→Multiply→Add 叠加 | ✅ 已完成 | WF-16 第 18/19 步均通过 |
| 1.4 门改读参数 target 不读 core | ⚠️ 部分 | 产品**全程读 core 渲染值，无 target 概念** |
| 1.5 `afterMotionUpdate` 捕获曲线层 | ✅ 已完成（语义） | §311 实测落点语义已定 |

```
⇒ 3 项完成 / 2 项部分
⇒ 2 项部分同一根因：paramExec 缺「三值 + per-drag smooth」= 平滑层
```

#### 2.10.5 `listener_data.change` 通道：已知缺口·已归档

**① 影响面**
```
`listener_data.change` 当前**不生效**（根因 `execL` 缺陷，见 §583/§584）
42 条 type=1 + 11 条 type=2 + 7 条 type=3 = **60 行不生效**（占全库 2505 行的 2.4%）
其余 2445 行走其他机制，不受影响
```

**② spec 标记**
```
80 条 `state_set` 已标 `known_unimplemented: true` + `unimpl_reason`
通过率分母**排除**它们 ⇒ 当前真通过率 98.7%（147/149）
```

**③ 启动条件（三条全满足才做）**
```
① 数据前提：`smooth` / `revert_smooth` 覆盖率 ≥90%  ⇒ **已满足**（2505/2505 = 100%）
   ⚠️ 真实字段名 `revert_smooth`（不是 `smoothRevert`）；
      `parameterSmoothTime` 是 Lua 变量名，**Lua 变量名 ≠ JSON 字段名**
② 独立验收路径（平滑是 per-param 连续行为，WF-16 19 步测不到）  ⇒ **未满足**
③ 可按参数逐个启用（12 行无 action 的装扮参数语义可能不同）      ⇒ **未满足**
⇒ ②③ 不满足 ⇒ 本轮不启动
```

'''
        anchor = '#### 2.10.3'
        i = pp.find(anchor)
        if i < 0:
            pp = pp.rstrip('\n') + '\n' + BLOCK
        else:
            j = pp.find('\n#### ', i + 12)
            if j < 0:
                j = pp.find('\n### ', i + 12)
            if j < 0:
                j = len(pp)
            pp = pp[:j] + BLOCK + pp[j:]
        pp = re.sub(r'\*\*生成时间\*\*[：:]\s*\S+',
                    '**生成时间**：2026-11-08', pp, count=1)
        io.open(PS, 'w', encoding='utf-8', newline='').write(pp.replace('\n', pnl))
        print('已插入 2.10.4 / 2.10.5')

    n = len(io.open(PS, encoding='utf-8', errors='ignore').read()
            .replace('\r\n', '\n').split('\n'))
    print('PROJECT_STATUS 行数: %d  超限=%s' % (n, n > 400))
    return 0


if __name__ == '__main__':
    sys.exit(main())