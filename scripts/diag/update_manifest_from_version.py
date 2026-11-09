#!/usr/bin/env python3
"""S858 只更新 MANIFEST 台账，**不重新生成数据文件**。

## 为什么不能直接跑 publish_azdata_local.py（审核报告 4 的建议，但本机做不到）
```
publish_azdata_local.py 的源目录是 `.diag/sharecfg_re/cfg_json_scalar`
实测：**该目录已不存在**（.diag 曾被清到 0.02 GB）
⇒ 直接跑它会 FileNotFoundError
⇒ 更危险的是：若源只残留一部分，它会用不完整数据**覆盖** inputs/azdata 的权威表
```

## 真实情况（审核已查明，我复核确认）
```
inputs/azdata/azdata_version.json   ← **已经是当前实际数据的正确台账**
  game_resources_version: 9.7.416
  generated_at: 2026-11-02
  files: 3 条，bytes/sha256/records 与磁盘实际一致
inputs/azdata/MANIFEST.json         ← **滞后一个版本**
  provenance.game_resources_version: 9.7.395
  generated_at: 2026-10-23
  files: 3 条，bytes 与磁盘不一致（这就是 check_inputs 报 DRIFT 的原因）

⇒ 数据没坏，是**MANIFEST 没跟着 azdata_version 更新**
```

## 本脚本做什么
```
① 读 azdata_version.json 的 files（当前实际 sha256/bytes/records）
② 就地更新 MANIFEST.json 的 files 与 provenance（版本号/日期取自 azdata_version）
③ **不碰任何数据文件**（不读 sharecfg_re，不重写 azdata_*.json）
④ 写盘前备份 MANIFEST，写盘后回读校验
```

## 判据
```
· 写后 MANIFEST.files 的 bytes/sha256 与磁盘实际逐条相等
· provenance.game_resources_version == azdata_version.game_resources_version
· 数据文件 mtime 不变（证明没被重写）
```

用法：py -3 scripts/diag/update_manifest_from_version.py [--apply]
"""
import hashlib
import json
import os
import shutil
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.stdout.reconfigure(encoding='utf-8')

AZ = os.path.join(_ROOT, 'inputs', 'azdata')
VER = os.path.join(AZ, 'azdata_version.json')
MF = os.path.join(AZ, 'MANIFEST.json')


def sha_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    apply_ = '--apply' in sys.argv
    ver = json.load(open(VER, encoding='utf-8'))
    mf = json.load(open(MF, encoding='utf-8'))

    print('=' * 84)
    print('azdata MANIFEST 台账同步（只改台账，不改数据）')
    print('=' * 84)
    print('azdata_version: %s / %s' % (ver.get('game_resources_version'),
                                       ver.get('generated_at')))
    print('MANIFEST 现值: %s / %s'
          % ((mf.get('provenance') or {}).get('game_resources_version'),
             (mf.get('provenance') or {}).get('local_landed_at')))

    # 用磁盘实际值重建 files（azdata_version 的 sha 应与磁盘一致，但仍以磁盘为准）
    disk_mtime = {}
    new_files = []
    print('\n逐文件核对（磁盘实际 vs azdata_version vs MANIFEST）：')
    old_by_path = {f.get('path'): f for f in (mf.get('files') or [])}
    ver_by_path = {f.get('path'): f for f in (ver.get('files') or [])}
    for name in sorted(set(list(old_by_path) + list(ver_by_path))):
        p = os.path.join(AZ, name)
        if not os.path.isfile(p):
            print('  ✗ %-40s 文件缺失' % name)
            continue
        b = os.path.getsize(p)
        s = sha_file(p)
        disk_mtime[name] = os.path.getmtime(p)
        ov = (old_by_path.get(name) or {})
        vv = (ver_by_path.get(name) or {})
        mark_v = '✅' if vv.get('sha256') == s else '⚠️'
        mark_o = '✅' if ov.get('sha256') == s else '❌'
        print('  %-40s %9dB  ver=%s man=%s' % (name, b, mark_v, mark_o))
        new_files.append({'path': name, 'bytes': b, 'sha256': s,
                          'records': (vv.get('records') or ov.get('records'))})

    mf['files'] = new_files
    prov = mf.get('provenance') or {}
    prov['game_resources_version'] = ver.get('game_resources_version')
    prov['local_landed_at'] = ver.get('generated_at')
    prov['regenerate_via'] = ver.get('source') or prov.get('regenerate_via')
    prov['note'] = (str(prov.get('note') or '')[:200] +
                    ' ｜ 2026-11-09 S858：MANIFEST 由 azdata_version.json 同步（只更新台账，'
                    '未重新生成数据；sharecfg_re 源目录已不存在）')[:600]
    mf['provenance'] = prov

    if not apply_:
        print('\n（dry-run，未写盘；加 --apply 生效）')
        return 0

    bak = MF + '.bak_s858'
    shutil.copy2(MF, bak)
    print('\n备份: %s' % os.path.basename(bak))
    json.dump(mf, open(MF, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    # 回读校验
    chk = json.load(open(MF, encoding='utf-8'))
    ok_files = all(
        os.path.getsize(os.path.join(AZ, f['path'])) == f['bytes']
        and sha_file(os.path.join(AZ, f['path'])) == f['sha256']
        for f in chk['files'])
    ok_ver = ((chk.get('provenance') or {}).get('game_resources_version')
              == ver.get('game_resources_version'))
    # 数据文件 mtime 必须没变
    ok_mtime = all(abs(os.path.getmtime(os.path.join(AZ, n)) - t) < 1e-6
                   for n, t in disk_mtime.items())
    print('回读: files 逐条匹配=%s 版本对齐=%s 数据文件未重写=%s'
          % (ok_files, ok_ver, ok_mtime))
    return 0 if (ok_files and ok_ver and ok_mtime) else 3


if __name__ == '__main__':
    sys.exit(main())
