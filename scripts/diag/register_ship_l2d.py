#!/usr/bin/env python3
"""把 `ship_l2d.json` 登记进 `inputs/azdata/MANIFEST.json`（幂等）。

## 为什么需要（审核报告 8）
```
MANIFEST.files 只有 3 个：azdata_ship_skin_template / ship_data_statistics / ship_data_template
ship_l2d.json（3.1 MB）**两个台账里都没有**
⇒ check_inputs.py 只遍历 m['files'] ⇒ 这张表坏了/旧了/被换了，闸门永远绿
⇒ 2026-11-09 实测：它是从社区仓库复制来的旧快照（2506 行），
  而 skin 表是本机设备现解（2887 行）⇒ 缺 1427 条引用（35%）⇒ 149 个模型 map 为空
```
这是「判据覆盖不到载荷」的第二种形态：**基线本身没被登记**。

## 行为
```
· 若 MANIFEST 里没有 ship_l2d.json ⇒ 追加（含 bytes / sha256 / records / role / source）
· 若已有 ⇒ 更新为当前值（幂等）
· 同时把 ship_l2d.json 的**来源**写清：本机从 AzurLaneLuaScripts CN sharecfg 的
  ship_l2d.lua 导出（脚本 scripts/diag/export_ship_l2d_from_lua.py），
  并记录「skin 引用覆盖率」这一派生指标供 check_inputs 反向判据使用
```
"""
import hashlib
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.stdout.reconfigure(encoding='utf-8')

AZ = os.path.join(_ROOT, 'inputs', 'azdata')
MF = os.path.join(AZ, 'MANIFEST.json')
TGT = os.path.join(AZ, 'ship_l2d.json')
SKIN = os.path.join(AZ, 'azdata_ship_skin_template.json')


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()


def main():
    if not os.path.isfile(TGT):
        print('✗ 缺 %s' % TGT)
        return 2
    d = json.load(open(TGT, encoding='utf-8'))
    blob = open(TGT, 'rb').read()

    # 派生指标：skin 引用覆盖率（供 check_inputs 反向判据）
    cov = None
    if os.path.isfile(SKIN):
        s = json.load(open(SKIN, encoding='utf-8'))
        refs = [str(i) for v in s.values() if isinstance(v, dict)
                for i in (v.get('ship_l2d_id') or [])]
        uniq = set(refs)
        have = set(str(k) for k in d)
        cov = {'skin_ref_total': len(refs),
               'skin_ref_unique': len(uniq),
               'covered': len(uniq & have),
               'missing': sorted(uniq - have)}

    entry = {
        'path': 'ship_l2d.json',
        'bytes': len(blob),
        'sha256': sha256(TGT),
        'records': len(d),
        'role': '判定区/参数型的权威配置行：区名、绑定参数、动作触发、listener_data',
        'consumers': ['scripts/build_ship_l2d_map.py', 'scripts/diag/c1_hitarea_classify.py'],
        'source': ('D:/AzurLaneLuaScripts/CN/sharecfg/ship_l2d.lua（CN 9.7.429）'
                   ' 经 scripts/diag/export_ship_l2d_from_lua.py 导出'),
        'source_note': ('⚠️ 旧版曾是 D:/AzurLaneData/CN/ShareCfg/ship_l2d.json 的副本'
                        '（社区快照 2506 行），与 skin 表版本错配，2026-11-09 S908 已替换'),
    }
    if cov is not None:
        entry['skin_ref_coverage'] = {
            'total': cov['skin_ref_total'],
            'unique': cov['skin_ref_unique'],
            'covered': cov['covered'],
            'missing_n': len(cov['missing']),
            'missing_sample': cov['missing'][:12],
        }

    mf = json.load(open(MF, encoding='utf-8'))
    files = mf.get('files') or []
    found = False
    for i, f in enumerate(files):
        if f.get('path') == 'ship_l2d.json':
            files[i] = entry
            found = True
            break
    if not found:
        files.append(entry)
    mf['files'] = files

    json.dump(mf, open(MF, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('%s ship_l2d.json 到 MANIFEST' % ('更新' if found else '新增'))
    print('  bytes   : %d' % entry['bytes'])
    print('  sha256  : %s' % entry['sha256'][:16])
    print('  records : %d' % entry['records'])
    if cov is not None:
        print('  skin 引用覆盖: %d/%d（缺 %d）'
              % (cov['covered'], cov['skin_ref_unique'], len(cov['missing'])))
    return 0


if __name__ == '__main__':
    sys.exit(main())