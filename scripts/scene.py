"""Blender back end for build.py. Only runs inside a fresh background process."""

import contextlib, sys, json, runpy, bpy, bmesh, numpy as np
from pathlib import Path
from collections import Counter
from math import pi, radians, sin, cos
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

if not bpy.app.background:
    raise RuntimeError("Use build.py in a terminal")
w, out = [Path(x) for x in sys.argv[sys.argv.index("--") + 1 :]]
g, opts, report = json.loads((w / "input.json").read_text(encoding="utf-8"))
name = opts["name"]
draft = opts["draft"]
clay = opts["clay"]


def add(c, o):
    c.objects.link(o)
    return o


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.render.fps = 30
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGB"
sc.cycles.use_denoising = True
sc.cycles.samples = 16
sc.cycles.max_bounces = 4
sc.cycles.volume_bounces = 1
sc.cycles.transparent_max_bounces = 6
sc.cycles.volume_step_rate = 2.3
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
device_tools = runpy.run_path(str(Path(__file__).with_name("render_device.py")))
report["requested_device"] = opts["device"]
report["render_device"] = device_tools["select_device"](bpy.context, opts["device"])
print("Cycles device", report["render_device"], flush=True)


def render_still():
    device_tools["render_still"](bpy.ops.render.render, sc, report)


def group(title):
    c = bpy.data.collections.new(title)
    sc.collection.children.link(c)
    return c


unit = group("01   |   " + name)
effects = group("02   |   FX")
studio = group("03   |   LIGHTS & CAMERAS")
me = bpy.data.meshes.new(name + " armor")
me.from_pydata(g["verts"], [], g["faces"])
me.update()
ob = add(unit, bpy.data.objects.new(name, me))
if not clay:
    uv = np.load(w / "uv.npy")
    me.uv_layers.new(name="Unique UVs").data.foreach_set("uv", np.ascontiguousarray(uv.flatten(), "f"))
me.polygons.foreach_set("use_smooth", np.array(g["issmooth"], dtype=bool))
regions = list(dict.fromkeys(g["groups"]))
report["part_counts"] = dict(Counter(part[0] for part in g["components"]))
ob["Parts"] = "  ".join(str(i) + " " + n for i, n in enumerate(regions))
me.attributes.new("Panel ID", "INT", "FACE").data.foreach_set(
    "value", np.array([regions.index(k) for k in g["groups"]], dtype="i")
)
b = bmesh.new()
b.from_mesh(me)

report["bad_edges"] = sum(not e.is_manifold or not e.is_contiguous for e in b.edges)
report["degenerate_faces"] = sum(f.calc_area() < 1e-9 for f in b.faces)
report["loose_vertices"] = sum(not v.link_faces for v in b.verts)
report["inward_shells"] = []
for idx, (label, start, count, first, total) in enumerate(g["components"]):
    v = np.asarray(g["verts"][start:start+count])
    faces = np.asarray(g["faces"][first:first+total]) - start
    a, c, d = (v[faces] - v.mean(axis=0)).transpose(1, 0, 2)
    if np.einsum("ij,ij->", a, np.cross(c, d)) <= 0:
        report["inward_shells"].append([idx, label])
if not clay:
    report["uv_in_bounds"] = bool(np.isfinite(uv).all() and uv.min() >= 0 and uv.max() <= 1)
    report["uv_layers"] = len(me.uv_layers)
b.free()
if report["bad_edges"] or report["degenerate_faces"]:
    raise ValueError(
        f"Check the winding and ring radii. {report['bad_edges']} bad edges and {report['degenerate_faces']} degenerate faces."
    )


