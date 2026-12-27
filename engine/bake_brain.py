"""Готовит модель мозга для графа: engine/brain-data.js.
Источник: BodyParts3D v4.0, (c) The Database Center for Life Science, CC BY 4.0
(OBJ по извилинам: https://github.com/ssrpw2/brain-atlas, папка brain_obj).
Запуск: blender -b --factory-startup --python bake_brain.py -- <папка brain_obj> <куда brain-data.js>
Нужен только если хочется перепечь модель: готовый brain-data.js лежит рядом."""
import base64, glob, json, math, os, random, sys
import bpy, bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

SRC, OUT = sys.argv[sys.argv.index("--") + 1:][:2]

# имя части -> (группа, подпись); группа: 0 большие полушария, 1 мозжечок, 2 ствол
CORTEX = {
    "superior_frontal_gyrus": "лобная доля, верхняя извилина", "middle_frontal_gyrus": "лобная доля, средняя извилина",
    "inferior_frontal_gyrus": "лобная доля, нижняя извилина", "orbital_gyrus": "лобная доля, глазничные извилины",
    "precentral_gyrus": "лобная доля, предцентральная извилина", "postcentral_gyrus": "теменная доля, постцентральная извилина",
    "superior_parietal_lobule": "теменная доля, верхняя долька", "supramarginal_gyrus": "теменная доля, надкраевая извилина",
    "angular_gyrus": "теменная доля, угловая извилина", "superior_temporal_gyrus": "височная доля, верхняя извилина",
    "middle_temporal_gyrus": "височная доля, средняя извилина", "inferior_temporal_gyrus": "височная доля, нижняя извилина",
    "fusiform_gyrus": "височная доля, веретенообразная извилина", "parahippocampal_gyrus": "височная доля, парагиппокампальная извилина",
    "occipital_lobe": "затылочная доля", "cingulate_gyrus": "поясная извилина", "insula": "островок",
}
FILL = ["cerebral_white_matter", "corpus_callosum"]
STEM = ["midbrain", "pons", "medulla_oblongata", "cerebral_peduncle"]
names = list(CORTEX.values()) + ["мозжечок", "ствол мозга"]


def read(part):
    vs, fs = [], []
    for f in sorted(glob.glob(f"{SRC}/{part}_FJ*.obj")):
        base = len(vs)
        for ln in open(f, encoding="utf-8", errors="ignore"):
            if ln.startswith("v "):
                x, y, z = map(float, ln.split()[1:4]); vs.append((x, y, z))
            elif ln.startswith("f "):
                idx = [int(t.split("/")[0]) for t in ln.split()[1:]]
                fs.append([base + i - 1 for i in idx])
    return vs, fs


def solid(parts, voxel, target):
    """объединить части, перестроить воксельно, оставить внешнюю оболочку, упростить"""
    V, F = [], []
    for p in parts:
        v, f = read(p); b = len(V); V += v; F += [[b + i for i in t] for t in f]
    me = bpy.data.meshes.new("m"); me.from_pydata(V, [], F); me.update()
    ob = bpy.data.objects.new("m", me); bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    m = ob.modifiers.new("r", "REMESH"); m.mode = "VOXEL"; m.voxel_size = voxel
    bpy.ops.object.modifier_apply(modifier="r")
    bm = bmesh.new(); bm.from_mesh(ob.data)
    seen, best = set(), []
    for v in bm.verts:
        if v.index in seen: continue
        st, comp = [v], []; seen.add(v.index)
        while st:
            a = st.pop(); comp.append(a)
            for e in a.link_edges:
                o = e.other_vert(a)
                if o.index not in seen: seen.add(o.index); st.append(o)
        if len(comp) > len(best): best = comp
    keep = set(best)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v not in keep], context="VERTS")
    bm.to_mesh(ob.data); bm.free()
    n = len(ob.data.polygons) * 2
    print(parts[0], "граней после перестройки", n)
    if n > target:
        d = ob.modifiers.new("d", "DECIMATE"); d.ratio = target / n; d.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier="d")
    bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.verts.ensure_lookup_table()
    P = np.array([v.co[:] for v in bm.verts]); T = np.array([[v.index for v in f.verts] for f in bm.faces])
    bm.free(); ob.select_set(False)
    return P, T


def normals(P, T):
    fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); N = np.zeros_like(P)
    for i in range(3): np.add.at(N, T[:, i], fn)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)


