import io
p = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_hittest_static_equiv.py'
s = io.open(p, encoding='utf-8').read()
old = "    c = c.replace('getEye()', 'eyeT')"
new = r"""    c = c.replace('getEye()', 'eyeT')
    # 第十九批（l2d_ambient）：注入 getter 归约回旧版闭包变量
    c = c.replace('getAmbient()', 'L2AMBIENT')
    c = c.replace('getPalette()', 'L2PALETTE')
    c = c.replace('getCarry()', 'L2CARRY')
    c = c.replace('getAnimState()', 'ANIM_STATE')
    c = c.replace('getAssetVer()', 'ASSET_VER')
    c = c.replace('sampleCurve(', '_l2SampleCurve(')
    c = c.replace('putParam(', 'paramExec.put(')
    c = c.replace('getMM()', 'mm')
    c = c.replace('getModelRef()', 'window.__l2ModelRef')"""
if old not in s:
    print('[FAIL] anchor missing'); raise SystemExit(2)
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('[OK] ambient 注入归一化')