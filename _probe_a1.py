import UnityPy, collections, sys
p = r"files\AssetBundles\live2d\ougen_8"
env = UnityPy.load(p)
c = collections.Counter()
tas = []
mb = []
for obj in env.objects:
    c[obj.type.name] += 1
print("OBJECT TYPES:", dict(c))
for obj in env.objects:
    if obj.type.name == "TextAsset":
        d = obj.read()
        tas.append((getattr(d,'m_Name',None), len(getattr(d,'m_Script',b'') or b'')))
print("TextAsset count:", len(tas))
for n,l in tas: print("   TA:", n, l)
