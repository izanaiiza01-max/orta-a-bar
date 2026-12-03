# -*- coding: utf-8 -*-
"""
ORTACAG BARI - IC YAPI VE MASALAR (YZ #4)
Zemin, ic duvar kaplamasi, ahsap iskelet, kirisler, bar tezgahi, raflar, ocak,
avizeler, masalar, banklar, tabureler, fener modeli.

Blender: Scripting > New > yapistir > Run Script.
Ilk kez: Edit > Preferences > System > Network > Allow Online Access acik olmali.
Sahne hemen kurulur; dokular arka planda iner ve gelince kendiliginden eklenir.

Kaynaklar (Poly Haven YOK):
  Dokular: ambientCG (CC0). Ulasilamazsa GitHub aynasi: zuujis-cc0/ambientcg-materials-*
  Fener modeli: KhronosGroup/glTF-Sample-Assets "Lantern" (CC0)

Ortak olculer (metre): oda X -6..6, Y -4.5..4.5, yukseklik 3.6, giris/kamera -Y.
Tezgah: X -4..1.5, Y 2.0..2.8, ust yuzey Z=1.10.
Dis kabuk: YZ #5 "dis kabuk" betigi (Tavern_Shell). Kamera icerisini gorsun diye
orada FRONT_CUTAWAY = True yapin. Kapi/pencere bosluklari o betikle eslesir.
Betik yalnizca "OB_Yapi" koleksiyonunu silip yeniden kurar.
"""
import math, os, random, tempfile, threading, urllib.request, zipfile
import bpy
from mathutils import Vector

KOL = "OB_Yapi"
ONBELLEK = os.path.join(tempfile.gettempdir(), "ortacag_bar")
AYNA = "https://raw.githubusercontent.com/zuujis-cc0/ambientcg-materials-%s/HEAD/%s/1K-JPG/%s"
FENER_URL = ("https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/"
             "Models/Lantern/glTF-Binary/Lantern.glb")
# anahtar: (ambientCG kimligi, ayna deposu, doku tekrar boyu m, yedek renk)
DOKULAR = {
    "zemin": ("WoodFloor043", "wood-floor-2", 2.2, (0.13, 0.065, 0.025)),
    "kiris": ("Planks012", "planks", 1.6, (0.07, 0.04, 0.022)),
    "tas": ("Bricks075A", "bricks-4", 1.7, (0.28, 0.24, 0.18)),
    "siva": ("PaintedPlaster017", "painted-plaster", 2.0, (0.55, 0.46, 0.32)),
}
HARITALAR = ("Color", "NormalGL", "Roughness")
random.seed(7)


# ---------------------------------------------------------------- indirme
def indir(url, hedef):
    istek = urllib.request.Request(url, headers={"User-Agent": "ortacag-bar/1.0"})
    with urllib.request.urlopen(istek, timeout=30) as y, open(hedef + ".part", "wb") as f:
        while True:
            parca = y.read(65536)
            if not parca:
                break
            f.write(parca)
    os.replace(hedef + ".part", hedef)


def doku_yolu(kimlik, harita):
    return os.path.join(ONBELLEK, "%s_%s.jpg" % (kimlik, harita))


def doku_getir(kimlik, depo, durum):
    if all(os.path.isfile(doku_yolu(kimlik, h)) for h in HARITALAR):
        return
    try:
        zyol = os.path.join(ONBELLEK, kimlik + ".zip")
        indir("https://ambientcg.com/get?file=%s_1K-JPG.zip" % kimlik, zyol)
        with zipfile.ZipFile(zyol) as z:
            for h in HARITALAR:
                veri = z.read("%s_1K-JPG_%s.jpg" % (kimlik, h))
                with open(doku_yolu(kimlik, h), "wb") as f:
                    f.write(veri)
        durum.append("%s: ambientCG" % kimlik)
        return
    except Exception as e:
        durum.append("%s: ambientCG olmadi (%s), ayna deneniyor" % (kimlik, e))
    for h in HARITALAR:
        try:
            indir(AYNA % (depo, kimlik, "%s_1K-JPG_%s.jpg" % (kimlik, h)), doku_yolu(kimlik, h))
        except Exception as e:
            durum.append("%s %s INMEDI: %s" % (kimlik, h, e))