def audit(V):
    F = g["faces"]
    ids = np.array([q for q, (_, _, _, _, nf) in enumerate(g["components"]) for _ in range(nf)])
    tree = BVHTree.FromPolygons(V, F, all_triangles=True, epsilon=0)
    graph = [set() for _ in g["components"]]
    bad = set()
    for i, j in tree.overlap(tree):
        if j <= i:
            continue
        p = int(ids[i])
        q = int(ids[j])
        if p == q:
            if not set(F[i]) & set(F[j]):
                bad.add((p, g["components"][p][0]))
        else:
            graph[p].add(q)
            graph[q].add(p)
    parts = []
    seen = set()
    for i in range(len(graph)):
        if i in seen:
            continue
        Q = {i}
        cl = set()
        while Q:
            v = Q.pop()
            if v in cl:
                continue
            cl.add(v)
            Q.update(graph[v] - cl)
        seen.update(cl)
        parts.append(cl)

    report["self_intersections"] = sorted(bad)
    parts.sort(key=len, reverse=True)
    report["contact_islands"] = [len(cl) for cl in parts]
    report["inspect_shells"] = [f"{i} {g['components'][i][0]}" for cl in parts[1:] for i in sorted(cl)]


audit(g["verts"])
mat = bpy.data.materials.new("Study clay" if clay else name + " • baked")
me.materials.append(mat)
mat.use_nodes = True
nt = mat.node_tree
p = nt.nodes.get("Principled BSDF")
p.inputs["Emission Strength"].default_value = 0.0 if clay else 1.93
maps = [("Color", "Base Color"), ("Metal", "Metallic"), ("Roughness", "Roughness"), ("Light", "Emission Color")]
if clay:
    p.inputs["Base Color"].default_value = (0.44, 0.44, 0.44, 1)
    p.inputs["Roughness"].default_value = 0.9
for j, (n, sock) in enumerate([] if clay else maps):
    a = nt.nodes.new("ShaderNodeTexImage")
    a.location = (-550, 385 - j * 320)
    a.label = n
    a.image = bpy.data.images.load(str(out / "textures" / (n + ".png")))
    if n in ["Metal", "Roughness"]:
        a.image.colorspace_settings.name = "Non-Color"
    nt.links.new(a.outputs["Color"], p.inputs[sock])

rig = None
if g["bones"]:
    arm = bpy.data.armatures.new(name + " skeleton")
    rig = add(unit, bpy.data.objects.new(name + " Rig", arm))
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    rig.show_in_front = True
    arm.display_type = "OCTAHEDRAL"
    V = Vector
    bones = g["bones"]
    bpy.ops.object.mode_set(mode="EDIT")
    for n, (h, t, parent) in bones.items():
        b = arm.edit_bones.new(n)
        b.head = h
        b.tail = t
        if parent:
            b.parent = arm.edit_bones[parent]
        b.use_deform = n in g["bind"]
        b.align_roll(V((0, 1, 0)) if abs(b.vector.normalized().z) > 0.88 else V((0, 0, 1)))
    bpy.ops.object.mode_set(mode="OBJECT")
    ob.parent = rig
    for n in dict.fromkeys(g["bind"]):
        vg = ob.vertex_groups.new(name=n)
        vg.add([i for i, nn in enumerate(g["bind"]) if nn == n], 1.0, "REPLACE")
    mod = ob.modifiers.new("Mechanical skin", "ARMATURE")
    mod.object = rig
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    rig.animation_data_create()
    if any(len(v.groups) != 1 or v.groups[0].weight < 0.99999 for v in me.vertices):
        raise ValueError("Invalid binding")
    report["max_influences"] = 1
asset_objs = [ob, rig] if rig else [ob]


def select_body():
    for x in bpy.context.selected_objects:
        x.select_set(False)
    for x in asset_objs:
        x.select_set(True)
    bpy.context.view_layer.objects.active = rig or ob
    bpy.context.view_layer.update()


select_body()
glb = out / (name + ".glb")
if opts["glb"]:
    bpy.ops.export_scene.gltf(
        filepath=str(glb),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_texcoords=True,
        export_normals=True,
        export_tangents=True,
        export_animations=False,
        export_skins=True,
        export_yup=True,
        export_def_bones=False,
        export_rest_position_armature=True,
        export_current_frame=False,
        export_influence_nb=4,
    )
