#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_char_bundle.py — 探查 char/ 目录里双形态骨架 bundle 的真实结构

## 为什么
SIREN 的 pull_bundles.js 只认 spinepainting/ 目录（`spinepainting/<name>` +
`<name>_res`），但本地双形态的骨架数据在 `char/` 里：
```
char/suweiaitongmeng_3  (0.3 MB)
  MonoBehaviour  suweiaitongmeng_3_Atlas
  TextAsset      suweiaitongmeng_3.atlas
  MonoBehaviour  suweiaitongmeng_3_SkeletonData
  TextAsset      suweiaitongmeng_3.skel
```
本脚本先**只读**，把每个对象的真实字节/typetree 打出来，确认：
  ① .skel 的原始字节能否直接取到（TextAsset 的 m_Script vs info.object.data）
  ② Atlas 的材质引用指向哪个 Texture2D（贴图可能在别处）
  ③ SkeletonData 的 typetree 里有哪些字段（scale / animation 列表）

## 用法
  py -3 scripts/diag/probe_char_bundle.py char/suweiaitongmeng_3
  py -3 scripts/diag/probe_char_bundle.py char/suweiaitongmeng_3 --dump
"""
import argparse
import os
import sys

import UnityPy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
UnityPy.config.FALLBACK_UNITY_VERSION = '2021.3.20f1'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('bundle', help='相对仓库根的 bundle 路径，如 char/suweiaitongmeng_3')
    ap.add_argument('--dump', action='store_true', help='把 .skel/.atlas 落盘到 .diag/char_dump/')
    args = ap.parse_args()

    p = args.bundle if os.path.isabs(args.bundle) else os.path.join(ROOT, args.bundle)
    if not os.path.isfile(p):
        print('找不到:', p)
        return 1
    print('bundle:', p, '(%.2f MB)' % (os.path.getsize(p) / 1048576))

    env = UnityPy.load(p)
    print()
    print('=== 对象清单 ===')
    rows = []
    for o in env.objects:
        info = {'type': o.type.name, 'pid': o.path_id, 'size': o.byte_size}
        try:
            d = o.read()
            info['name'] = getattr(d, 'm_Name', None) or getattr(d, 'name', None)
        except Exception as e:
            info['name'] = '<read err: %s>' % str(e)[:30]
        rows.append(info)
        print('  %-16s pid=%-22s %8d B  %s' % (
            info['type'], str(info['pid']), info['size'], info['name']))

    print()
    print('=== TextAsset 原始字节 ===')
    dumpdir = os.path.join(ROOT, '.diag', 'char_dump')
    for o in env.objects:
        if o.type.name != 'TextAsset':
            continue
        d = o.read()
        name = getattr(d, 'm_Name', '?')
        # 关键：取原始字节（不经 typetree 的 UTF-8 解码）
        raw = None
        try:
            raw = o.get_raw_data() if hasattr(o, 'get_raw_data') else None
        except Exception:
            pass
        script = getattr(d, 'm_Script', None)
        n_script = len(script) if script is not None else -1
        print('  %-30s m_Script=%d B  raw=%s' % (
            name, n_script,
            ('%d B' % len(raw)) if raw is not None else 'n/a'))
        if raw and args.dump:
            os.makedirs(dumpdir, exist_ok=True)
            out = os.path.join(dumpdir, name)
            with open(out, 'wb') as f:
                f.write(raw)
            print('    → 落盘', out)

    print()
    print('=== MonoBehaviour typetree 字段 ===')
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            tree = o.read_typetree()
        except Exception as e:
            print('  pid=%s 读失败: %s' % (o.path_id, str(e)[:60]))
            continue
        name = tree.get('m_Name') or tree.get('m_ClassName') or '?'
        keys = [k for k in tree.keys() if not k.startswith('m_') or k in
                ('m_Name', 'm_ClassName')]
        print('  pid=%-22s %-32s' % (str(o.path_id), str(name)[:32]))
        for k in sorted(tree.keys()):
            v = tree[k]
            if isinstance(v, (str, int, float, bool)) or v is None:
                sv = str(v)
                if len(sv) > 60:
                    sv = sv[:57] + '...'
                print('      %-28s %s' % (k, sv))
            elif isinstance(v, dict):
                sub = list(v.keys())[:6]
                print('      %-28s dict{%s}' % (k, ','.join(str(x) for x in sub)))
            elif isinstance(v, list):
                print('      %-28s list[%d]' % (k, len(v)))

    print()
    print('=== Texture2D ===')
    for o in env.objects:
        if o.type.name != 'Texture2D':
            continue
        d = o.read()
        print('  %-30s %dx%d  fmt=%s' % (
            getattr(d, 'm_Name', '?'),
            getattr(d, 'm_Width', 0), getattr(d, 'm_Height', 0),
            getattr(d, 'm_TextureFormat', '?')))
    return 0


if __name__ == '__main__':
    sys.exit(main())
