import UnityPy, json
p = r"files\AssetBundles\live2d\ougen_8"
env = UnityPy.load(p)
scripts = {}
for obj in env.objects:
    if obj.type.name == "MonoScript":
        d = obj.read_typetree()
        scripts[obj.path_id] = d.get("m_ClassName")
pce = []
for obj in env.objects:
    if obj.type.name == "MonoBehaviour":
        try: d = obj.read_typetree()
        except Exception: continue
        ms = d.get("m_Script") or {}
        nm = scripts.get(ms.get("m_PathID")) if isinstance(ms, dict) else None
        if nm == "CubismPartColorsEditor":
            pce.append(d)
print("CubismPartColorsEditor count:", len(pce))
if pce:
    print("KEYS:", sorted(pce[0].keys()))
    print()
    print("--- first instance raw ---")
    print(json.dumps(pce[0], ensure_ascii=False, default=str)[:2500])