if opts["motion"]:
    runpy.run_path(opts["motion"])["animate"](rig, ob, sc, effects)
    sc.frame_set(sc.frame_start)
select_body()
report["blender"] = bpy.app.version_string
report["actions"] = {act.name: [int(t) for t in act.frame_range] for act in bpy.data.actions}
report["blender_bones"] = len(rig.data.bones) if rig else 0


# Fit the studio to the actual evaluated silhouette, including tilted tails.
def coords(mesh):
    obj = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return np.array([list(obj.matrix_world @ v.co) for v in obj.data.vertices])


pts = coords(ob)
lo = pts.min(axis=0)
hi = pts.max(axis=0)
center = (lo + hi) / 2
extent = max(hi - lo)
scale = float(extent / 10.0)
origin = Vector((float(center[0]), float(center[1]), float(lo[2])))
# neutral studio and floor
sc.world = bpy.data.worlds.new("Harbor fog")
sc.world.use_nodes = True
nt = sc.world.node_tree
bg = nt.nodes.get("Background")
bg.inputs[0].default_value = (0.36, 0.51, 0.64, 1)
bg.inputs[1].default_value = 0.46


def node(n, xy):
    a = nt.nodes.new(n)
    a.location = xy
    return a


m = node("ShaderNodeMixShader", (366, 0))
z = node("ShaderNodeLightPath", (-260, 382))
nt.links.new(z.outputs[0], m.inputs[0])
nt.links.new(bg.outputs[0], m.inputs[1])
img = node("ShaderNodeBackground", (-40, -238))
nt.links.new(img.outputs[0], m.inputs[2])
o = nt.nodes.get("World Output")
o.location = (620, 0)
nt.links.new(m.outputs[0], o.inputs[0])
tc = node("ShaderNodeTexCoord", (-970, -277))
q = node("ShaderNodeSeparateXYZ", (-733, -277))
nt.links.new(tc.outputs["Window"], q.inputs[0])
a = node("ShaderNodeValToRGB", (-450, -277))
nt.links.new(q.outputs[1], a.inputs[0])
nt.links.new(a.outputs[0], img.inputs[0])
a.color_ramp.elements[0].color = (0.14, 0.26, 0.34, 1)
a.color_ramp.elements[1].color = (0.008, 0.019, 0.045, 1)


def light(n, c, d, pow, size, col):
    c = Vector(c) * scale + origin
    d = Vector(d) * scale + origin
    # A panel that cuts through the body lights one side of the cut only: slide it back, same brightness.
    aim = (d - c).normalized()
    near = min(aim.dot(v.co - c) for v in me.vertices)
    if near < 0.3 * scale:
        reach = (d - c).length
        flat = Vector((aim.x, aim.y, 0))
        c -= flat * ((0.3 * scale - near) / flat.length_squared)
        pow *= ((d - c).length / reach) ** 2
        aim = (d - c).normalized()
        assert min(aim.dot(v.co - c) for v in me.vertices) > 0, f"{n} light still cuts the body"
    pow *= scale * scale
    size *= scale
    dta = bpy.data.lights.new(n, "AREA")
    dta.energy = pow
    dta.color = col
    dta.shape = "DISK"
    dta.size = size
    o = add(studio, bpy.data.objects.new(n, dta))
    o.location = c
    o.rotation_euler = (Vector(d) - Vector(c)).to_track_quat("-Z", "Y").to_euler()


