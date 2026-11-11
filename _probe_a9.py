import UnityPy, os, collections, json
UnityPy.config.FALLBACK_UNITY_VERSION = "2021.3.20f1"
base = r"files\AssetBundles\live2d"
rows = json.load(open(".diag_pose_scan.json", encoding="utf8"))
names = [r["b"] for r in rows if r.get("pose_ctrl")]
print("bundles with PoseCtrl:", len(names))
dpi = collections.Counter(); keysets = collections.Counter()
for n in names:
    env = UnityPy.load(os.path.join(base, n))
    scripts = {}
    for o in env.objects:
        if o.type.name == "MonoScript":
            try: scripts[o.path_id] = o.read_typetree().get("m_ClassName")
            except Exception: pass
    for o in env.objects:
        if o.type.name != "MonoBehaviour": continue
        try: d = o.read_typetree()
        except Exception: continue
        ms = d.get("m_Script") or {}
        if scripts.get(ms.get("m_PathID")) == "CubismPoseController":
            dpi[d.get("defaultPoseIndex")] += 1
            keysets[tuple(sorted(d.keys()))] += 1
print("defaultPoseIndex histogram:", dict(dpi))
print("key sets:", dict(keysets))
