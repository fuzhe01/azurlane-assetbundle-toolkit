import UnityPy, os, json
base = r"files\AssetBundles\live2d"
names = sorted(os.listdir(base))
idx = [0,1,2,3,4,5, 60,61,62, 130,131,132, 200,201,202, len(names)-1]
sample = [names[i] for i in idx]
print("total bundles:", len(names))
res = []
for n in sample:
    p = os.path.join(base, n)
    try: env = UnityPy.load(p)
    except Exception as e:
        res.append({"b": n, "err": str(e)}); continue
    ta = []; scripts = set()
    for obj in env.objects:
        if obj.type.name == "TextAsset":
            try:
                d = obj.read(); ta.append(getattr(d, "m_Name", None))
            except Exception: ta.append("<ERR>")
        elif obj.type.name == "MonoScript":
            try: scripts.add(obj.read_typetree().get("m_ClassName"))
            except Exception: pass
    res.append({"b": n,
                "ta": sorted(x for x in ta if x),
                "pose3": any("pose3" in (x or "") for x in ta),
                "exp3": any("exp3" in (x or "") for x in ta),
                "PoseCtrl": "CubismPoseController" in scripts,
                "ColorsEd": "CubismPartColorsEditor" in scripts})
print(json.dumps(res, ensure_ascii=False, indent=1))