light("Key", (-6, -9, 14), (0, 0, 6), 2035, 6.4, (1, 0.812, 0.62))
light("Softbox", (6, -8, 9), (0, -1, 6), 980, 6, (0.64, 0.85, 1))
light("Brass rim", (-4, 4, 11), (0, 0, 7), 2980, 5, (1, 0.53, 0.21))
light("Blue rim", (4, 3, 10), (0, 0, 7), 1340, 4, (0.36, 0.68, 1))
light("Bounce", (1, -4, 1), (0, 0, 4), 208, 4, (0.99, 0.70, 0.47))
# seamless curved stage from horizon behind figure
v = []
faces = []
for i, (y, z) in enumerate(
    [(-70, -0.008), (1.8, -0.008), (3, -0.008), (4, -0.008)]
    + [(4 + 6 * sin(j * pi / 32), 6 - 6 * cos(j * pi / 32)) for j in range(1, 17)]
    + [(10, 65)]
):
    v.extend([(-100, y, z), (100, y, z)])
    if i:
        faces.append((2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i))
floor = bpy.data.meshes.new("Cyclorama")
floor.from_pydata(v, [], faces)
fl = add(studio, bpy.data.objects.new("Backdrop", floor))
for p in floor.polygons:
    p.use_smooth = True
mt = bpy.data.materials.new("Slate blue")
mt.use_nodes = True
floor.materials.append(mt)
p = mt.node_tree.nodes["Principled BSDF"]
p.inputs["Base Color"].default_value = (0.028, 0.056, 0.083, 1)
p.inputs["Roughness"].default_value = 0.65
p.inputs["Metallic"].default_value = 0.21

fl.location = origin
fl.scale = (scale,) * 3
if clay:
    fl.hide_render = True
    sc.render.film_transparent = True
    sc.render.image_settings.color_mode = "RGBA"
    bg.inputs[0].default_value = (0.65, 0.65, 0.65, 1)
    for lamp in studio.objects:
        if lamp.type == "LIGHT":
            lamp.data.color = (1, 1, 1)
            lamp.data.energy *= 0.62 if lamp.name in ("Key", "Softbox") else 0.16


@contextlib.contextmanager
def even_light(fill=False):
    """White review light without the display curve, so colors compare directly with the sheet.
    The sheen is off, since it greys every color. fill adds the flat, shadowless light of a turnaround.
    The saved studio is restored."""
    sheen = [n.inputs["Specular IOR Level"] for m in bpy.data.materials if m.use_nodes
             for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]
    shine = [s.default_value for s in sheen]
    lamps = [(o.data, o.data.color.copy(), o.data.energy) for o in studio.objects if o.type == "LIGHT"]
    world = bg.inputs[0].default_value[:], bg.inputs[1].default_value
    settings = sc.view_settings
    previous = settings.view_transform, settings.look, fl.hide_render
    backdrop = [stop.color[:] for stop in a.color_ramp.elements]
    try:
        fl.hide_render = True
        settings.look = "None"
        settings.view_transform = "Standard"
        for s in sheen:
            s.default_value = 0
        for data, _, energy in lamps:
            data.color = (1, 1, 1)
            data.energy = energy * (.07 if fill else .30)
        bg.inputs[0].default_value = (1, 1, 1, 1)
        bg.inputs[1].default_value = .88 if fill else .45
        for stop in a.color_ramp.elements:
            stop.color = (.72, .72, .72, 1)
        yield
    finally:
        settings.view_transform, settings.look, fl.hide_render = previous
        for s, value in zip(sheen, shine):
            s.default_value = value
        for data, color, energy in lamps:
            data.color, data.energy = color, energy
        bg.inputs[0].default_value, bg.inputs[1].default_value = world
        for stop, color in zip(a.color_ramp.elements, backdrop):
            stop.color = color


