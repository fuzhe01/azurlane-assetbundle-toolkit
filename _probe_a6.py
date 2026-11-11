import UnityPy, json
UnityPy.config.FALLBACK_UNITY_VERSION = "2021.3.20f1"
p = r"files\AssetBundles\live2d\kelifulan_8"
env = UnityPy.load(p)
scripts = {}
for obj in env.objects:
    if obj.type.name == "MonoScript":
        d = obj.read_typetree(); scripts[obj.path_id] = d.get("m_ClassName")
for obj in env.objects:
    if obj.type.name != "MonoBehaviour": continue
    try: d = obj.read_typetree()
    except Exception: continue
    ms = d.get("m_Script") or {}
    if scripts.get(ms.get("m_PathID")) == "CubismPoseController":
        print("=== CubismPoseController instance path_id:", obj.path_id)
        print("KEYS:", sorted(d.keys()))
        s = json.dumps(d, ensure_ascii=False, default=str)
        print("LEN:", len(s))
        print(s[:4000])
