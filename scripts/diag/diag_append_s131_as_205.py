# -*- coding: utf-8 -*-
"""diag_append_s131_as_205.py — 把旧仓库 §131（HitAreas 真源）搬进本仓库为 §205。

为什么改编号：
  本仓库已有 `## §131. astc_encoder import ...`（另一主题）⇒ **编号撞车**。
  本仓库当前最大编号是 §204 ⇒ 新条目取 §205。

内容来源：旧仓库 `eb462bf` 的 `docs/TROUBLESHOOTING.md` 增量。
只做并入式追加（原文保留 + 补一段「移植现状」），不改任何已有条目。
"""
import io
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import paths as P  # noqa: E402  可移植化（§206）
import re
import subprocess

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TS = os.path.join(ROOT, "docs", "TROUBLESHOOTING.md")
OLD = P.ARCHIVE

NEW_SECTION = """
---

## §205. HitAreas 的根本错法：按 moc3 的 `Touch<X>` 字符串猜，而游戏用的是 CubismRaycastable 组件（2026-11-01，2026-11-04 并入本仓库）

> **溯源**：本条原为旧存档 `D:\\Azur Lane Assets` 的 §131（提交 `eb462bf`）。
> 2026-11-04 审计发现该存档另有 5 个提交从未并入本仓库，本条是其中之一。
> 并入时因**本仓库 §131 已被 `astc_encoder` 占用**，改编号为 §205（原文逐字保留）。

**现象**：用户长期反馈「Live2D 互动体验修了很久都修不好」——点某些部位没反应、点了播错动作。前 10 次提交都在调「TouchDragN → 哪个动作组」的映射（含先加后撤：`bfc45de` 加、`888d567` 撤），越改越乱。

**根因**：一直用**错的数据源**。`fix_model3.py` 按 moc3 里的 `Touch<X>` drawable 字符串猜判定区，但游戏真正用的是官方 Cubism SDK 的射线机制：

- `global-metadata.dat`（`files/il2cpp/Metadata/`，17.40 MB）里有 `Live2D.Cubism.Framework.Raycasting.CubismRaycastable / CubismRaycaster / CubismRaycastHit` 三个类；
- 判定区是**挂在 GameObject 上的 MonoBehaviour 组件**，不是 `model3.json` 的 `HitAreas` 字段；
- `live2d/abeikelongbi_3` 的 1401 个 MonoBehaviour 中 `CubismRaycastable` **恰好 3 个**，宿主 GameObject 名 = `TouchHead` / `TouchBody` / `TouchSpecial`；`aersasi_3` 有 **67 个**。

**判据（实测，非推断）**：

| 口径 | 数值 |
|---|---|
| 源包真实交互区 | 262 模型 / **4345 个** / 0 解析失败 / 0 零区模型 |
| 猜法登记 | **3417 个**，漏 **928 个（21.4%）** |
| 与真源逐条一致 | **0 / 262**（按 `HitAreas[].Id` 比对）+ 大小写错位（我们写 `touch_head`，源包是 `TouchHead`） |

漏掉的几乎全是 `TouchDrag*` —— 正是「点了没反应」的那批。

**另一个关键事实（别再往这里猜）**：`TouchDrag*` 是**物理拖拽手柄**，不是「点一下播一个动作」。源包 `Live2dChar` 组件自带 `DragRateX: 5.0 / DragRateY: 3.0 / ResponseClick: 1 / DampingTime: 0.3 / inDrag`。证据：drag 区与 drag 组**从来不成比例**——`feiteliekaer_4` 50 区 / 26 组，`shengluyisi_5` 30 区 / 1 组。所以「TouchDragN→idleN」这类编号映射**不可能对**，先加后撤那一轮就是在证伪它。

**修法**：

1. 新增 `scripts/extract_hitareas.py`：从源包读 `CubismRaycastable`（先建 MonoScript 类名索引识别，不按字段猜），落盘真源清单；
2. `fix_model3.py` **有真源时整份以真源为准**，旧猜法降级为兜底（判据可验，不静默并存）；
3. **交互区必须定序**：`TouchHead/Body/Special` 恒在前三，其余按名排序。源包枚举顺序是散的（`aersasi_3` 第一个是 `TouchDrag10`、`lafeiii_3` 是 `TouchDrag4`），不定序会让 `HitAreas[0]` 每次含义不同 —— 前端与探针都假定第一个是头部（`interact_verify` 的 headClick 断言取 `hitAreas[0]`，实测因此报 `want=touch_drag4`）；
4. 未匹配到动作组的区，`Name` 回填**区域名本身**（不编组名）：`Id` 能过 `getDrawableIndex` 即保证可点，`Name` 查不到组时 `play()` 走 try/catch → no-op，前端 `dragGroupOf` 负责轮转兜底。

**顺带修掉的两个假象**：

- `interact_verify.py` 的 `k is not defined`：JS 里 `for(...){ const k=... }` 是块级绑定，`key:k` 在块外引用 ⇒ 模型加载超时时抛错，把「加载慢」误报成「探针崩」。已改用块外可见的 `sk`。
- 拖拽区**重复登记**：前端补 `TouchDrag*` 的去重集合按 `hitAreas[].name` 小写比较，而权威清单没配到组的区 `Name` 保留了原始大小写 ⇒ `touchdrag10` 与 `TouchDrag10` 比值不等，同一 drawable 被登记两次，候选池被稀释。去重口径改为**按 drawable 索引**（同索引 = 同区域）。

**验收（旧存档口径，本仓库待重跑）**：

- 判据：`HitAreas` 与源包真源 **262/262 逐条一致**，总数 **4345/4345**；前三个区为 Head/Body/Special **262/262**；
- `interact_verify` 四项模型 **ALL PASS**（含 `headClick: want=touch_head / played=touch_head / ok=true`）；
- `l2d_coord_forensics lafeiii_3`：`identityHits` 全空，`flipHits` 由 4 条降到 **1 条**（`touch_special`）；
- `l2d_ref_diff` 对 `aersasi_2` 判 **SKIP**（参考库无此模型；按规则「全部跳过」要判失败，属环境限制不属产品）。

**遗留（下一步）**：`TouchDrag*` 现在能点但多数不播动作（真源里就是物理手柄）；要做到「拖拽时有反馈」需要接 `Live2dChar.inDrag` 语义（按住拖拽 → 驱动参数位移），而不是找动作组。

**涉及**：`scripts/extract_hitareas.py`（新）、`scripts/fix_model3.py`、`scripts/diag/interact_verify.py`、`gallery_src/index.html`。相关 §18/§26/§130、WF-16。

**2026-11-04 并入核查（本仓库）**：
- `scripts/extract_hitareas.py` 在本仓库**已存在**且今天被改过（`c38e6c7`、`a03d228`）⇒ 需逐 hunk 比对，不能整份覆盖；
- `gallery_src/index.html` 的「拖拽区去重按 drawable 索引」（旧提交 `a79d178`）**尚未并入** ⇒ 这正是用户长期反馈「判定区问题还在」的可能原因；
- 本仓库 `TouchDrag*` 相关逻辑与旧存档**可能已分叉**，移植前必须先跑 `interact_verify` 拿现状基线。
"""


