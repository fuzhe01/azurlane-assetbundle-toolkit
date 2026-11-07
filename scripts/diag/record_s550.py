#!/usr/bin/env python3
"""S551 写入 §545-§550：规格模型归属错配（84 条）的真根因与修法。

按 AGENTS.md：脚本在 scripts/diag/ ⇒ 仓库根要上退**三级**。
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

SECTION = '''
## §545-§550. 🔴 规格模型归属错配 84 条（3.4%）—— 真根因是「真源与模板归属交叉」（2026-11-07）

### 一、怎么发现的（从一次 FAIL 追到系统性缺陷）

```
跨模型抽样 30 条/类型 → 92% → 88.8%
FAIL 里 costume_map 有 5 条，model 全部是 **ankeleiqi_3**：
  B-CMAP-003/006/009/012/015
  报「装扮表里没有 trigger=='touchdrag1/9/18/19/20' 的条目」

逐层追查：
① 查 costume_params.json：ankelejqi_3 有 **132 项**，且**含 touch_drag1**
   ⇒ 表里有，为什么 eval 说没有？
② 查 eval 读的是 `__stateTogglesInfo`（= STATE_TOGGLES），不是 costume 表
   ⇒ ankelejqi_3 的 `state_sets` 条目数 = **0**
③ 查 ship_l2d_map.json：ankelejqi_3 只有 **25 行，kind 全是 action**
   ⇒ 那 5 个 touch_drag **根本不在 map 里**
④ 查真源：row 19903222 是 `draw='TouchDrag1' param='touch_drag1'`
   `action_trigger={'circle':True,'target':1,'type':2}` ⇒ **确实是 circle**
⑤ 查该行的 `ship_skin_id` = **199041** ⇒ 模板 `painting='qiershazhi_2'`
   ⇒ **这一行属于 qiershazhi_2，不是 ankelejqi_3！**
```

### 二、机械根因（`check_row_sharing.py` 实测）

```
row 19903222 的真源 `ship_skin_id` = **199041**（qiershazhi_2）
但模板里**只有 ankelejqi_3（sid=199032）的 ship_l2d_id 含它**
⇒ **真源与模板的归属交叉**
⇒ 生成器只信模板 `ship_l2d_id` ⇒ 把该行写进 ankelejqi_3 的 spec
⇒ eval 拿 ankelejqi_3 去查表 ⇒ 必然找不到 ⇒ FAIL（看起来像产品缺陷）

全库统计：被引用 row 3920 个，其中 **129 个被 2+ 模型引用**
⇒ 这类交叉是**系统性**的，不是个例
```

### 三、影响面（`audit_spec_model_attribution.py` 全量核对）

```
spec 总条数 2494 → 逐条对比 `spec.model` vs 真源 `row.ship_skin_id → painting`：
  匹配    : 2410
  **错配  : 84（3.4%）**
  真源无此行: 0

错配的「实际模型」分布：
  lafei 31 / qiershazhi_2 24 / buleisite_2 23 / kewei_4 4 / bailong_3 2

典型：
  B-CMAP-003/006/009/012/015   spec='ankeleiqi_3'  实际='qiershazhi_2'
  B-CIRCLE-ON/OFF-001..014     同上
  B-ACTION-008..011            spec='aersasi_2'     实际='kewei_4'
```

### 四、修法（S550，一处 + 强制报出）

```python
# build() 里对 row_ids 按真源二次过滤
_dropped = []
if sid:
    _keep = []
    for _rid in row_ids:
        _rsid = (raw.get(_rid) or {}).get('ship_skin_id')
        if _rsid is None or str(_rsid) == str(sid):
            _keep.append(_rid)
        else:
            _dropped.append((_rid, str(_rsid)))
    if _dropped:
        print('  [S550] %s: 过滤掉 %d 个归属交叉的行…' % (model, len(_dropped)))
    row_ids = _keep
```

**⚠️ 必须报出被过滤数量** —— 静默丢弃无法察觉（这是本轮第 N 次「静默吞掉」教训）。

### 五、验收（决定性）

```
单模型：ankeleiqi_3 从「25 action + 5 错配 costume_map」→ **只有 25 条 action_trigger**
       （那 5 条错误的 costume_map **已消失**）

全量重建：dump_spec_multi
  built models : 137
  env gaps     : 101
  **build bugs : 0**
  total specs  : **2410**（原 2494 − 84 = 2410 ✅ 数字自洽）
  by type      : action_trigger 1577 / circle_toggle 486 / costume_map 243
                 / state_set 80 / state_set_by_zone 22 / no_param_write 2

全量归属核对：
  spec 总条数: **2410**
  匹配: **2410**   错配: **0**   ✅ **全部匹配**
```

### 六、⇒ 判据（已进技能，两条）

```
① **"规格说 X，产品没有" 必须先核对规格的模型归属**
   本轮的 5 条 FAIL 看起来像"产品装扮表缺项"，
   根因却是"spec 把别的模型的行挂错了模型名"
   ⇒ 判据：任何"表里没有某条目"的 FAIL，先做
     `spec.model vs 真源 row.ship_skin_id → painting` 的对照

② **模板表与真源表可能归属交叉，不能只信一边**
   `ship_skin_template.ship_l2d_id` 与 `ship_l2d.ship_skin_id` 不是同一套映射
   ⇒ 全库 129 个 row 被 2+ 模型引用
   ⇒ 生成 spec 时必须**二次过滤**，并**报出过滤数量**
```

'''
def main():
    target = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')
    with open(target, encoding='utf-8', newline='') as f:
        raw = f.read()
    crlf = '\r\n' in raw
    text = raw.replace('\r\n', '\n')
    if '## §545-§550' in text:
        print('已存在')
        return 0
    text = text.rstrip('\n') + '\n' + SECTION
    if crlf:
        text = text.replace('\n', '\r\n')
    with open(target, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    print('已追加 §545-§550')
    return 0


if __name__ == '__main__':
    sys.exit(main())