def hepsini_indir(durum):
    """Ayri is parcaciginda calisir; burada bpy KULLANILMAZ."""
    os.makedirs(ONBELLEK, exist_ok=True)
    for kimlik, depo, _, _ in DOKULAR.values():
        doku_getir(kimlik, depo, durum)
    hedef = os.path.join(ONBELLEK, "Lantern.glb")
    if not os.path.isfile(hedef):
        try:
            indir(FENER_URL, hedef)
        except Exception as e:
            durum.append("Fener INMEDI: %s" % e)


# ---------------------------------------------------------------- sahne araclari
def temizle():
    kol = bpy.data.collections.get(KOL)
    if kol:
        for o in list(kol.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(kol)
    for blok in (bpy.data.meshes, bpy.data.materials, bpy.data.lights,
                 bpy.data.cameras, bpy.data.images):
        for d in list(blok):
            if d.name.startswith(KOL) and d.users == 0:
                blok.remove(d)
    kup = bpy.data.objects.get("Cube")
    if kup:
        kup.hide_set(True)
        kup.hide_render = True
    kol = bpy.data.collections.new(KOL)
    bpy.context.scene.collection.children.link(kol)
    return kol


def malzeme(ad, renk, puruz=0.8, metal=0.0, isima=0.0):
    m = bpy.data.materials.new(KOL + "_" + ad)
    if not m.use_nodes:
        m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*renk, 1)
    b.inputs["Roughness"].default_value = puruz
    b.inputs["Metallic"].default_value = metal
    if isima:
        b.inputs["Emission Color"].default_value = (*renk, 1)
        b.inputs["Emission Strength"].default_value = isima
    return m


def dokula(m, kimlik):
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    for h, giris in (("Color", "Base Color"), ("Roughness", "Roughness"), ("NormalGL", "Normal")):
        yol = doku_yolu(kimlik, h)
        if not os.path.isfile(yol):
            continue
        try:
            img = bpy.data.images.load(yol, check_existing=True)
            img.name = "%s_%s_%s" % (KOL, kimlik, h)
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = img
            if h != "Color":
                img.colorspace_settings.name = "Non-Color"
            if h == "NormalGL":
                n = nt.nodes.new("ShaderNodeNormalMap")
                n.inputs["Strength"].default_value = 1.0
                nt.links.new(t.outputs["Color"], n.inputs["Color"])
                nt.links.new(n.outputs["Normal"], b.inputs["Normal"])
            elif h == "Roughness":  # asiri parlamayi onle
                a = nt.nodes.new("ShaderNodeMapRange")
                a.inputs["To Min"].default_value = 0.35
                nt.links.new(t.outputs["Color"], a.inputs["Value"])
                nt.links.new(a.outputs["Result"], b.inputs[giris])
            else:
                nt.links.new(t.outputs["Color"], b.inputs[giris])
        except Exception as e:
            print("Doku eklenemedi", yol, e)


def nesne(kol, ad, verts, faces, uvs, mat, pah=0.0):
    me = bpy.data.meshes.new(KOL + "_" + ad)
    me.from_pydata(verts, [], faces)
    uvk = me.uv_layers.new(name="UVMap")
    i = 0
    for yuz in uvs:
        for uv in yuz:
            uvk.data[i].uv = uv
            i += 1
    me.materials.append(mat)
    me.update()
    o = bpy.data.objects.new(KOL + "_" + ad, me)
    kol.objects.link(o)
    if pah:
        md = o.modifiers.new("pah", "BEVEL")
        md.width = pah
        md.segments = 2
    return o


