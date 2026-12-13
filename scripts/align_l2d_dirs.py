import io
import os
import json

R = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(R, 'Output', 'Live2D')
models = sorted(m for m in os.listdir(L2D) if os.path.isdir(os.path.join(L2D, m)))

n_motion = n_tex = n_model3 = 0
errors = []

for m in models:
    d = os.path.join(L2D, m)
    try:
        # ① motion/ → motions/（硬链接镜像）
        src = os.path.join(d, 'motion')
        dst = os.path.join(d, 'motions')
        if os.path.isdir(src) and not os.path.exists(dst):
            os.mkdir(dst)
            for f in os.listdir(src):
                sp, dp = os.path.join(src, f), os.path.join(dst, f)
                if os.path.isfile(sp) and not os.path.exists(dp):
                    os.link(sp, dp)
                    n_motion += 1

        # ② png → textures/（硬链接镜像）
        td = os.path.join(d, 'textures')
        pngs = [f for f in os.listdir(d) if f.endswith('.png') and os.path.isfile(os.path.join(d, f))]
        if pngs and not os.path.exists(td):
            os.mkdir(td)
            for f in pngs:
                sp, dp = os.path.join(d, f), os.path.join(td, f)
                if not os.path.exists(dp):
                    os.link(sp, dp)
                    n_tex += 1

        # ③ model3.json 改引用（跳过已改过的 feiteliekaer_4）
        p = os.path.join(d, m + '.model3.json')
        if os.path.isfile(p):
            raw = open(p, 'rb').read()
            if b'"motions/' not in raw and b"'motions/" not in raw:
                j = json.loads(raw.decode('utf-8'))
                fr = j.get('FileReferences') or {}
                tex = fr.get('Textures') or []
                for i, t in enumerate(tex):
                    if not t.startswith('textures/'):
                        tex[i] = 'textures/' + os.path.basename(t)
                mo = fr.get('Motions') or {}
                for g, arr in mo.items():
                    if isinstance(arr, list):
                        for e in arr:
                            if isinstance(e, dict) and str(e.get('File', '')).startswith('motion/'):
                                e['File'] = 'motions/' + e['File'][len('motion/'):]
                bak = p + '.bak-diralias'
                if not os.path.exists(bak):
                    open(bak, 'wb').write(raw)
                with open(p, 'w', encoding='utf-8', newline='\n') as f:
                    json.dump(j, f, ensure_ascii=False, indent=2)
                n_model3 += 1
    except Exception as e:
        errors.append((m, str(e)[:80]))

print('=== 目录对齐全量结果 ===')
print('  模型数:', len(models))
print('  motions/ 硬链接文件:', n_motion)
print('  textures/ 硬链接 png:', n_tex)
print('  model3.json 改引用:', n_model3)
print('  错误:', len(errors))
for m, e in errors[:5]:
    print('    ', m, e)
