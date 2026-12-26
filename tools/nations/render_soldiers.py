# Copyright (C) 2005 - 2026 Settlers Freaks (sf-team at siedler25.org)
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Render walking and fighting animations of the soldiers and the scout of a nation.

usage: blender -b --factory-startup -P render_soldiers.py -- <nation dir> <out dir> [filter]

World unit = 1 sprite pixel, the figure looks along +x, its right hand is at -y.
Output: PNG with SCALE times the final size. World origin is at pixel ORIGIN (in final pixels).
The look of each figure comes from <nation dir>/soldiers.json. Everything blue becomes the player color.
"""
import bpy, json, math, os, sys
from mathutils import Matrix, Vector

SCALE, W, H, ORIGIN = 8, 72, 56, (36, 42)
args = sys.argv[sys.argv.index("--") + 1:]
nation, out = args[0], args[1]
flt = args[2] if len(args) > 2 else ""
os.makedirs(out, exist_ok=True)
FIGS = json.load(open(os.path.join(nation, "soldiers.json")))
ELEV = math.radians(30)

scene = bpy.context.scene


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    global scene
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 1
    scene.render.film_transparent = True
    scene.render.resolution_x, scene.render.resolution_y = W * SCALE, H * SCALE
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.use_persistent_data = True
    world = bpy.data.worlds.new("w")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.35
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle = 3.8, 0.05
    sun.rotation_euler = (math.radians(45), 0, math.radians(-50))
    scene.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = W
    cam.rotation_euler = (math.pi / 2 - ELEV, 0, 0)
    # Image centre is ORIGIN - (W/2, H/2) away from the world origin
    up = Vector((0, math.sin(ELEV), math.cos(ELEV)))
    back = Vector((0, -math.cos(ELEV), math.sin(ELEV)))
    cam.location = Vector((W / 2 - ORIGIN[0], 0, 0)) + up * (ORIGIN[1] - H / 2) + back * 100
    scene.collection.objects.link(cam)
    scene.camera = cam


mats = {}


def mat(hexcol, metal=False):
    if hexcol not in mats:
        m = bpy.data.materials.new(hexcol)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        rgb = [int(hexcol[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        b.inputs["Base Color"].default_value = (*[c ** 2.2 for c in rgb], 1)
        b.inputs["Roughness"].default_value = 0.9
        mats[hexcol] = m
    return mats[hexcol]


def empty(name, parent, loc):
    o = bpy.data.objects.new(name, None)
    scene.collection.objects.link(o)
    o.parent, o.location = parent, loc
    return o


def prim(kind, parent, loc, scale, col, rot=(0, 0, 0), **kw):
    """Unit primitive (radius/half size 1) scaled to `scale`"""
    if kind == "ball":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=1)
    elif kind == "box":
        bpy.ops.mesh.primitive_cube_add(size=2)
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=18, radius1=1, radius2=kw.get("top", 0), depth=2)
    elif kind == "cyl":
        bpy.ops.mesh.primitive_cylinder_add(vertices=18, radius=1, depth=2)
    elif kind == "kite":  # shield in the y/z plane, thin in x
        pts = [(0, -1.0), (0.55, -0.35), (0.9, 0.35), (0.7, 0.85), (0, 1.0), (-0.7, 0.85), (-0.9, 0.35), (-0.55, -0.35)]
        v = [(x, y, z) for x in (-1, 1) for y, z in pts]
        n = len(pts)
        f = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        me = bpy.data.meshes.new("kite")
        me.from_pydata(v, [], f)
        ob = bpy.data.objects.new("kite", me)
        scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
    o = bpy.context.view_layer.objects.active
    if kind in ("ball", "cone", "cyl"):
        for p in o.data.polygons:
            p.use_smooth = True
    o.parent, o.location, o.scale = parent, loc, scale
    o.rotation_euler = [math.radians(r) for r in rot]
    o.data.materials.append(mat(col))
    return o


class Figure:
    UP, LO, LEG = 3.0, 3.0, 4.4  # arm and leg segment lengths

    def __init__(self, c):
        self.c = c
        self.root = empty("root", None, (0, 0, 0))
        self.pelvis = empty("pelvis", self.root, (0, 0, 8.4))
        self.torso = empty("torso", self.pelvis, (0, 0, 0))
        self.head = empty("head", self.torso, (0.2, 0, 8.2))
        t, coat = self.torso, c["coat"]
        self.cloak = None
        prim("cone", t, (0, 0, 3.6), (2.7, 3.3, 3.6), coat, top=0.86)
        prim("ball", t, (0, 0, 6.6), (2.4, 3.3, 1.5), c.get("shoulders", coat))
        prim("cone", self.pelvis, (0, 0, -0.6), (3.3, 3.6, 1.6), c.get("skirt", coat), top=0.78)
        prim("cyl", t, (0, 0, 1.2), (2.85, 3.45, 0.5), c["belt"])
        if "chest" in c:
            prim("box", t, (2.0, 0, 4.4), (0.7, 1.9, 1.9), c["chest"])
        if "cloak" in c:
            self.cloak = empty("cloak", t, (-1.6, 0, 7.4))
            prim("cone", self.cloak, (-1.0, 0, -4.6), (1.5, 4.0, 4.8), c["cloak"], top=0.62)
        if "banners" in c:  # four small flags on the back
            for s, lean, z in ((-1, 48, 9), (-1, 18, 11), (1, 18, 11), (1, 48, 9)):
                b = empty("banner", t, (-2.6, s * 0.8, 6.0))
                b.rotation_euler = (math.radians(-s * lean), math.radians(-12), 0)
                prim("cyl", b, (0, 0, z / 2), (0.35, 0.35, z / 2), "#f0c040")
                prim("box", b, (-0.2, s * 1.9, z - 2.4), (0.25, 1.9, 2.2), c["banners"])
        if "peacock" in c:  # tail of a peacock behind the back: colors of the eyes, of their rings and of the feathers
            eye, ring, feather = c["peacock"]
            fan = empty("peacock", t, (-2.8, 0, 4.0))
            fan.rotation_euler = (0, math.radians(-14), 0)
            for a in range(-105, 106, 30):
                y, z = math.sin(math.radians(a)), math.cos(math.radians(a))
                prim("ball", fan, (0, y * 5.5, z * 5.5), (0.4, 1.9, 5.5), feather, rot=(-a, 0, 0))
                prim("ball", fan, (0, y * 10.6, z * 10.6), (0.6, 2.4, 2.4), ring)
                prim("ball", fan, (0, y * 10.8, z * 10.8), (0.9, 1.75, 1.75), eye)
        h = self.head
        prim("ball", h, (0, 0, 2.3), (2.5, 2.45, 2.7), c["skin"])
        for s in (-1, 1):
            prim("ball", h, (2.2, s * 1.15, 2.4), (0.85, 0.75, 0.75), "#201008")
        if c.get("beard"):
            prim("ball", h, (1.3, 0, 0.3), (2.0, 2.1, 2.0), c["beard"])
        if c.get("hair"):
            prim("ball", h, (-0.6, 0, 2.2), (2.4, 2.7, 2.6), c["hair"])
        hat = c["hat"]
        if hat["type"] == "helmet":
            prim("cyl", h, (0, 0, 3.6), (2.9, 2.85, 0.6), hat["rim"])
            prim("cone", h, (0, 0, 5.5), (2.8, 2.75, 1.7), hat["color"], top=0.45)
            prim("cone", h, (0, 0, 7.9), (1.2, 1.2, 1.4), hat["color"], top=0.15)
            prim("box", h, (2.75, 0, 2.7), (0.25, 0.4, 1.0), hat["rim"])
            if "tip" in hat:
                prim("cone", h, (-0.8, 0, 9.4), (1.0, 0.8, 1.3), hat["tip"], rot=(0, -25, 0))
            if "tassel" in hat:  # plume of horsehair on the top
                prim("ball", h, (-0.2, 0, 9.6), (1.5, 1.4, 1.9), hat["tassel"])
                prim("ball", h, (-1.8, 0, 8.6), (1.3, 1.1, 1.5), hat["tassel"])
            if "pheasant" in hat:  # two very long tail feathers, curved backwards
                for s in (-1, 1):
                    for i in range(9):
                        a = math.radians(12 + i * 13)
                        prim("ball", h, (-0.8 - 8 * (1 - math.cos(a)), s * (1.4 + i * 0.45), 6.5 + 8 * math.sin(a)), (1.35, 0.65, 1.35),
                             hat["pheasant"] if i % 2 else "#fff0c0")
            if "aventail" in hat:
                prim("cone", h, (-0.7, 0, 1.2), (2.9, 3.3, 2.2), hat["aventail"], top=0.8)
        elif hat["type"] == "fur":
            prim("cyl", h, (0, 0, 3.9), (3.1, 3.0, 0.9), hat["rim"])
            prim("ball", h, (0, 0, 5.0), (2.6, 2.6, 1.8), hat["color"])
        elif hat["type"] == "hood":
            prim("ball", h, (-0.5, 0, 2.7), (2.9, 2.95, 3.2), hat["color"])
            prim("cone", h, (-2.0, 0, 5.2), (1.6, 1.5, 2.0), hat["color"], rot=(0, -50, 0))
            prim("cone", t, (-0.1, 0, 7.4), (3.0, 3.7, 1.4), hat["color"], top=0.7)
        elif hat["type"] == "band":  # head band, the head stays visible
            prim("cyl", h, (0, 0, 3.7), (2.85, 2.8, 0.75), hat["color"])
        elif hat["type"] == "cone":  # wide straw hat
            prim("cone", h, (0, 0, 4.9), (4.6, 4.5, 1.7), hat["color"], top=0.08)
            prim("cyl", h, (0, 0, 3.3), (4.7, 4.6, 0.3), hat["rim"])
        elif hat["type"] == "knot":  # head scarf with a knot of hair on the top
            prim("cyl", h, (0, 0, 3.7), (2.85, 2.8, 0.9), hat["color"])
            prim("ball", h, (-0.7, 0, 5.9), (1.4, 1.4, 1.5), "#181010")
            prim("cyl", h, (-0.7, 0, 5.2), (1.5, 1.5, 0.4), hat["color"])
        elif hat["type"] == "turban":  # wound cloth, optionally with a jewel and an upright crest above the forehead
            k = hat.get("size", 1)
            prim("ball", h, (-0.2, 0, 4.7), (3.4 * k, 3.5 * k, 1.6 * k), hat["color"])
            prim("ball", h, (-0.4, 0, 6.2), (2.5 * k, 2.6 * k, 1.6 * k), hat["color"])
            if "jewel" in hat:
                prim("ball", h, (3.0 * k, 0, 5.1), (0.8, 1.0, 1.1), hat["jewel"])
            if "crest" in hat:
                prim("ball", h, (1.9 * k, 0, 8.6), (0.7, 1.0, 2.4), hat["crest"], rot=(0, -12, 0))
        elif hat["type"] == "animal":  # head of an animal worn as helmet: muzzle, ears
            prim("ball", h, (-0.2, 0, 4.0), (3.0, 3.0, 2.6), hat["color"])
            prim("ball", h, (2.4, 0, 4.6), (1.7, 1.6, 1.1), hat["rim"])
            for s in (-1, 1):
                prim("cone", h, (-0.4, s * 1.9, 6.6), (0.9, 0.9, 1.2), hat["color"], top=0.2)
        if "plumes" in hat:  # single feathers with dark tips at the back of the head, e.g. their number shows the rank
            n = hat["plumes"]
            fan = empty("plumes", h, (-1.6, 0, 4.0))
            fan.rotation_euler = (0, math.radians(-22), 0)
            for i in range(n):
                a = (i - (n - 1) / 2) * hat.get("spread", 34)
                y, z = math.sin(math.radians(a)), math.cos(math.radians(a))
                size = hat.get("size", 4.6)
                prim("ball", fan, (0, y * size * 0.6, z * size * 0.6), (0.5, hat.get("width", 0.95), size * 0.6), hat.get("plume", "#fffaf0"), rot=(-a, 0, 0))
                prim("ball", fan, (0, y * size * 1.1, z * size * 1.1), (0.6, hat.get("width", 0.95), size * 0.24), hat.get("plume_tip", "#282020"), rot=(-a, 0, 0))
        if "trail" in hat:  # feathers of a war bonnet along the whole back down to the feet
            self.cloak = empty("trail", t, (-2.0, 0, 8.6))
            prim("box", self.cloak, (-0.9, 0, -7.0), (0.35, 0.9, 7.4), hat["trail"])
            for i in range(8):
                for s in (-1, 1):
                    z = -0.6 - i * 1.9
                    prim("ball", self.cloak, (-1.1, s * 2.1, z), (0.4, 1.9, 0.72), hat.get("plume", "#fffaf0"), rot=(s * -20, 0, 0))
                    prim("ball", self.cloak, (-1.1, s * 3.9, z - 0.6), (0.45, 0.75, 0.7), hat.get("plume_tip", "#282020"))
        if "braids" in c:
            for s in (-1, 1):
                prim("cyl", h, (0.9, s * 2.4, -0.6), (0.75, 0.75, 2.4), c["braids"])
        if "feathers" in hat:  # fan of feathers across the head: colors from the outside to the inside
            fan = empty("fan", h, (-1.0, 0, 4.2))
            fan.rotation_euler = (0, math.radians(-18), 0)
            size = hat.get("size", 5.0)
            for a in range(-60, 61, 20):
                for n, col in enumerate(hat["feathers"]):
                    length = size * (1 - n / len(hat["feathers"]))
                    y, z = math.sin(math.radians(a)), math.cos(math.radians(a))
                    prim("ball", fan, (n * 0.25, y * length * 0.6, z * length * 0.6), (0.5 + n * 0.1, 1.15, length * 0.62), col, rot=(-a, 0, 0))
        self.arms, self.legs = {}, {}
        for side, s in (("R", -1), ("L", 1)):
            sh = empty("sh" + side, t, (0, s * 3.4, 6.7))
            el = empty("el" + side, sh, (0, 0, -self.UP))
            prim("cyl", sh, (0, 0, -self.UP / 2), (1.15, 1.15, self.UP / 2 + 0.3), c["sleeve"])
            prim("ball", sh, (0, 0, 0), (1.35, 1.35, 1.35), c.get("shoulders", c["sleeve"]))
            prim("cyl", el, (0, 0, -self.LO / 2), (1.0, 1.0, self.LO / 2), c.get("forearm", c["sleeve"]))
            hand = empty("hand" + side, el, (0, 0, -self.LO))
            prim("ball", hand, (0, 0, 0), (1.1, 1.1, 1.1), c["skin"])
            self.arms[side] = (sh, el, hand)
            hip = empty("hip" + side, self.pelvis, (0, s * 1.5, 0))
            kn = empty("kn" + side, hip, (0, 0, -self.LEG))
            if "loincloth" in c and side == "R":
                prim("box", self.pelvis, (2.6, 0, -2.6), (0.35, 1.3, 2.0), c["loincloth"])
            prim("cyl", hip, (0, 0, -self.LEG / 2), (1.45, 1.4, self.LEG / 2 + 0.4), c["trousers"])
            prim("cyl", kn, (0, 0, -self.LEG / 2 + 0.1), (1.3, 1.3, self.LEG / 2), c["boots"])
            prim("ball", kn, (0.8, 0, -self.LEG + 0.7), (1.9, 1.15, 0.8), c["boots"])
            self.legs[side] = (hip, kn)
        self.weapon(c["weapon"])
        self.shield = None
        if "shield" in c:
            sd = c["shield"]
            self.shield = empty("shield", self.arms["L"][1], (0, 0, -self.LO + 0.4))
            shape, big = ("kite", (0.35, 3.0, 5.0)) if sd["type"] == "kite" else ("ball", (0.5, 3.6, 3.6))
            prim(shape, self.shield, (-0.4, 1.2, 0), (big[0], big[1], big[2]), "#5a3a1c")
            prim(shape, self.shield, (0, 1.2, 0), (big[0], big[1] * 1.15, big[2] * 1.12), sd["rim"])
            prim(shape, self.shield, (0.35, 1.2, 0), big, sd["color"])
            if "studs" in sd:  # four studs instead of one boss
                for y, z in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
                    prim("ball", self.shield, (0.8, 1.2 + y * 1.4, z * 1.4), (0.5, 0.75, 0.75), sd["studs"])
            else:
                prim("ball", self.shield, (0.8, 1.2, 0.4), (0.6, 1.1, 1.1), sd["boss"])

    def weapon(self, w):
        hd = self.wpn = empty("wpn", self.arms["R"][2], (0, 0, 0))
        steel, wood = "#e8eef4", "#8a5a28"
        rx = (0, 90, 0)
        if w == "sword":
            prim("box", hd, (5.8, 0, 0), (4.6, 0.32, 0.55), steel)
            prim("box", hd, (1.3, 0, 0), (0.35, 0.5, 1.5), "#d8a830")
            prim("ball", hd, (-1.2, 0, 0), (0.6, 0.6, 0.6), "#d8a830")
        elif w == "macuahuitl":  # wooden sword with blades of obsidian
            prim("box", hd, (4.9, 0, 0), (3.9, 0.35, 0.95), wood)
            for s in (-1, 1):
                prim("box", hd, (5.4, 0, s * 1.15), (3.2, 0.3, 0.4), "#e8f0f0")
        elif w == "dao":  # broad sabre
            prim("box", hd, (4.2, 0, 0), (3.0, 0.32, 0.75), steel)
            prim("box", hd, (7.4, 0, 0.35), (1.3, 0.32, 0.9), steel, rot=(0, -14, 0))
            prim("cyl", hd, (0.9, 0, 0), (0.9, 0.9, 0.25), "#d8a830", rot=rx)
            prim("box", hd, (-1.6, 0, -0.6), (0.7, 0.35, 0.9), "#e02818")
        elif w == "talwar":  # slim, strongly curved sabre
            for i in range(6):
                a = math.radians(i * 9)
                prim("box", hd, (1.8 + 9 * math.sin(a), 0, 9 * (1 - math.cos(a))), (0.95, 0.32, 0.6 - i * 0.04), steel, rot=(0, -i * 9, 0))
            prim("box", hd, (0.9, 0, 0), (0.3, 0.5, 1.4), "#d8a830")
            prim("ball", hd, (-1.2, 0, 0), (0.5, 0.9, 0.9), "#d8a830")
        elif w == "gada":  # mace with a big round head
            prim("cyl", hd, (2.6, 0, 0), (0.5, 0.5, 4.2), wood, rot=rx)
            prim("ball", hd, (7.2, 0, 0), (2.1, 1.9, 1.9), "#f0c040")
            prim("cone", hd, (9.6, 0, 0), (0.6, 0.6, 0.9), "#fff0a0", rot=rx)
        elif w == "glaive":  # long shaft with a broad curved blade
            prim("cyl", hd, (1.0, 0, 0), (0.45, 0.45, 7.0), "#a03020", rot=rx)
            prim("box", hd, (9.4, 0, 0.3), (2.0, 0.32, 1.15), steel)
            prim("box", hd, (11.6, 0, 0.9), (1.1, 0.32, 0.8), steel, rot=(0, -28, 0))
            prim("ball", hd, (7.4, 0, -0.6), (0.7, 0.7, 1.0), "#e02818")
        elif w == "axe":
            prim("cyl", hd, (2.6, 0, 0), (0.45, 0.45, 4.4), wood, rot=rx)
            prim("box", hd, (6.0, 0, -1.4), (1.1, 0.35, 1.5), steel)
        elif w == "spear":
            prim("cyl", hd, (1.5, 0, 0), (0.42, 0.42, 8.5), wood, rot=rx)
            prim("cone", hd, (11.2, 0, 0), (0.95, 0.5, 1.9), steel, rot=rx)
        elif w == "bow":
            for s in (-1, 1):
                prim("cyl", hd, (s * 2.0, 0, 0.5), (0.4, 0.4, 2.3), wood, rot=(0, 90 + s * 22, 0))

    def pose(self, p, angle):
        """p: angles in degrees, positive = forward. sw = absolute elevation of the weapon."""
        g = lambda k, d=0: p.get(k, d)
        fwd = lambda a: -math.radians(a)
        crouch = g("crouch")  # knee bend angle, lowers the pelvis
        drop = 2 * self.LEG * (1 - math.cos(math.radians(crouch)))
        self.root.rotation_euler = (0, 0, math.radians(angle))
        d = Matrix.Rotation(math.radians(angle), 3, "Z") @ Vector((g("x"), 0, 0))
        self.root.location = (d.x, d.y, g("z"))
        self.pelvis.location.z = 8.4 - drop
        self.torso.rotation_euler = (0, math.radians(g("lean")), math.radians(g("twist")))
        self.head.rotation_euler = (0, math.radians(-g("lean") * 0.6), 0)
        if self.cloak:
            self.cloak.rotation_euler = (0, math.radians(g("cloak", 8)), 0)
        for side, (hip, kn) in self.legs.items():
            a = g("hip" + side) + crouch
            hip.rotation_euler = (0, fwd(a), 0)
            kn.rotation_euler = (0, fwd(-g("knee" + side) - 2 * crouch), 0)
        for side, (sh, el, _) in self.arms.items():
            s = 1 if side == "L" else -1
            sh.rotation_euler = (math.radians(s * g("out" + side, 8)), fwd(g("sh" + side)), 0)
            el.rotation_euler = (0, fwd(g("el" + side)), 0)
        total = g("shR") + g("elR") - g("lean")
        self.wpn.rotation_euler = (0, fwd(g("sw", 20) - total), 0)
        if self.shield:  # keep the shield upright and turned to the enemy
            self.shield.rotation_euler = (0, -fwd(g("shL") + g("elL") - g("lean") + g("tilt")), math.radians(g("shieldyaw", 25)))


def lerp_keys(keys, t):
    ts = sorted(keys)
    a = max([k for k in ts if k <= t], default=ts[0])
    b = min([k for k in ts if k >= t], default=ts[-1])
    f = 0 if a == b else (t - a) / (b - a)
    names = set(keys[a]) | set(keys[b])
    dflt = {"sw": 20, "outR": 8, "outL": 8, "cloak": 8, "shieldyaw": 25}
    return {n: keys[a].get(n, dflt.get(n, 0)) * (1 - f) + keys[b].get(n, dflt.get(n, 0)) * f for n in names}


STAND = dict(shR=15, elR=45, sw=25, shL=25, elL=60, hipR=-8, hipL=10)


def walk(c, i):
    ph = 2 * math.pi * i / 8
    s, k = math.sin(ph), math.cos(ph)
    long = c["weapon"] in ("spear", "glaive")
    p = dict(hipR=42 * s, hipL=-42 * s, kneeR=10 + 38 * max(0, k), kneeL=10 + 38 * max(0, -k), z=0.8 * abs(k), lean=6,
             shR=-24 * s + 10, elR=45, sw=82 if long else 60 + 10 * s, shL=(24 * s if "shield" not in c else 20), elL=50, cloak=14 + 6 * abs(s))
    if c["weapon"] == "bow":
        p["sw"] = 90
    return p


def attack(c, i):
    w = c["weapon"]
    if w == "spear":
        keys = {0: STAND | dict(sw=8), 2: dict(STAND, shR=-45, elR=95, sw=6, lean=-8, twist=-25, x=-1), 3: dict(STAND, shR=10, elR=70, sw=3, x=1.5),
                4: dict(STAND, shR=72, elR=8, sw=0, lean=16, twist=25, x=4.5, hipL=32, hipR=-28), 5: dict(STAND, shR=65, elR=15, sw=0, lean=14, twist=20, x=4, hipL=30, hipR=-25), 7: STAND | dict(sw=8)}
    elif c.get("leap"):  # Hit moment of generals is frame 6
        keys = {0: STAND, 1: dict(STAND, shR=90, elR=50, sw=110, crouch=25), 3: dict(STAND, shR=150, elR=40, sw=140, z=4, x=2, hipL=40, hipR=-30, kneeR=50, cloak=35),
                4: dict(STAND, shR=165, elR=20, sw=120, z=6, x=5, hipL=45, hipR=-20, kneeR=60, kneeL=40, cloak=50), 6: dict(STAND, shR=70, elR=5, sw=-15, z=1, x=8, lean=22, hipL=40, hipR=-35, cloak=45),
                7: dict(STAND, shR=40, elR=20, sw=-10, x=4, lean=10, crouch=15, cloak=20)}
    else:
        keys = {0: STAND, 1: dict(STAND, shR=80, elR=60, sw=80, twist=-10), 2: dict(STAND, shR=140, elR=55, sw=145, lean=-8, twist=-20, x=-1), 3: dict(STAND, shR=145, elR=25, sw=95, lean=5, x=2, hipL=30, hipR=-20),
                4: dict(STAND, shR=80, elR=8, sw=5, lean=20, twist=20, x=4.5, hipL=36, hipR=-30), 5: dict(STAND, shR=50, elR=5, sw=-30, lean=22, twist=20, x=4.5, hipL=34, hipR=-30), 7: dict(STAND, x=1)}
    return lerp_keys(keys, i)


def defend(c, kind, i):
    # All defences start in the normal stance: frame 0 is also used for standing
    if kind == 0:  # parry with weapon and shield
        hold = dict(STAND, shR=75, elR=50, sw=78, shL=75, elL=35, lean=-6, x=-1, shieldyaw=0, hipR=-18, hipL=14)
        keys = {0: STAND, 3: hold, 6: hold, 7: STAND}
    elif kind == 1 and "shield" in c:  # crouch behind the shield
        hold = dict(STAND, crouch=38, shL=80, elL=30, shieldyaw=0, lean=12, shR=-20, elR=60, sw=30)
        keys = {0: STAND, 3: hold, 5: hold, 7: STAND}
    elif kind == 1:  # lean back
        hold = dict(STAND, lean=-32, x=-3.5, hipL=28, hipR=-22, shR=-20, elR=30, sw=0, shL=40, elL=30, cloak=25)
        keys = {0: STAND, 3: hold, 5: hold, 7: STAND}
    elif c.get("leap"):  # jump over the blow
        keys = {0: STAND, 1: dict(STAND, crouch=30), 3: dict(STAND, z=6, hipL=55, kneeL=80, hipR=35, kneeR=80, cloak=45, shR=60, sw=60), 4: dict(STAND, z=7, hipL=55, kneeL=85, hipR=35, kneeR=85, cloak=55, shR=60, sw=60),
                6: dict(STAND, crouch=25, cloak=25), 7: STAND}
    else:  # duck
        hold = dict(STAND, crouch=55, lean=30, shR=-10, elR=40, sw=10, x=-1)
        keys = {0: STAND, 3: hold, 5: hold, 7: STAND}
    return lerp_keys(keys, i)


def render(fig, pose, angle, name):
    fig.pose(pose, angle)
    scene.render.filepath = os.path.join(out, name)
    bpy.ops.render.render(write_still=True)


for fname, c in FIGS.items():
    if flt and flt not in fname:
        continue
    reset()
    mats.clear()
    fig = Figure(c)
    # Order of libsiedler2::ImgDir: E, SE, SW, W, NW, NE
    for d, ang in enumerate((0, -60, -120, 180, 120, 60)):
        for i in range(8):
            render(fig, walk(c, i), ang, f"{fname}_walk_{d}_{i}.png")
    if fname == "scout":
        continue
    for d, ang in enumerate((-12, 192)):  # left fighter looks right, right one looks left; slightly turned to the viewer
        for i in range(8):
            render(fig, attack(c, i), ang, f"{fname}_attack_{d}_{i}.png")
            for k in range(3):
                render(fig, defend(c, k, i), ang, f"{fname}_defend{k}_{d}_{i}.png")