def kutu(kol, ad, mn, mx, mat, boy=1.0, pah=0.008, damar=None):
    """Eksenlere hizali kutu; UV metre olceginde, damar kutunun uzun ekseni boyunca."""
    x0, y0, z0 = mn
    x1, y1, z1 = mx
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    boyut = (x1 - x0, y1 - y0, z1 - z0)
    uzun = boyut.index(max(boyut)) if damar is None else damar
    du, dv = random.random(), random.random()
    uvs = []
    for yuz in f:
        p = [v[i] for i in yuz]
        normal = (Vector(p[1]) - Vector(p[0])).cross(Vector(p[2]) - Vector(p[0]))
        n = max(range(3), key=lambda k: abs(normal[k]))
        eks = [k for k in range(3) if k != n]
        if uzun in eks:
            a, c = uzun, [k for k in eks if k != uzun][0]
        else:
            a, c = eks
        uvs.append([(q[a] / boy + du, q[c] / boy + dv) for q in p])
    return nesne(kol, ad, v, f, uvs, mat, pah)


def silindir(kol, ad, p0, p1, r, mat, n=16):
    p0, p1 = Vector(p0), Vector(p1)
    z = (p1 - p0).normalized()
    x = z.orthogonal().normalized()
    y = z.cross(x)
    L = (p1 - p0).length
    v = [tuple(p + (x * math.cos(2 * math.pi * i / n) + y * math.sin(2 * math.pi * i / n)) * r)
         for p in (p0, p1) for i in range(n)]
    f = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    uvs = [[(0, i / n), (0, (i + 1) / n), (L, (i + 1) / n), (L, i / n)] for i in range(n)]
    f += [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    uvs += [[(0.5 + 0.5 * math.cos(2 * math.pi * (i % n) / n),
              0.5 + 0.5 * math.sin(2 * math.pi * (i % n) / n)) for i in k] for k in f[-2:]]
    return nesne(kol, ad, v, f, uvs, mat)


def isik(kol, ad, konum, guc, renk=(1.0, 0.55, 0.25), yaricap=0.12):
    l = bpy.data.lights.new(KOL + "_" + ad, "POINT")
    l.energy, l.color, l.shadow_soft_size = guc, renk, yaricap
    o = bpy.data.objects.new(KOL + "_" + ad, l)
    o.location = konum
    kol.objects.link(o)


# ---------------------------------------------------------------- yapi
def kur():
    kol = temizle()
    M = {k: malzeme(k, v[3]) for k, v in DOKULAR.items()}
    B = {k: v[2] for k, v in DOKULAR.items()}
    demir = malzeme("demir", (0.045, 0.04, 0.037), 0.45, 0.9)
    pirinc = malzeme("pirinc", (0.55, 0.36, 0.12), 0.35, 1.0)
    kor = malzeme("kor", (1.0, 0.17, 0.015), 0.9, 0.0, 6.0)
    is_ = malzeme("is", (0.012, 0.009, 0.007), 0.95)

    def tas(ad, mn, mx, pah=0.012):
        return kutu(kol, ad, mn, mx, M["tas"], B["tas"], pah, damar=0 if mx[0] - mn[0] > mx[1] - mn[1] else 1)

    def ahsap(ad, mn, mx, pah=0.012):
        return kutu(kol, ad, mn, mx, M["kiris"], B["kiris"], pah)

    # zemin
    kutu(kol, "zemin", (-6.3, -4.5, -0.15), (6.3, 4.8, 0.0), M["zemin"], B["zemin"], 0, damar=0)
    # ic duvar kaplamasi (oda icinde 4 cm; kapi ve pencereler bos birakilir)
    def kapla(eksen, yan, u0, u1, bosluklar):
        kesim = sorted({u0, u1} | {v for b in bosluklar for v in b[:2]})
        for a, b in zip(kesim, kesim[1:]):
            orta = (a + b) / 2
            delik = [d for d in bosluklar if d[0] < orta < d[1]]
            for z0, z1, tur in ((0.0, 1.25, "tas"), (1.25, 3.6, "siva")):
                parcalar = [(z0, z1)]
                for d in delik:
                    parcalar = [q for p0, p1 in parcalar for q in ((p0, min(p1, d[2])), (max(p0, d[3]), p1))
                                if q[1] - q[0] > 0.001]
                for p0, p1 in parcalar:
                    if eksen == "x":
                        mn, mx = (a, 4.46, p0), (b, 4.50, p1)
                    else:
                        mn, mx = (min(yan * 5.96, yan * 6.0), a, p0), (max(yan * 5.96, yan * 6.0), b, p1)
                    kutu(kol, "kaplama_" + tur, mn, mx, M[tur], B[tur], 0, damar=0 if eksen == "x" else 1)

    yan_pencere = [(-2.7, -1.7, 1.35, 2.45), (1.7, 2.7, 1.35, 2.45)]
    kapla("x", 1, -6.0, 6.0, [(-4.1, -2.9, 0.0, 2.3), (-0.05, 1.05, 1.35, 2.45), (3.05, 4.15, 1.35, 2.45)])
    for yan in (-1, 1):
        kapla("y", yan, -4.5, 4.46, yan_pencere)
    # ahsap iskelet (bosluklarin arasinda)
    for x in (-5.88, -4.32, -2.68, -0.25, 1.28, 2.86, 4.35, 5.88):
        ahsap("dikme_arka", (x - 0.1, 4.37, 0), (x + 0.1, 4.47, 3.6))
    for yan in (-1, 1):
        x0, x1 = sorted((yan * 5.86, yan * 5.97))
        for y in (-4.35, -2.9, -1.48, 0.4, 1.48, 2.92, 4.33):
            ahsap("dikme_yan", (x0, y - 0.1, 0), (x1, y + 0.1, 3.6))
        for z in (1.18, 3.32):
            ahsap("kusak_yan", (x0 + 0.01, -4.5, z), (x1 - 0.01, 4.46, z + 0.14))
    for x0, x1 in ((-5.8, -4.12), (-2.88, 5.8)):
        ahsap("kusak_arka", (x0, 4.40, 1.18), (x1, 4.47, 1.32))
    ahsap("kusak_arka_ust", (-6.0, 4.39, 3.32), (6.0, 4.48, 3.48))
    ahsap("kapi_lento", (-4.22, 4.36, 2.32), (-2.78, 4.47, 2.50))
    isik(kol, "ay_isigi", (-5.6, -2.2, 1.9), 25, (0.35, 0.5, 1.0), 0.3)

    # tavan: ana kiris + enine kirisler + destekler (kamera icin tavan kapagi yok)
    for y in (-1.6, 1.0, 3.5):
        ahsap("tavan_kirisi", (-6.0, y - 0.11, 3.45), (6.0, y + 0.11, 3.70), 0.02)
    for x in (-4.45, -1.5, 1.5, 4.45):
        ahsap("tavan_ara", (x - 0.07, -1.7, 3.68), (x + 0.07, 4.5, 3.82))
    for x in (-4.45, 1.95):
        ahsap("direk", (x - 0.12, 0.88, 0), (x + 0.12, 1.12, 3.45), 0.025)
        tas("direk_taban", (x - 0.19, 0.81, 0), (x + 0.19, 1.19, 0.16))

    # tezgah
    TX0, TX1 = -4.0, 1.5
    kutu(kol, "tezgah_ic", (TX0 + 0.08, 2.16, 0.0), (TX1 - 0.08, 2.68, 1.02), is_, 1, 0)
    n = 27
    g = (TX1 - TX0 - 0.1) / n
    for i in range(n):
        x = TX0 + 0.05 + i * g
        kutu(kol, "tezgah_tahta", (x + 0.004, 2.09 + random.uniform(0, 0.012), 0.11),
             (x + g - 0.004, 2.16, 0.98), M["kiris"], B["kiris"], 0.008, damar=2)
    for x in (TX0 + 0.01, TX1 - 0.08):
        kutu(kol, "tezgah_yan", (x, 2.16, 0.11), (x + 0.07, 2.72, 0.98), M["kiris"], B["kiris"], 0.008, damar=2)
    ahsap("tezgah_supurgelik", (TX0, 2.06, 0.0), (TX1, 2.20, 0.11))
    ahsap("tezgah_kusak", (TX0, 2.065, 0.91), (TX1, 2.10, 0.99))
    for i, (y0, y1) in enumerate(((1.96, 2.235), (2.24, 2.535), (2.54, 2.82))):
        kutu(kol, "tezgah_ust", (TX0 - 0.07, y0, 1.02), (TX1 + 0.07, y1, 1.10), M["zemin"], B["zemin"], 0.014, damar=0)
    for x in (TX0 + 0.12, -2.65, -1.25, 0.15, TX1 - 0.12):
        kutu(kol, "demir_kusak", (x - 0.03, 2.058, 0.11), (x + 0.03, 2.09, 0.91), demir, 1, 0.004)
        for z in (0.2, 0.5, 0.8):
            silindir(kol, "percin", (x, 2.045, z), (x, 2.06, z), 0.016, demir, 8)
        silindir(kol, "ayaklik_kolu", (x, 2.07, 0.24), (x, 1.88, 0.20), 0.016, pirinc, 8)
    silindir(kol, "ayaklik", (TX0 + 0.05, 1.88, 0.20), (TX1 - 0.05, 1.88, 0.20), 0.032, pirinc)

    # arka raflar: arka kapi ve pencereler acik kalsin diye iki parca
    for z in (1.50, 2.05, 2.60):
        for x0, x1 in ((-2.58, -0.35), (1.38, 2.76)):
            ahsap("raf", (x0, 4.08, z - 0.06), (x1, 4.46, z))
            for x in (x0 + 0.12, x1 - 0.12):
                kutu(kol, "raf_destek", (x - 0.035, 4.34, z - 0.28), (x + 0.035, 4.46, z - 0.06), M["kiris"], B["kiris"], 0.01)
                silindir(kol, "raf_payanda", (x, 4.12, z - 0.075), (x, 4.36, z - 0.26), 0.022, demir, 8)

    # ocak (sag duvar)
    tas("ocak_taban", (4.75, -0.95, 0), (5.96, 0.95, 0.18), 0.025)
    tas("ocak_sol", (5.15, -0.85, 0.18), (5.96, -0.50, 1.30), 0.025)
    tas("ocak_sag", (5.15, 0.50, 0.18), (5.96, 0.85, 1.30), 0.025)
    kutu(kol, "ocak_ic", (5.82, -0.50, 0.18), (5.96, 0.50, 1.30), is_, 1, 0)
    ahsap("ocak_rafi", (5.02, -0.98, 1.30), (5.96, 0.98, 1.48), 0.025)
    for i in range(6):
        d = i * 0.07
        tas("baca", (5.30 + d, -0.75 + d, 1.48 + i * 0.36), (5.96, 0.75 - d, 1.48 + (i + 1) * 0.36), 0.018)
    for i, (x, z) in enumerate(((5.35, 0.25), (5.56, 0.25), (5.46, 0.38))):
        silindir(kol, "odun", (x, -0.38 + i * 0.03, z), (x + 0.04, 0.38 - i * 0.02, z), 0.07, M["kiris"], 12)
    for _ in range(60):
        x, y = random.uniform(5.25, 5.75), random.uniform(-0.42, 0.42)
        s = random.uniform(0.015, 0.04)
        kutu(kol, "kor", (x - s, y - s, 0.18), (x + s, y + s, 0.18 + s), kor, 1, s * 0.4)
    isik(kol, "ocak_atesi", (5.2, 0.0, 0.55), 140, (1.0, 0.36, 0.09), 0.2)

    # bar tabureleri, masalar ve banklar
    def tabure(x, y, h):
        silindir(kol, "tabure_oturak", (x, y, h - 0.06), (x, y, h), 0.18, M["zemin"], 20)
        for i in range(3):
            a = i * 2 * math.pi / 3 + random.random()
            c, s = math.cos(a), math.sin(a)
            silindir(kol, "tabure_bacak", (x + 0.19 * c, y + 0.19 * s, 0.0),
                     (x + 0.09 * c, y + 0.09 * s, h - 0.05), 0.028, M["kiris"], 8)

    for x in (-3.3, -2.15, -1.0, 0.15):
        tabure(x + random.uniform(-0.08, 0.08), 1.50, 0.74)

    def tabla(ad, mn, mx):
        kutu(kol, ad, mn, mx, M["zemin"], B["zemin"], 0.012, damar=0)

    def ayak(ad, mn, mx):
        kutu(kol, ad, mn, mx, M["kiris"], B["kiris"], 0.01, damar=2)

    for cx, cy in ((-2.8, -2.45), (-2.8, -0.35), (2.4, -2.45)):
        for k in range(4):
            y = cy - 0.42 + k * 0.21
            tabla("masa_tabla", (cx - 0.8, y + 0.003, 0.72), (cx + 0.8, y + 0.207, 0.79))
        for x in (cx - 0.6, cx + 0.6):
            ahsap("masa_taban", (x - 0.05, cy - 0.36, 0.0), (x + 0.05, cy + 0.36, 0.08))
            ayak("masa_ayak", (x - 0.045, cy - 0.11, 0.08), (x + 0.045, cy + 0.11, 0.66))
            ahsap("masa_baslik", (x - 0.05, cy - 0.34, 0.66), (x + 0.05, cy + 0.34, 0.72))
        ahsap("masa_bag", (cx - 0.69, cy - 0.04, 0.27), (cx + 0.69, cy + 0.04, 0.37))
        for yan in (-1, 1):
            y = cy + yan * 0.70
            tabla("bank", (cx - 0.75, y - 0.15, 0.43), (cx + 0.75, y + 0.15, 0.49))
            for x in (cx - 0.58, cx + 0.58):
                ayak("bank_ayak", (x - 0.04, y - 0.12, 0.0), (x + 0.04, y + 0.12, 0.43))

    # tavan avizeleri: demir halka + mumlar
    mum = malzeme("mum", (0.75, 0.65, 0.42), 0.6)
    alev = malzeme("alev", (1.0, 0.5, 0.1), 0.5, 0.0, 25.0)
    for cx in (-2.7, 2.9):
        cy, z, R = -0.3, 2.75, 0.52
        nokta = [(cx + R * math.cos(a * math.pi / 12), cy + R * math.sin(a * math.pi / 12), z) for a in range(24)]
        for a in range(24):
            silindir(kol, "avize_halka", nokta[a], nokta[(a + 1) % 24], 0.025, demir, 8)
        for a in range(0, 24, 4):
            x, y, _ = nokta[a]
            silindir(kol, "mum", (x, y, z), (x, y, z + 0.14), 0.022, mum, 10)
            silindir(kol, "alev", (x, y, z + 0.15), (x, y, z + 0.185), 0.014, alev, 6)
        for a in (0, 8, 16):
            silindir(kol, "zincir", nokta[a], (cx, cy, 3.35), 0.008, demir, 6)
        silindir(kol, "aski", (cx, cy, 3.35), (cx, cy, 3.75), 0.012, demir, 6)
        ahsap("avize_kirisi", (cx - 0.07, -1.55, 3.68), (cx + 0.07, 0.95, 3.80))
        isik(kol, "avize_isigi", (cx, cy, 2.98), 120, (1.0, 0.58, 0.27), 0.45)
    isik(kol, "raf_isigi", (-1.3, 3.2, 3.0), 55)
    isik(kol, "dolgu", (0.0, -4.0, 3.1), 90, (1.0, 0.78, 0.58), 1.5)

    # kamera ve ortam
    kam = bpy.data.cameras.new(KOL + "_kamera")
    kam.lens = 30
    ko = bpy.data.objects.new(KOL + "_kamera", kam)
    ko.location = (0.0, -10.2, 2.7)
    ko.rotation_euler = (Vector((0, 1.0, 1.65)) - ko.location).to_track_quat("-Z", "Y").to_euler()
    kol.objects.link(ko)
    bpy.context.scene.camera = ko
    w = bpy.context.scene.world or bpy.data.worlds.new("OB_Dunya")
    bpy.context.scene.world = w
    if not w.use_nodes:
        w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.012, 0.014, 0.022, 1)
    return kol, M