def camera(label, yaw, pitch, ortho=False):
    y = radians(yaw)
    a = radians(pitch)
    axis = Vector((sin(y) * cos(a), -cos(y) * cos(a), sin(a)))
    if abs(pitch) == 90 and yaw == 0:
        # Keep the nose down at both poles, matching the fit.py projections.
        rot = Quaternion() if pitch > 0 else Quaternion((0, 0, 1, 0))
    else:
        rot = (-axis).to_track_quat("-Z", "Y")
    basis = np.array(rot.to_matrix())
    local = (pts - center) @ basis
    data = bpy.data.cameras.new(label)
    obj = add(studio, bpy.data.objects.new(label, data))
    data.lens = opts["lens"] or 56
    target = 0.82
    if ortho:
        data.type = "ORTHO"
        data.ortho_scale = max(extent, *np.ptp(local[:, :2], axis=0)) / target
        distance = 3 * extent
        offset = (local.max(axis=0) + local.min(axis=0)) / 2
    else:
        tangent = data.sensor_width / (2 * data.lens)
        offset = np.zeros(3)
        for _ in range(5):
            distance = np.max(np.abs(local[:, :2] - offset[:2]) / (tangent * target) + local[:, 2:3])
            projected = (local[:, :2] - offset[:2]) / (distance - local[:, 2:3])
            offset[:2] += (projected.max(axis=0) + projected.min(axis=0)) * 0.5 * distance
    obj.location = Vector(center) + rot @ Vector((float(offset[0]), float(offset[1]), float(distance)))
    obj.rotation_euler = rot.to_euler()
    return obj


projections = {"faces": np.asarray(g["faces"], dtype=np.int32)}


def measurements(cam, res, stem):
    # Pixel edges start at (0, 0) in the top left. Project the evaluated
    # geometry and supplied world points through the actual render camera.
    bpy.context.view_layer.update()
    proj = cam.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=res, y=res)
    matrix = np.array(proj @ cam.matrix_world.inverted())
    def project(xyz):
        clip = np.column_stack((xyz, np.ones(len(xyz)))) @ matrix.T
        if np.any(clip[:, 3] <= 0):
            raise ValueError("Point behind camera. Check LANDMARKS and camera settings.")
        return (clip[:, :2] / clip[:, 3:] * [1, -1] + 1) * (res / 2)
    xy = project(pts)
    projections[stem] = xy.astype(np.float32)
    labels = opts["landmarks"]
    marks = dict(zip(labels, project(list(labels.values())).round(3).tolist())) if labels else {}
    return dict(size=[res, res], bounds=np.r_[xy.min(0), xy.max(0)].round(3).tolist(),
                points=marks, lens_mm=0 if cam.data.type == "ORTHO" else cam.data.lens)


def shoot(camera, yaw, stem, res):
    fl.rotation_euler.z = radians(yaw)
    sc.camera = camera
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.cycles.samples = 4 if clay else 5 if draft else (28 if stem == "Preview" else 12)
    report.setdefault("views", {})[stem] = measurements(camera, res, stem)
    sc.render.filepath = str(out / (stem + ".png"))
    # The floor would conceal the underside. Preserve the clay/portrait setup.
    previous = fl.hide_render
    try:
        if stem == "Bottom":
            fl.hide_render = True
        render_still()
    finally:
        fl.hide_render = previous


if opts["views"]:
    view_size = 512 if clay else 448 if draft else 840
    for title, yaw, pitch in [("Front", 0, 0), ("Side", 90, 0), ("Opposite", -90, 0),
                              ("Back", 180, 0), ("Top", 0, 90), ("Bottom", 0, -90)]:
        with contextlib.nullcontext() if clay else even_light(fill=True):
            shoot(camera(title, yaw, pitch, True), yaw, title, view_size)
hero = camera("Portrait", opts["yaw"], opts["pitch"], opts["lens"] == 0)
shoot(hero, opts["yaw"], "Preview", opts["preview"] if clay or draft else 1200)
np.savez_compressed(out / "projections.npz", **projections)


