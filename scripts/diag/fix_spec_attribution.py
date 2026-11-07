#!/usr/bin/env python3
"""S550 修规格模型归属：生成时按真源 `ship_skin_id` 二次过滤。

## 决定性证据（S546/S549）
```
84 条（3.4%）spec 的 model 与真源行实际归属不符：
  B-CMAP-003/006/009/012/015  spec_model='ankeleiqi_3'  实际='qiershazhi_2'
  B-ACTION-008..011           spec_model='aersasi_2'     实际='kewei_4'
错配分布: lafei 31 / qiershazhi_2 24 / buleisite_2 23 / kewei_4 4 / bailong_3 2

机械根因（S549 实测）：
  row 19903222 的真源 `ship_skin_id` = **199041**（qiershazhi_2）
  但模板里**只有 ankelejqi_3（sid=199032）的 ship_l2d_id 含它**
  ⇒ **真源与模板的归属交叉**
  ⇒ 生成器只信模板 `ship_l2d_id` ⇒ 把该行写进 ankelejqi_3 的 spec
  ⇒ eval 去查 ankelejqi_3 的表 ⇒ 必然找不到 ⇒ FAIL

全库还有 **129 个 row 被 2+ 模型引用** ⇒ 这类交叉是系统性的
```

## 修法（一处 + 一条守卫）
```
在 `build()` 里，对 `row_ids` 按真源二次过滤：
    row_ids = [rid for rid in row_ids
               if str((raw.get(rid) or {}).get('ship_skin_id')) == str(sid)]
⇒ 只保留「真源说它属于本模型」的行
⇒ 既能修 84 条错配，也能防未来新增的交叉
⚠️ 但要**报出被过滤掉的数量**，否则静默丢弃无法察觉
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\build_behavior_spec.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S550' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'

    OLD = """    sid, row_ids, skin_row = skin_chain(model, tpl, None)"""
    NEW = """    sid, row_ids, skin_row = skin_chain(model, tpl, None)
    # ═══ 🔴 S550 按真源 `ship_skin_id` **二次过滤** row_ids ═══
    # ## 缺陷（S546/S549 实测）
    # ```
    # 84 条（3.4%）spec 的 model 与真源行实际归属不符：
    #   B-CMAP-003/006/009/012/015  spec_model='ankeleiqi_3'  实际='qiershazhi_2'
    #   B-ACTION-008..011           spec_model='aersasi_2'     实际='kewei_4'
    #
    # 机械根因：row 19903222 的真源 `ship_skin_id` = **199041**（qiershazhi_2）
    #   但模板里**只有 ankelejqi_3（sid=199032）的 ship_l2d_id 含它**
    #   ⇒ **真源与模板的归属交叉**
    #   ⇒ 生成器只信模板 ⇒ 把该行写进 ankelejqi_3 的 spec
    #   ⇒ eval 去查 ankelejqi_3 的表 ⇒ 必然找不到 ⇒ FAIL（看起来像产品缺陷）
    #
    # 全库还有 **129 个 row 被 2+ 模型引用** ⇒ 这类交叉是系统性的
    # ```
    # ## 修法
    # ```
    # 只保留「真源说它属于本模型 sid」的行；
    # ⚠️ 必须**报出被过滤数量**（静默丢弃无法察觉）
    # ```
    _dropped = []
    if sid:
        _keep = []
        for _rid in row_ids:
            _r = raw.get(_rid) or {}
            _rsid = _r.get('ship_skin_id')
            if _rsid is None or str(_rsid) == str(sid):
                _keep.append(_rid)
            else:
                _dropped.append((_rid, str(_rsid)))
        if _dropped:
            print('  [S550] %s: 过滤掉 %d 个归属交叉的行（保留 %d）: %s'
                  % (model, len(_dropped), len(_keep), _dropped[:4]))
        row_ids = _keep"""

    if OLD not in text.replace('\r\n', '\n'):
        print('FAIL: anchor not found')
        return 1
    text = text.replace(OLD.replace('\n', nl), NEW.replace('\n', nl), 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())