def fener_ekle(kol):
    yol = os.path.join(ONBELLEK, "Lantern.glb")
    if not os.path.isfile(yol):
        return
    once = set(bpy.data.objects)
    turler = (bpy.data.meshes, bpy.data.materials, bpy.data.images)
    eski = [set(t) for t in turler]
    try:
        bpy.ops.import_scene.gltf(filepath=yol)
    except Exception as e:
        print("Fener eklenemedi:", e)
        return
    yeni = [o for o in bpy.data.objects if o not in once]
    for t, e in zip(turler, eski):  # tekrar calistirinca temizlenebilsin
        for d in [d for d in t if d not in e]:
            d.name = KOL + "_fener_" + d.name
    bpy.context.view_layer.update()
    kose = [o.matrix_world @ Vector(c) for o in yeni if o.type == "MESH" for c in o.bound_box]
    if not kose:
        return
    mn = Vector([min(p[i] for p in kose) for i in range(3)])
    mx = Vector([max(p[i] for p in kose) for i in range(3)])
    s = 2.5 / (mx.z - mn.z)
    kok = bpy.data.objects.new(KOL + "_fener_kok", None)
    kol.objects.link(kok)
    for o in yeni:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        kol.objects.link(o)
        if o.parent not in yeni:
            o.parent = kok
        o.name = KOL + "_fener_" + o.name
    kok.scale = (s, s, s)
    hedef = Vector((-5.05, 3.9, 0.0))
    kok.location = hedef - Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z)) * s
    isik(kol, "fener_isigi", (-4.6, 3.65, 1.75), 35)


def tamamla(kol, M, durum):
    for anahtar, (kimlik, _, _, _) in DOKULAR.items():
        dokula(M[anahtar], kimlik)
    fener_ekle(kol)
    print("\n".join(durum))
    print("OB_Yapi tamam: %d nesne" % len(kol.objects))


def calistir():
    kol, M = kur()
    durum = []
    cevrimici = getattr(bpy.app, "online_access", True)
    if bpy.app.background:
        if cevrimici:
            hepsini_indir(durum)
        else:
            durum.append("Cevrimici erisim kapali: yalnizca onbellek kullanildi")
        tamamla(kol, M, durum)
        return
    if not cevrimici:
        tamamla(kol, M, ["Cevrimici erisim kapali: Preferences > System > Network"])
        return
    is_parcacigi = threading.Thread(target=hepsini_indir, args=(durum,), daemon=True)
    is_parcacigi.start()

    def bekle():
        if is_parcacigi.is_alive():
            return 0.5
        k = bpy.data.collections.get(KOL)
        if k:
            tamamla(k, M, durum)
        return None

    bpy.app.timers.register(bekle, first_interval=0.5)


if __name__ == "__main__":
    calistir()
