"""系统性核查：项目管线覆盖 vs 盘上实际资源。

用户原则：不该独立建目录、一个皮肤只属一个类型不冲突、项目本来就有接入脚本。
本脚本只读，输出「哪些资源的产出通道不在管线里」。
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

# 1. 管线阶段表
pipe = io.open(os.path.join(ROOT, 'scripts', 'update_pipeline.py'),
               encoding='utf-8').read()

# 2. 盘上资源目录
dirs = {
    'Live2D': 'Output/Live2D',
    'Spine_v2': 'Output/Spine_v2',
    'Paintings_v2': 'Output/Paintings_v2',
    'CG_v2': 'Output/CG_v2',
    'Raw(背景)': 'Output/Raw',
    'Audio': 'Output/Audio',
    'dorm3d': 'Output/gallery_v2/dorm3d',
    'thumbs': 'Output/gallery_v2/thumbs',
}

print('=== 盘上资源目录 ===')
for name, rel in dirs.items():
    p = os.path.join(ROOT, rel)
    if os.path.isdir(p):
        n = sum(len(fs) for _, _, fs in os.walk(p))
        print(f'  {name:14s} 存在  文件 {n:6d}')
    else:
        print(f'  {name:14s} ❌ 不存在')

print()
print('=== 产出脚本是否在管线内 ===')
scripts = {
    'compose_paintings_v2.py': '静态立绘（含 _faceN 贴片）',
    'extract_spine_v2.py': 'Spine 骨架',
    'extract_motions.py': 'Live2D 动作',
    'export_assets.py': '背景图',
    'dorm3d_room_to_gltf.py': '3D 宿舍 room.glb',
    'build_bg_meta.py': '背景元数据',
    'extract_paintingface.py': '表情脸贴片源',
    'gen_face_mapping.py': '表情映射表',
    'paintingface_join.py': '表情挂接',
    'run_cg_export.py': 'Spine 全屏 CG',
}
for s, desc in scripts.items():
    inpipe = s in pipe
    print(f'  {"✅" if inpipe else "❌"} {s:28s} {desc}')

print()
print('=== 关键缺陷：paintings 阶段有没有传 --faces all ===')
m = re.search(r"compose_paintings_v2\.py'\]\s*\+\s*batch\s*\+\s*\['--out',\s*tgt\]", pipe)
print('  调用形式:', '找到（只有 --out，无 --faces）' if m else '未匹配到，需人工看')
print('  管线含 "--faces":', '--faces' in pipe.split('st_paintings')[1][:4000]
      if 'st_paintings' in pipe else '?')

print()
print('=== 表情产物现状 ===')
pv = os.path.join(ROOT, 'Output', 'Paintings_v2')
faces = [f for f in os.listdir(pv) if re.search(r'_face\d+\.png$', f)] if os.path.isdir(pv) else []
print(f'  _faceN.png 贴片: {len(faces)} 张')
sp = os.path.join(pv, 'face_slots.json')
if os.path.isfile(sp):
    d = json.load(io.open(sp, encoding='utf-8'))
    print(f'  face_slots.json: {len(d)} 条')
else:
    print('  face_slots.json: ❌ 不存在')
