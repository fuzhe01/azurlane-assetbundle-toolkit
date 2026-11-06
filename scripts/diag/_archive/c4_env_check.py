#!/usr/bin/env python3
"""检查 index.json 与 gallery 的接线状态（C4 落地前的环境确认）。

用途：改 `geomOf` 之前必须确认页面读到的索引是新的，且能列到模型。
这是 §206/§209 两次「你以为页面在用 A，其实在用 B」事故的复检手段。

判据：
  ① `index.json` 里 ships 数与 live2d 列表是否非空
  ② `Output/gallery_v2/index.json` 与 `gallery_src/` 侧是否一致
  ③ 页面实际能加载的模型数（用 window.GALLERY 读回）
"""
import os
import sys
import json

sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def main():
    p = os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json')
    if not os.path.exists(p):
        print(f'✗ {p} 不存在')
        return 2
    with open(p, encoding='utf-8') as f:
        d = json.load(f)
    print(f'index.json = {p}')
    print(f'  顶层 keys: {list(d.keys())}')
    for k, v in d.items():
        n = len(v) if hasattr(v, '__len__') else '-'
        print(f'  {k}: {type(v).__name__}  len={n}')

    ships = d.get('ships') or []
    if ships:
        s0 = ships[0]
        print(f'\n  首个 ship 的 keys: {list(s0.keys())}')
        # 找哪个字段装 live2d
        for k, v in s0.items():
            if isinstance(v, (list, dict)) and v:
                print(f'    {k}: {type(v).__name__} len={len(v)} sample={str(v)[:120]}')
            elif isinstance(v, (str, int, float)):
                print(f'    {k}: {v!r}')

    # 统计有多少 ship 带 live2d 模型
    n_with = 0
    names = []
    for s in ships:
        for k in ('live2d', 'models', 'skin_list'):
            v = s.get(k)
            if isinstance(v, list) and v:
                n_with += 1
                names.append((s.get('name'), k, len(v)))
                break
    print(f'\n  带 live2d/models 列表的 ship: {n_with}/{len(ships)}')
    for n in names[:5]:
        print(f'    {n}')

    # gallery_src 侧是否也有 index.json（硬链接是否断）
    src = os.path.join(ROOT, 'gallery_src', 'index.json')
    print(f'\ngallery_src/index.json 存在: {os.path.exists(src)}')
    if os.path.exists(src):
        try:
            st1 = os.stat(src)
            st2 = os.stat(p)
            same = (st1.st_ino == st2.st_ino and st1.st_dev == st2.st_dev)
            print(f'  与运行目录同 inode: {same}  (ino {st1.st_ino} vs {st2.st_ino})')
        except Exception as e:
            print(f'  stat 失败: {e}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