def review_renders():
    # Temporary neutral lighting and close-ups. Do not change the saved studio.
    previous = (sc.camera, sc.render.filepath, sc.render.resolution_x, sc.cycles.samples)
    tmp = None
    try:
        sc.render.resolution_x = sc.render.resolution_y = opts["preview"] if draft else 960
        sc.cycles.samples = 5 if draft else 12
        def capture(stem):
            sc.render.filepath = str(out / (stem + ".png"))
            render_still()
        capture("Neutral")
        if opts["review_focus"]:
            x, y, z, width = opts["review_focus"]
            tmp = camera("Review", 0, 0, True)
            sc.camera = tmp
            tmp.data.ortho_scale = width
            for label, angle in [("FaceFront", 0), ("Face", 43)]:
                axis = Vector((sin(radians(angle)), -cos(radians(angle)), 0.08)).normalized()
                tmp.location = Vector((x, y, z)) + axis * (3 * extent)
                tmp.rotation_euler = (-axis).to_track_quat("-Z", "Y").to_euler()
                capture(label)
    finally:
        sc.camera, sc.render.filepath, res, sc.cycles.samples = previous
        sc.render.resolution_x = sc.render.resolution_y = res
        if tmp:
            data = tmp.data
            bpy.data.objects.remove(tmp, do_unlink=True)
            bpy.data.cameras.remove(data)


if opts["views"] and not clay:
    with even_light():
        review_renders()


def save_and_verify():
    sc.render.filepath = "//renders/" + name + "_"
    for o in studio.objects:
        o.hide_select = True
        if o.type == "CAMERA" and o != hero:
            o.hide_set(True)
    select_body()
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == "VIEW_3D":
                sp = area.spaces.active
                sp.overlay.show_overlays = False
                sp.shading.type = "MATERIAL"
                sp.shading.use_scene_lights = True
                sp.shading.use_scene_world = True
                sp.camera = hero
                sp.region_3d.view_location = Vector(center)
                sp.region_3d.view_distance = extent * 1.9
                sp.region_3d.view_rotation = hero.rotation_euler.to_quaternion()
                sp.region_3d.view_perspective = "CAMERA"
                sp.region_3d.view_camera_zoom = 9
    bpy.ops.file.pack_all()
    blend = out / (name + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), relative_remap=True)
    bpy.ops.wm.open_mainfile(filepath=str(blend), load_ui=False)
    body = bpy.data.objects[name]
    report["material_count"] = len(body.data.materials)
    report["scale_applied"] = all(abs(s-1) < 1e-5 for s in body.scale)
    textures = [node.image for node in body.data.materials[0].node_tree.nodes if node.type == "TEX_IMAGE"]
    assert len(textures) == 4 and all(img.packed_file for img in textures)
    assert len(body.data.polygons) == len(g["faces"]) and len(body.data.uv_layers) == 1
    assert sorted(report["actions"]) == sorted(act.name for act in bpy.data.actions)
    report["packed_images"] = sorted(img.name for img in textures)
    if g["bones"]:
        arm = body.find_armature()
        assert len(arm.data.bones) == report["blender_bones"]
        assert all(len(v.groups) == 1 for v in body.data.vertices)
    if opts["glb"]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(glb))
        displays = {b.custom_shape for a in bpy.data.objects if a.type == "ARMATURE" for b in a.pose.bones}
        meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and o not in displays]
        assert len(meshes) == 1
        mesh = meshes[0].data
        mesh.calc_loop_triangles()
        assert len(mesh.loop_triangles) == len(g["faces"]) and len(mesh.uv_layers) == 1
        if g["bones"]:
            rigged = meshes[0].find_armature()
            assert rigged and set(rigged.data.bones.keys()) == set(g["bones"])
            assert all(len(v.groups) == 1 and v.groups[0].weight > 0.9999 for v in mesh.vertices)
        report["glb_rest_pose_reimport"] = True


if not clay:
    save_and_verify()
(out / "checks.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("Diagnostics only, quality unreviewed", name, report["contact_islands"], report["actions"], flush=True)
