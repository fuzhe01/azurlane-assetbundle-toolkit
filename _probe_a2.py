import UnityPy, collections, json, os
p = r"files\AssetBundles\live2d\ougen_8"
env = UnityPy.load(p)
scripts = {}
for obj in env.objects:
    if obj.type.name == "MonoScript":
        d = obj.read_typetree()
        scripts[obj.path_id] = (d.get("m_ClassName"), d.get("m_Namespace"), d.get("m_AssemblyName"))
print("== MonoScript ==")
for k,v in scripts.items(): print(" ", k, v)
print()
mb = collections.Counter()
for obj in env.objects:
    if obj.type.name == "MonoBehaviour":
        try:
            d = obj.read_typetree()
        except Exception as e:
            mb["<ERR>"] += 1; continue
        ms = d.get("m_Script")
        pid = None
        if isinstance(ms, dict): pid = ms.get("m_PathID")
        name = scripts.get(pid, ("?",))[0] if pid else "?"
        mb[name] += 1
print("== MonoBehaviour script classes ==")
for k,v in mb.most_common(): print(f"  {v:5d}  {k}")