def git(cwd, *args):
    r = subprocess.run(["git"] + list(args), cwd=cwd, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r.stdout


def main():
    # 1) 幂等检查
    with open(TS, encoding="utf-8") as f:
        cur = f.read()
    if "§205." in cur:
        print("!! 已存在 §205，跳过（幂等）")
        return 1

    # 2) 校验原文确实来自旧仓库
    old_text = git(OLD, "show", "eb462bf:docs/TROUBLESHOOTING.md")
    if "CubismRaycastable" not in old_text:
        print("!! 旧仓库 src 校验失败")
        return 1

    # 3) 追加（保持结尾换行）
    if not cur.endswith("\n"):
        cur += "\n"
    with open(TS, "w", encoding="utf-8", newline="\n") as f:
        f.write(cur + NEW_SECTION)

    n_before = cur.count("\n")
    with open(TS, encoding="utf-8") as f:
        after = f.read()
    n_after = after.count("\n")
    print(f"✅ 已追加 §205：{n_before} → {n_after} 行（+{n_after - n_before}）")
    print(f"   新条目含 'CubismRaycastable': {after.count('CubismRaycastable')} 次")
    print(f"   §205 出现: {after.count('§205')} 次")
    # 4) 确认没破坏 §131
    print(f"   §131 (astc_encoder) 仍在: {'astc_encoder' in after}")
    return 0


if __name__ == "__main__":
    sys.exit(main())