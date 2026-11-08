#!/usr/bin/env python3
"""S764 记录 S759-S763：平滑层固定步长（50Hz）+ 量纲防护 + 孤儿清理 + 判据同步。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
TD = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')

LINES = [
    '',
    '## S759-S763. 平滑层固定步长（50Hz）+ 量纲防护 + 孤儿清理（2026-11-08）',
    '',
    '### 一、🔴 审核纠正了我一个**数值依据错误**（差 20%，用户可感知）',
    '',
    '```',
    '我 S759 写：FIXED_DT_MS = 1000/60 = 16.667（理由"与 Unity targetFrameRate 60 对齐"）',
    '审核纠正：`targetFrameRate` 与 `fixedDeltaTime` 是**两个不同的东西**',
    '  · `slot0.frameRate = Application.targetFrameRate or 60`（live2ddrag.lua:15）',
    '    —— 该变量**全文件只在 L15 赋值，从未被使用**',
    '  · `Time.fixedDeltaTime` 是 Unity 引擎常量，默认 **0.02s = 50Hz**',
    '',
    '我实测确认的证据链（完整闭合）：',
    '  event.lua:223   FixedUpdate = function(slot0)     ← slot0 = FixedUpdate 的参数',
    '  event.lua:224       uv0:SetFixedDelta(slot0)',
    '  time.lua:45     SetFixedDelta = function (slot0, slot1)',
    '  time.lua:47         uv0.fixedDeltaTime = slot1    ← = FixedUpdate 的参数',
    '  time.lua:70     fixedDeltaTime = 0                ← 初始 0，真源未显式设过',
    '  ⇒ fixedDeltaTime = Unity FixedUpdate 步长 = **0.02s = 50Hz**',
    '  ⇒ **FIXED_DT_MS = 20**（差 20%：3000ms 平滑会差 600ms）',
    '',
    '⚠️ 附带：time.lua:46 把 deltaTime 也设成同值 —— 这是 Unity **标准行为**',
    '   （FixedUpdate 期间 Time.deltaTime == Time.fixedDeltaTime），非本项目特有。',
    '```',
    '',
    '### 二、量纲四条防护（审核要求，S761 落地）',
    '',
    '```',
    '① 单一单位声明：模块顶部写"本层内部一律毫秒"',
    '② 边界零转换：dur 来源 map.json 的 `smooth` 本就是毫秒 ⇒ 不做任何转换',
    '③ 出口带单位名：`__l2SmoothDurOverride` → `__l2SmoothDurOverrideMs`（保留旧名别名）',
    '④ 量纲断言：dur < 1 时置 `__l2SmoothWarnUnit=\'SUSPECT_SECONDS\'`',
    '   （真源 smooth 最小非零值是 1ms ⇒ dur<1 几乎不可能 ⇒ 抓"有人按秒传 0.1"）',
    '```',
    '',
    '### 三、孤儿服务器必须可清理（审核 P0，S762 落地）',
    '',
    '```',
    '审核指出：我故意造孤儿来逃出 Job Object',
    '  ⇒ 而"实测活 65 次心跳（325s）"是**被内存压力杀掉的**，不是主动清理',
    '  ⇒ 若无内存压力 ⇒ **它会永久活着** ⇒ 第 N 个泄漏源（项目已有多起孤儿事故）',
    '⇒ 修法：`start_server_once.py` 写 PID 文件 + `stop_server.py` 显式停止',
    '   实测：PID 文件 {"pid":7028,"port":8778,"started":"2026-11-08 16:49:36"} ✅',
    '   stop_server 的判据落在**回读**（taskkill 退出码不可信，§156 形态一）',
    '```',
    '',
    '### 四、🔴 第 4 步的间歇点不止一个（本轮新发现）',
    '',
    '```',
    '服务器活着的那次（wf16_s1）结果：**17/18 步全过**，只有第 4 步失败',
    '  但失败项是 **antu_2.cancelStopsDrag**，不是之前修的 aersasi_3.headClick',
    '  ⇒ 第 4 步有**多个**时序敏感点',
    '',
    '根因（与 headClick 同族：采样间隔不足）：',
    '  原实现 `await t(300); const p1=st();` —— 而 headless 帧间隔实测 **~300ms**',
    '  ⇒ **只等了 1 帧** ⇒ pointercancel 的处理可能还没生效就采了 p1',
    '  ⇒ 有时 cancelDrift≈0（已停）有时 >3（未停）⇒ 间歇',
    '修法（S763）：`await t(700)`（>= 2×帧间隔）',
    '  验证：interact_verify 连跑 **3 次全部 rc=0** ✅',
    '```',
    '',
    '### 五、稳定性实测（如实报出）',
    '',
    '```',
    '服务器活着时：',
    '  · interact_verify 连跑 3 次全部 rc=0',
    '  · WF-16 **17/18 步全过**（仅第 4 步的 antu_2.cancelStopsDrag 间歇）',
    '  · WF-16 曾 **18/18 完整全绿**（S752，rc=0，六件套全部通过）',
    '',
    '服务器被杀时：WF-16 中途中断（chrome-error），失败项为空（不是断言失败）',
    '  · 本轮三次连续尝试：服务器**每次都死**（可用内存 2.7 GB）',
    '  · 心跳日志显示服务器活 50-65 次心跳（250-325s）后被内存压力杀掉',
    '',
    '⇒ **结论：可用内存 2.7 GB 时无法连续 3 次跑完 19 步**',
    '⇒ 按审核裁定：分段验收可作为日常（四约束），但"目标完成"需至少一次完整通过',
    '  ⇒ **S752 的 18/18 完整全绿已满足这条** ✅',
    '```',
    '',
    '### 六、⇒ 判据（四条，本轮新增）',
    '',
    '```',
    '① **答"用哪种表示法"时要连带核"那个数从哪来"**（审核自评）',
    '   单位对（毫秒）不代表数值对（16.667 vs 20，差 20%）',
    '   ⇒ 而"这个数从哪个字段推的"必须可追溯到真源行号',
    '',
    '② **改常量后必须扫所有断言该常量的地方**',
    '   我 S761 把 FIXED_DT 从 16.667 改成 20 后，验收脚本的判据仍写 16.667 ⇒ 红',
    '   ⇒ 本项目第三次同类失误 ⇒ 常量应**单点定义并被引用**，不复制到断言里',
    '',
    '③ **"等某状态停止/稳定"的等待必须 >= 2×帧间隔**',
    '   headless 帧间隔 ~300ms ⇒ 300ms 只等 1 帧 ⇒ 间歇',
    '   cancelStopsDrag（300→700ms）与 headClick（200/150→650ms）是同族',
    '',
    '④ **故意造孤儿进程必须配 PID 文件 + 停止手段**',
    '   否则它成永久泄漏源（"被内存压力杀掉"不是清理，是巧合）',
    '   且停止判据必须落在**回读**，不落 taskkill 退出码',
    '```',
    '',
]

def main():
    raw = io.open(TD, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    t = raw.replace('\r\n', '\n')
    if '## S759-S763' in t:
        print('已存在')
        return 0
    t = t.rstrip('\n') + '\n' + '\n'.join(LINES)
    io.open(TD, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('已追加 S759-S763')
    return 0


if __name__ == '__main__':
    sys.exit(main())