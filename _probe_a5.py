import UnityPy, os, json
UnityPy.config.FALLBACK_UNITY_VERSION = "2021.3.20f1"
base = r"files\AssetBundles\live2d"
names = sorted(os.listdir(base))
print("TOTAL:", len(names))
rows = []; errs = []
for n in names:
    p = os.path.join(base, n)
    try: env = UnityPy.load(p)
    except Exception as e:
        errs.append((n, str(e)[:80])); continue
    ta = []; scripts = {}
    for obj in env.objects:
        if obj.type.name == "TextAsset":
            try: ta.append(getattr(obj.read(), "m_Name", None))
            except Exception: ta.append("<ERR>")
        elif obj.type.name == "MonoScript":
            try:
                d = obj.read_typetree(); scripts[d.get("m_ClassName")] = obj.path_id
            except Exception: pass
    rows.append(dict(b=n, ta=[x for x in ta if x],
        pose3=any("pose3" in (x or "") for x in ta),
        exp3=any("exp3" in (x or "") for x in ta),
        pose_ctrl="CubismPoseController" in scripts,
        colors="CubismPartColorsEditor" in scripts,
        n_ta=len([x for x in ta if x])))
ok = [r for r in rows if "b" in r]
print("parsed:", len(ok), "errors:", len(errs))
print("with pose3 TextAsset :", sum(1 for r in ok if r["pose3"]))
print("with exp3  TextAsset :", sum(1 for r in ok if r["exp3"]))
print("with CubismPoseController:", sum(1 for r in ok if r["pose_ctrl"]))
print("with CubismPartColorsEditor:", sum(1 for r in ok if r["colors"]))
print("TextAsset-name histogram:")
import collections
hist = collections.Counter()
for r in ok:
    for x in r["ta"]: hist[x.split(".")[-1] if "." in x else x] += 1
for k,v in hist.most_common(): print("   ", v, k)
print()
print("== bundles WITH CubismPoseController ==")
print(", ".join(r["b"] for r in ok if r["pose_ctrl"]))
print()
print("== parse errors ==")
for n,e in errs: print("  ", n, e)
json.dump(rows, open(".diag_pose_scan.json","w",encoding="utf8"), ensure_ascii=False, indent=1)
