import os, json

R = r'D:\azurlane-assetbundle-toolkit'
TMP = os.path.join(R, 'third_party', 'siren', '.tmp')

def parse(csvname):
    out = {}
    p = os.path.join(TMP, csvname)
    if not os.path.isfile(p):
        return out
    for line in open(p, encoding='utf-8', errors='replace'):
        parts = line.strip().split(',')
        if len(parts) < 2:
            continue
        name = parts[0].split('/')[-1]
        try:
            out[name] = int(parts[1])
        except Exception:
            out[name] = 0
    return out

live = parse('hashes-live2d.csv')
spine = {k:v for k,v in parse('hashes.csv').items() if k.startswith('spinepainting/')}
# spine 从 hashes.csv 需要保留全名前缀判断
spine = {}
for line in open(os.path.join(TMP,'hashes.csv'), encoding='utf-8', errors='replace'):
    parts = line.strip().split(',')
    if len(parts) >= 2 and parts[0].startswith('spinepainting/'):
        name = parts[0].split('/')[-1]
        try: spine[name] = int(parts[1])
        except: spine[name] = 0

loc_l = set(os.listdir(os.path.join(R,'files','AssetBundles','live2d')))
loc_s = set(os.listdir(os.path.join(R,'files','AssetBundles','spinepainting')))

print('=== 游戏版本 0.0.1701 ===')
print('  远端 live2d:', len(live), ' 本地:', len(loc_l))
new_l = sorted(set(live) - loc_l)
gone_l = sorted(loc_l - set(live))
print('  新增 live2d:', len(new_l))
for n in new_l:
    print('    + %-34s %8.1f MB' % (n, live[n]/1048576))
print('  本地多出 live2d:', len(gone_l))
for n in gone_l[:10]: print('    - %s' % n)

print()
print('  远端 spine:', len(spine), ' 本地:', len(loc_s))
new_s = sorted(set(spine) - loc_s)
print('  新增 spine:', len(new_s))
for n in new_s:
    print('    + %-40s %8.1f MB' % (n, spine[n]/1048576))

# 双形态：catalog 0.0.1701 里 ani=true 且 L2D 也有的
cat = json.load(open(os.path.join(R,'third_party','siren','public','catalog.json'),encoding='utf-8'))
dual = [e for e in cat.get('entries',[]) if e.get('ani') and e.get('l2d') is None]
print()
print('=== catalog 0.0.1701 双形态(ani+l2d):', len(dual), '===')
for e in dual[:15]:
    print('  %-24s skin_id=%s' % (e.get('painting'), e.get('skin_id')))
