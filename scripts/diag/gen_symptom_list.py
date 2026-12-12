#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_symptom_list.py — 生成「症状清单」：每条 = 现象 + 真源行号 + 判据 + 状态

## 目的（V17-b P1-b）
之前的问题（符纸、TV 换台、ougen_8、判定区无效…）每次都要从零取证，
因为**没有一张表**说明「哪些行为有权威依据、我们实现了没有、判据是什么」。

本清单把每条拆成四栏，**每栏都可复算**：
```
现象        用户能看见的表现
真源        文件:行号（Lua）或 RVA（C#）
判据        能自动判真假的检查（含阴性对照）
状态        ✅已实现并验过 / ⚠️已实现未验 / 🔴缺实现 / ❓待取证
```

## 数据来源（都是本项目已核实的，不新造）
- Lua 真源：D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua 等
- C# 真相：.diag/il2cpp/dump/ + scripts/diag/disasm_il2cpp.py
- 规格文档：docs/CS_BEHAVIOR_SPEC.md
- 历史取证：docs/TROUBLESHOOTING.md

## 用法
```
py -3 scripts/diag/gen_symptom_list.py            # 预览（打印表）
py -3 scripts/diag/gen_symptom_list.py --md       # 输出 Markdown 到 stdout
py -3 scripts/diag/gen_symptom_list.py --check    # 跑可自动化的判据（只跑有脚本的）
```
"""
import os
import subprocess
import time
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(_HERE))

# ── 清单本体 ────────────────────────────────────────────────────────────
# 字段：id / 现象 / 真源 / 判据（可自动跑的填 verify 脚本名） / 状态 / 备注
ITEMS = [
    dict(id='S01', area='符纸',
         symptom='第三张符纸在 touch_drag8 播完后被自动去掉（游戏里保留）',
         src='live2ddrag.lua:1417-1420（focus==1 且正在播同一动作 ⇒ 允许重播）\n'
             'C# Live2dChar.GetDragPart @0x3B83482（raycast→FindIndex→max(idx+1)）',
         check='scripts/diag/verify_talisman_retrigger.py',
         status='✅ 已修+已验（2026-12-12，用户目视确认）',
         note='两层障碍：库 MotionState.reserve 硬拒同组同 index；clickArmed 的 down 分支不置标记'),

    dict(id='S02', area='符纸',
         symptom='三张符纸的出现顺序/位置不对（第 2、3 张不在画布内）',
         src='真源「逐层出现」：点 6 → 7 移入画布；点 7 → 8 移入画布',
         check='scripts/diag/verify_talisman_persist.py',
         status='✅ 已验（8s 后 p162=p163=p164=1；阴性 endValues 改 0 ⇒ 全 0）',
         note='探针要点：每步都要重新定位当前可见的那张，不能复用首次坐标'),

    dict(id='S03', area='look 跟随',
         symptom='鼠标在模型上移动时，身体/视线参数被推出游戏量程'
                 '（ParamAngleX 24.03 vs [-20,20]、ParamEyeBallX 0.80 vs [-0.1,0.1]）',
         src='我们：index.html:9550-9588 look ticker，v = eyeT.x * factor（30/10/1），\n'
             '     量程用默认 [-f,f]（__l2LookRange），**不是**游戏量程\n'
             '真源：live2ddrag.lua:907-925 fixParameterTargetValue（按**行 range** 钳）\n'
             '     + C# FixedReactRange @0x3B83D97（按**皮肤级 paraRanges** 钳）——两套并存',
         check='scripts/diag/probe_para_range_effect.py（取证探针，非 PASS/FAIL 判据）',
         status='🔴 缺实现（钳制用了默认量程，非游戏量程）',
         note='归因经审核更正：越界来自 **look 通道**（eyeT.x=0.8009 ⇒ 24.03=0.8009×30），'
              '**不是** react_pos（抽样模型 react_pos 行数=0）'),

    dict(id='S04', area='look 跟随 + 量程',
         symptom='同一根因的第二段：游戏量程数据整条链没有（产物里 l2d_para_range 0 条）',
         src='C# FixedReactRange @0x3B83D97：react 激活 ⇒ 参数钳进 [min,max]\n'
             '数据源：live2dpainting.lua:170-173 SetParaRange（**type=="table" 才生效**）\n'
             '有效量程：inputs/azdata/azdata_ship_skin_template.json 的 94 个字典（258 参数条目）',
         check='scripts/diag/probe_para_range_effect.py',
         status='🔴 缺实现（钳制缺 + 量程数据缺）',
         note='另一份 ship_skin_template.json 的 95 个非空值是**字符串**形态，真源会全跳过；'
              '生成器 scripts/build_para_range.py 已写好（待 --apply）'),

    dict(id='S05', area='react',
         symptom='「哪些动作会触发 react」没有门控（我们按 reactX/reactY 直接驱动）',
         src='C# SetAction @0x3B83014：react = reactMotions[action]（字段 0x40/0x48）\n'
             'Lua live2d.lua:664 SetReactMotions(idleActions)\n'
             '真源 reactPos 每帧来源：live2ddrag.lua:778-800 updateReactValue ← stepParameter(:608)\n'
             '     → updateStepData(:625) ← live2d.lua:429 liveCom.reactPos',
         check=None,
         status='🔴 缺实现',
         note='reactMotions 是 Dictionary<int,bool>；idleActions 的确切来源待定'),

    dict(id='S06', area='参数写入',
         symptom='多来源叠加同一参数时行为可能与游戏不同（relation 与 state 同时写）',
         src='C# AddParameterValue @0x3B83F87 / removeParameterValue @0x3B840D8 /\n'
             'ChangeParameterData @0x3B84192（三者共用 _CustomParameterDic，字段 0xB0）\n'
             'Lua live2d.lua:506/512 每个拖动行初始化都 Add 一次',
         check=None,
         status='🔴 缺实现（我们的 paramExec 只有「值+优先级」，无 blendMode 维度）',
         note='CustomsParameterData = {float value; blendMode}；'
              'Lua mode→blendMode：1→Override、2→Additive（Multiply 永不生效）'),

    dict(id='S07', area='拖动',
         symptom='播放中重播同一动作不生效（库硬拒）',
         src='库 pixi-live2d-display MotionState.reserve：'
             'if(group===currentGroup && index===currentIndex) return false',
         check='scripts/diag/verify_talisman_retrigger.py',
         status='✅ 已修+已验（play() 走 _startMotion 直调绕过 reserve）',
         note='真源 clickTriggerTime = now+0.1 允许 0.1s 后重播；'
              '与 S01 同一脚本（S01 验的是符纸语义，此条验的是重播机制本身）'),

    dict(id='S08', area='拖动',
         symptom='拖动参数是否写进 core（:707 是死代码还是丢寄存器）',
         src='live2ddrag.lua:693 slot1=nil / :706 if slot1 then / :707 setTargetValue\n'
             ':699 offsetDragX = offsetDragTargetX + dx/offsetX',
         check='scripts/diag/probe_707_drag_writes_param.py',
         status='✅ 已定案=丢寄存器（线性递增 0→0.2594→…→4.3172；阴性 offset 改 0 全 0）',
         note='unknown(:707) 已关闭'),

    dict(id='S09', area='拖动',
         symptom='拖动行主参数是否随拖动距离线性变化（松手吸附是否正确）',
         src='C# 侧无对应；真源 live2ddrag.lua:309-363 updatePartsParameter\n'
             ':330 slot2==uv0 ⇒ 最近档；:335 ==uv1 ⇒ 向下；:340 ==uv2 ⇒ 向上',
         check='scripts/diag/l2d_parts_snap_verify.py（当前报「无 TouchDrag10 几何」⇒ 未能验证）',
         status='⚠️ 已实现未验（页面 :19883 L3 松手吸附，但验证脚本跑不起来）',
         note='parts_data.type 实测全库 110 行 None + 1 行 type=2（该行 param=None ⇒ 影响 0）'),

    dict(id='S10', area='判定区',
         symptom='同一位置多个 drawable 时，游戏取序号最大的那个，我们取第一个',
         src='C# GetDragPart @0x3B83482：max(FindIndex(DragParts,name)+1)',
         check=None,
         status='⚠️ 差异存在，影响面待评估（几何重叠场景）',
         note='符纸三张实测等价（贴第三张后命中 TouchDrag8）'),

    dict(id='S11', area='动作',
         symptom='每帧驱动的参数写入语义（是否硬覆盖）',
         src='C# LateUpdate @0x3B83A81：SetParameterValue(param,val,Override,weight=1.0f)\n'
             'Override 公式：new = value*weight + current*(1-weight)',
         check=None,
         status='✅ 等价（weight=1.0 ⇒ 纯覆盖，与我们直接写 core 一致）',
         note='常量 1.0f @0x12DCC98 实测'),

    dict(id='S13', area='诊断能力',
         symptom='参数被谁写坏了 / 复位不干净 —— 只能靠逐个探针手工比对，没有归属能力',
         src='SIREN `scripts/tests/probe/diff.mjs` 的四类归属：\n'
             'idle 常量曲线 / 机器 parameterName / relation / 物理引擎层',
         check='scripts/diag/param_diff.py',
         status='✅ 已落地（snapshot/diff 两子命令；实测 aerbien_3 取到 73 参数、差分 4 个均标出写入者）',
         note='未移植 reset/pose 两个子命令（需页面对等机制与 moc3 顶点计算）'),

    dict(id='S12', area='D33',
         symptom='播动作时是否强制结束拖动',
         src='live2ddrag.lua:543-549 isApplyStopDrag（唯一条件：type==DRAG_MOVE_DOWN_UP ⇒ false）\n'
             ':425-426 调用',
         check='scripts/diag/verify_d33_positive.py',
         status='✅ 已关闭（阳性 PASS；出口可达 + 幂等已证）',
         note='与 l2d_ignore_drag 无关（后者是 CheckStopDrag 的前置）'),
]

STATUS_ICON = {'✅': '✅', '⚠️': '⚠️', '🔴': '🔴', '❓': '❓'}


def render_md():
    out = []
    out.append('# 症状清单（V17-b P1-b）')
    out.append('')
    out.append('> 每条 = **现象 + 真源行号 + 可自动跑的判据 + 状态**。四栏都可复算。')
    out.append('> 生成器：`scripts/diag/gen_symptom_list.py`（数据在脚本内的 `ITEMS`）。')
    out.append('')
    out.append('| ID | 领域 | 现象 | 真源 | 判据 | 状态 |')
    out.append('|---|---|---|---|---|---|')
    for it in ITEMS:
        src = it['src'].replace('\n', '<br>')
        chk = ('`%s`' % it['check']) if it['check'] else '—（暂无自动判据）'
        out.append('| %s | %s | %s | %s | %s | %s |' % (
            it['id'], it['area'], it['symptom'], src, chk, it['status']))
    out.append('')
    out.append('## 备注')
    out.append('')
    for it in ITEMS:
        if it.get('note'):
            out.append('- **%s**（%s）：%s' % (it['id'], it['area'], it['note']))
    out.append('')
    out.append('## 统计')
    out.append('')
    from collections import Counter
    c = Counter(it['status'][0] for it in ITEMS)
    out.append('- ✅ 已修/已验：%d 条' % c.get('✅', 0))
    out.append('- ⚠️ 已实现未验 / 差异存在：%d 条' % c.get('⚠️', 0))
    out.append('- 🔴 缺实现：%d 条' % c.get('🔴', 0))
    out.append('')
    return '\n'.join(out)


def run_checks():
    """跑有自动判据的条目（只跑状态为 ✅ 的，避免把取证探针当判据）。

    ⚠️ 每个判据之间**必须隔离**：探针会起 headless Edge，前一个残留会影响后一个
    （实测 `verify_d33_positive.py` 单独跑 PASS、在 `--check` 批量跑时 FAIL）。
    ⇒ 每个判据跑前清残留 + 跑后清残留。
    """
    import subprocess as sp
    kill = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
            "Where-Object { $_.CommandLine -match 'azdiag' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")
    print('=== 自动判据（逐条隔离）===')
    for it in ITEMS:
        if not it['check'] or not it['status'].startswith('✅'):
            continue
        p = os.path.join(ROOT, it['check'])
        if not os.path.isfile(p):
            print('  %-4s 脚本不存在: %s' % (it['id'], it['check']))
            continue
        sp.run(['powershell', '-NoProfile', '-Command', kill],
               capture_output=True, text=True, timeout=30)
        time.sleep(3)
        r = sp.run([sys.executable, p], capture_output=True, text=True,
                   encoding='utf-8', errors='replace', cwd=ROOT)
        last = [x for x in (r.stdout or '').split('\n') if x.strip()][-1:] or ['(无输出)']
        print('  %-4s exit=%d  %s' % (it['id'], r.returncode, last[0][:100]))
    sp.run(['powershell', '-NoProfile', '-Command', kill],
           capture_output=True, text=True, timeout=30)


def main():
    if '--md' in sys.argv:
        print(render_md())
    elif '--check' in sys.argv:
        run_checks()
    else:
        for it in ITEMS:
            print('[%s] %-4s %-8s %s' % (it['status'][0], it['id'], it['area'], it['symptomom'] if False else it['symptom']))
            print('        真源: %s' % it['src'].replace('\n', ' | '))
            print('        判据: %s' % (it['check'] or '—'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