bpy.ops.wm.read_factory_settings(use_empty=True)
groups = [(list(CORTEX) + FILL, 0.8, 76000), (["cerebellum"], 0.8, 17000), (STEM, 1.0, 3500)]
Ps, Ts, G = [], [], []
for gi, (parts, vox, tgt) in enumerate(groups):
    P, T = solid(parts, vox, tgt); b = sum(map(len, Ps))
    Ps.append(P); Ts.append(T + b); G += [gi] * len(P)
P, T, G = np.vstack(Ps), np.vstack(Ts), np.array(G)
N = normals(P, T)

# к какой извилине относится вершина
src = [(p, i) for i, part in enumerate(CORTEX) for p in read(part)[0][::3]]
kd = KDTree(len(src))
for i, (p, _) in enumerate(src): kd.insert(p, i)
kd.balance()
REG = np.array([len(CORTEX) + g - 1 if g else src[kd.find(P[i])[1]][1] for i, g in enumerate(G)], np.uint8)

# затенение борозд: доля лучей, ушедших наружу (ближнее = борозда, дальнее = закрыто ли место вообще)
bvh = BVHTree.FromPolygons([Vector(p) for p in P], T.tolist())
rnd = random.Random(7); dirs = []
for i in range(56):
    z = 1 - 2 * (i + .5) / 56; a = i * 2.399963; r = math.sqrt(1 - z * z); dirs.append(Vector((r * math.cos(a), r * math.sin(a), z)))
AO, OPEN = np.zeros(len(P)), np.zeros(len(P))
for i in range(len(P)):
    n = Vector(N[i]); o = Vector(P[i]) + n * .25; near = far = w = 0
    for d in dirs:
        c = d.dot(n)
        if c <= .05: continue
        w += c; hit = bvh.ray_cast(o, d, 60)[3]
        if hit is None: near += c; far += c
        else: near += c * min(1, hit / 14)
    AO[i] = near / w; OPEN[i] = far / w
print("AO", np.percentile(AO, [2, 25, 50, 75, 98]).round(2))

# углубить борозды, чтобы рельеф читался
P = P - N * ((1 - np.clip(AO, .35, 1)) * 2.2)[:, None]
N = normals(P, T)

# оси: x вправо, y вверх, z к лицу; длина мозга -> 2000 единиц
Q = np.stack([P[:, 0], P[:, 2], -P[:, 1]], 1)
c = Q[G == 0]; mid = (c.min(0) + c.max(0)) / 2; mid[1] -= 8
S = 1000 / ((c[:, 2].max() - c[:, 2].min()) / 2)
Q = (Q - mid) * S; NQ = np.stack([N[:, 0], N[:, 2], -N[:, 1]], 1)

# места для заметок: равномерно по открытой поверхности (без ствола), предпочитая гребни извилин
cand = np.where((OPEN > .5) & (G < 2))[0]
order = sorted(cand, key=lambda i: -(AO[i] + rnd.random() * .5))
def poisson(r):
    cell, out = {}, []
    for i in order:
        q = Q[i]; k = tuple((q // r).astype(int)); ok = True
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for d in (-1, 0, 1):
                    for j in cell.get((k[0] + a, k[1] + b, k[2] + d), ()):
                        if ((Q[j] - q) ** 2).sum() < r * r: ok = False; break
                    if not ok: break
                if not ok: break
            if not ok: break
        if ok: cell.setdefault(k, []).append(i); out.append(i)
    return out
slots = poisson(13.0)
print("вершин", len(Q), "граней", len(T), "мест", len(slots), "габариты", Q.min(0).round(), Q.max(0).round())
assert len(Q) < 65536

b64 = lambda a: base64.b64encode(a.tobytes()).decode()
data = {"scale": 20, "pos": b64(np.round(Q * 20).astype("<i2")), "nor": b64(np.round(NQ * 127).astype("i1")),
        "ao": b64(np.round(np.clip(AO, 0, 1) * 255).astype("u1")), "reg": b64(REG), "idx": b64(T.astype("<u2")),
        "slots": b64(np.array(slots).astype("<u2")), "names": names}
with open(OUT, "w", encoding="utf-8") as f:
    f.write("/* Модель мозга: BodyParts3D v4.0, (c) The Database Center for Life Science, CC BY 4.0, изменено: bake_brain.py */\n"
            "window.BRAIN_DATA = " + json.dumps(data, ensure_ascii=False) + ";\n")
print("ok ->", OUT, os.path.getsize(OUT))
