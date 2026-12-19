"""Optional Blender action hook for guardian.py. Its proportions and feet are specific to this biped."""

from math import pi, sin, cos, radians, sqrt
import math
import bpy
import bmesh
from mathutils import Vector, Quaternion


def add(c, o):
    c.objects.link(o)
    return o


def animate(rig, ob, sc, effects):
    arm = rig.data
    bones = {
        b.name: [tuple(b.head_local), tuple(b.tail_local), b.parent.name if b.parent else None]
        for b in arm.bones
    }
    if not {"Vent.L", "Vent.R", "Pelvis", "Toe.L", "Toe.R"} <= bones.keys():
        raise ValueError("Retarget these motions to this skeleton before using them")
    V = Vector
    NPUFF = 14
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for s, S in [(1, ".L"), (-1, ".R")]:
        for j in range(NPUFF):
            n = "Jet.%02d" % j + S
            b = arm.edit_bones.new(n)
            b.head = (s * 1.093, 0.69, 9.725)
            b.tail = (s * 1.093, 0.69, 10.013)
            b.parent = arm.edit_bones["Vent" + S]
            b.use_deform = False
            b.align_roll(Vector((0, 1, 0)))
            bones[n] = [tuple(b.head), tuple(b.tail), "Vent" + S]
    bpy.ops.object.mode_set(mode="OBJECT")
    collections = [arm.collections.new(x) for x in ["Body", "Legs", "Arms", "Fingers", "Exhaust"]]
    for b in arm.bones:
        n = b.name
        i = (
            4
            if n.startswith("Jet.")
            else 3
            if n.split(".")[0] in ["Thumb", "Index", "Ring", "Middle", "Pinky"]
            else 2
            if n.split(".")[0] in ["Shoulder", "UpperArm", "Forearm", "Hand"]
            else 1
            if n.split(".")[0] in ["Thigh", "Shin", "Ankle", "Toe"]
            else 0
        )
        collections[i].assign(b)
        b.color.palette = ["THEME04", "THEME03", "THEME02", "THEME05", "THEME09"][i]
    collections[-1].is_visible = False
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    rig.animation_data_create()

    def tx(a):
        return Quaternion((1, 0, 0), radians(a))

    def ty(a):
        return Quaternion((0, 1, 0), radians(a))

    def tz(a):
        return Quaternion((0, 0, 1), radians(a))

    I = Quaternion((1, 0, 0, 0))
    zero = V((0, 0, 0))
    H = {n: V(h) for n, (h, t, p) in bones.items()}
    T = {n: V(t) for n, (h, t, p) in bones.items()}
    B = {b.name: b.matrix_local.to_quaternion() for b in arm.bones}

    def curve(t, a, b):
        t = min(max(0, (t - a) / (b - a)), 1)
        return t * t * (3 - 2 * t)

    def ramp(t, a, b, c, d):
        return curve(t, a, b) * (1 - curve(t, c, d))

    def interp(t, pts):
        if t <= pts[0][0]:
            return V(pts[0][1:])
        for i, ((a, *v), (b, *q)) in enumerate(zip(pts, pts[1:])):
            if t <= b:
                prev = pts[max(i - 1, 0)]
                nex = pts[min(i + 2, len(pts) - 1)]
                m0 = (V(q) - V(prev[1:])) * ((b - a) / (b - prev[0])) if i else zero4
                m1 = (V(nex[1:]) - V(v)) * ((b - a) / (nex[0] - a)) if i + 2 < len(pts) else zero4
                x = (t - a) / (b - a)
                return (
                    V(v) * (1 - 3 * x * x + 2 * x**3)
                    + V(q) * (3 * x * x - 2 * x**3)
                    + m0 * (x * (x - 1) ** 2)
                    + m1 * (x * x * (x - 1))
                )
        return V(pts[-1][1:])

    zero4 = V((0, 0, 0, 0))
    times = {"Idle": 120, "Walk": 76, "Kick": 96, "Steam": 120}
    kicktable = [
        (0, 1.46, 0, 0.84, 0),
        (12, 1.46, 0, 0.84, 0),
        (18, 1.33, 0.34, 1.06, 14),
        (23, 0.841, 0.57, 1.53, 28),
        (30, 0.522, -0.91, 2.55, 16),
        (35, 0.41, -2.04, 3.13, -4),
        (40, 0.429, -4.10, 5.04, -53),
        (43, 0.4, -4.38, 5.67, -74),
        (46, 0.41, -4.33, 5.75, -76),
        (50, 0.50, -3.80, 4.48, -52),
        (57, 0.55, -1.46, 2.47, -2),
        (63, 0.89, -0.55, 1.78, 13),
        (70, 1.38, -0.148, 1.098, 4),
        (74, 1.46, 0, 0.84, 0),
        (80, 1.46, 0, 0.84, 0),
    ]

    def solve(name, t):
        u = t / times[name]
        q = 2 * pi * u
        si = sin(q)
        co = cos(q)
        isWalk = name == "Walk"
        isKick = name == "Kick"
        isSteam = name == "Steam"
        W = 1.0 if isWalk else 0.0
        wind = ramp(t, 2, 17, 21, 38) if isKick else 0.0
        kick = ramp(t, 18, 43, 46, 66) if isKick else 0.0
        clutch = ramp(t, 17, 30, 34, 42) if isKick else 0.0
        ext = ramp(t, 30, 42, 48, 60) if isKick else 0.0
        lean = ramp(t, 5, 26, 62, 81) if isKick else 0.0
        stomp = ramp(t, 66, 76, 77, 91) if isKick else 0.0
        draw = ramp(t, 2, 25, 29, 43) if isSteam else 0.0
        blow = ramp(t, 25, 39, 76, 103) if isSteam else 0.0
        shiver = blow * (sin(1.79 * t) + sin(0.85 * t)) * 0.42
        # lower spine and shoulders
        drop = -0.126 + 0.031 * si
        sway = 0.092 * si - 0.95 * lean
        advance = 0.034 * sin(2 * q) + 0.112 * wind - 0.05 * ext - 0.073 * stomp
        bend = (
            2.1
            + 1.66 * si
            + 8 * wind
            - 18 * ext
            - 6 * clutch
            + 5 * stomp
            + 10 * draw
            - 9 * blow
            + 0.55 * shiver
        )
        roll = 1.09 * si - 5.35 * lean - 5 * ext
        swayrot = 2.41 * si - 16.5 * kick + 6 * wind
        twist = -3.1 * si + 12 * ext - 8 * clutch + 6 * wind
        if isWalk:
            drop = -0.332 - 0.091 * cos(2 * q - 0.45)
            sway = 0.321 * sin(q - 0.28)
            advance = 0.018 * sin(2 * q)
            bend = 5.25 + 1.8 * cos(q * 2 - 0.57)
            roll = 3.0 * sin(q - 0.48)
            swayrot = -6 * co
            twist = 7.36 * cos(q - 0.22)
        drop += (
            -0.285 * wind
            - 0.142 * lean
            + 0.109 * ext
            - 0.263 * stomp
            - 0.386 * draw
            - 0.056 * blow
            + 0.03 * shiver
        )
        shift = V((sway, advance, drop))
        D = {"Root": I}
        base = H["Pelvis"] + shift
        D["Pelvis"] = tz(swayrot) @ ty(-1.8 * si - 2.1 * lean) @ tx(0.28 * bend)
        D["Spine"] = tz(twist * 0.36) @ ty(0.55 * roll) @ tx(bend * 0.71)
        D["Chest"] = tz(twist) @ ty(roll) @ tx(bend)
        D["Neck"] = tz(twist * 0.79) @ ty(roll * 0.74) @ tx(bend * 0.69 + 1.8 * sin(q - 0.31) + 6 * draw)
        D["Head"] = (
            tz(5.6 * si * (1 - W) + 2 * W * si + 3.8 * ext)
            @ ty(0.41 * roll)
            @ tx(
                2.91
                + 2.1 * sin(q * 2)
                + 1.42 * W * co
                + 5 * wind
                + 7 * clutch
                + 8 * ext
                - 18 * blow
                + 11 * draw
                + shiver
            )
        )
        fit = 0
        planted = []
        for s, S in [(1, ".L"), (-1, ".R")]:
            m = "Thigh" + S
            k = "Shin" + S
            foot = "Ankle" + S
            ball = "Toe" + S
            hip = base + D["Pelvis"] @ (H[m] - H["Pelvis"])
            dest = H[foot].copy()
            ang = 0.0
            toe = 0.0
            if isWalk:
                phase = (u + (0.0 if s > 0 else 0.5)) % 1
                # In-place motion with constant ground velocity during support
                distance = 4.55
                if phase < 0.58:
                    shiftY = (phase - 0.29) * distance
                    heel = 7 * (1 - curve(phase, 0, 0.106))
                    push = 17 * curve(phase, 0.427, 0.58)
                    ang = push - heel
                    toe = -heel
                    if phase < 0.125:
                        pivot = V((s * 1.46, 0.673, 0))
                        dest = pivot + tx(ang) @ (dest - pivot)
                    elif phase >= 0.427:
                        pivot = H[ball]
                        dest = pivot + tx(ang) @ (dest - pivot)
                    dest.y += shiftY
                    planted.append([S, phase])
                else:
                    zt = (phase - 0.58) / 0.42
                    p = V((s * 1.46, 0.673, 0))
                    end = p + tx(-7) @ (dest - p)
                    end.y -= distance * 0.29
                    first = H[ball] + tx(17) @ (dest - H[ball])
                    first.y += distance * 0.29
                    dest = first.lerp(end, curve(zt, 0, 1))
                    dest.y += 0.61 * sin(2 * pi * zt) * sin(pi * zt)
                    dest.z += (0.594 + 0.19 * (1 - curve(zt, 0.303, 0.604))) * sin(pi * zt)
                    dest.x += 0.128 * s * sin(pi * zt) ** 2
                    ang = 17 + 10 * sin(2 * pi * zt) - 24 * curve(zt, 0.21, 0.86)
                    toe = ang - 17 * (1 - curve(zt, 0, 0.245))
            elif isKick and s > 0:
                if 12 < t < 74:
                    x, y, z, ang = interp(t, kicktable)
                    dest = V((x, y, z))
                    toe = ang
                    zmin = 0.84 + abs(sin(radians(ang))) * (0.88 if ang < 0 else 1.6)
                    dest.z = max(dest.z, zmin)
                else:
                    planted.append([S, 0])
            else:
                planted.append([S, 0])
            vec = dest - hip
            d = vec.length
            L = (T[m] - H[m]).length
            J = (T[k] - H[k]).length
            fit = max(fit, d - (L + J))
            d = min(d, L + J - 0.0001)
            line = vec.normalized()
            along = (L * L - J * J + d * d) / (2 * d)
            fwd = V((0, line.z, -line.y)).normalized()
            pole = Quaternion(line, radians(-s * 3.8)) @ fwd
            joint = hip + along * line + pole * sqrt(max(0, L * L - along**2))
            D[m] = (T[m] - H[m]).rotation_difference(joint - hip)
            D[k] = (T[k] - H[k]).rotation_difference(dest - joint)
            D[foot] = tx(ang)
            D[ball] = tx(toe)
            # counter-swing, close the grips under load
            swing = 24 * s * W * cos(q - 0.16) + 1.7 * s * sin(q + 0.04)
            shoulder = tx(-0.35 * draw + 1.62 * si) @ ty(-s * (2.15 * si + 4 * blow + 4.9 * kick + 3 * wind))
            D["Shoulder" + S] = D["Chest"] @ shoulder
            armshift = 3.0 + 0.99 * si + s * (32 * ext - 13 * wind) + swing - 18 * draw + 10 * blow
            armout = 1.5 + 2.8 * W + 4 * wind + 15 * ext + 8 * clutch + 20 * blow + 4 * draw
            D["UpperArm" + S] = D["Chest"] @ tx(armshift) @ ty(-s * armout) @ tz(s * 6)
            elbow = (
                -7
                - 3 * sin(q - 0.53)
                - W * (4 + 6 * (1 - s * cos(q - 0.27)))
                - 9 * wind
                - 17 * clutch
                - 7 * ext
                - 19 * draw
                - 3 * blow
            )
            D["Forearm" + S] = D["UpperArm" + S] @ tx(elbow) @ ty(s * 1.5)
            D["Hand" + S] = D["Forearm" + S] @ tx(-1.0 + 2.8 * sin(q - 1)) @ ty(s * (3 + 2 * si + 5 * ext))
            D["Vent" + S] = D["Chest"] @ ty(s * (blow * 10 + shiver * 2.7 - 2 * draw))
            for digit in ["Thumb", "Index", "Middle", "Ring", "Pinky"]:
                pa = "Hand" + S
                for j in (1, 2, 3):
                    id = digit + "." + str(j) + S
                    curl = (
                        1.35
                        + 2.5 * si
                        + 13.5 * wind
                        + 13 * clutch
                        + 18.2 * ext
                        + 11 * draw
                        - 10 * blow
                        + 2.21 * W
                    )
                    D[id] = D[pa] @ (
                        ty(s * curl * 0.74) if digit != "Thumb" else tx(curl * 0.66) @ ty(-s * curl * 0.25)
                    )
                    pa = id
        return D, shift, fit, planted

    def pose(n, t):
        if n != "Reel":
            return solve(n, t)
        if t < 105:
            return solve("Idle", t)
        if t <= 120:
            src = solve("Idle", t)
            dst = solve("Walk", 0)
            fac = curve(t, 105, 120)
        elif t <= 272:
            return solve("Walk", (t - 120) % 76)
        elif t <= 287:
            src = solve("Walk", 76)
            dst = solve("Kick", 0)
            fac = curve(t, 272, 287)
        elif t <= 383:
            return solve("Kick", t - 287)
        else:
            return solve("Steam", t - 383)
        return {k: q.slerp(dst[0][k], fac) for k, q in src[0].items()}, src[1].lerp(dst[1], fac), 0, []

    def jet(t, j, s):
        if j == 13:
            size = ramp(t, 27, 32, 79, 85)
            return (
                V((0, 0, 0.206 + 0.035 * sin(t))),
                V((0.333, 0.337, 0.758)) * size + V((0.0002,) * 3),
                tz(t * 7.3),
            )
        launch = 28 + j * 4.35 + (1.25 if s < 0 else 0)
        life = 30 + (j % 3) * 2.65
        p = (t - launch) / life
        if p <= 0 or p >= 1:
            return V((0, 0, 0)), V((0.0002,) * 3), I
        drift = 0.255 * sin(2.3 * j + 3 * p) * p
        size = (
            (0.329 + 1.13 * p**0.768)
            * (0.96 + 0.154 * sin(j * 1.33 + s))
            * curve(p, 0, 0.055)
            * (1 - curve(p, 0.67, 1))
        )
        sca = V((size * 0.92, size * 1.01, size * 1.26))
        return (
            V(
                (
                    s * (0.33 * p + drift),
                    0.43 * p + 0.18 * p * sin(j * 2.95),
                    3.79 * p + 0.29 * math.sin(p * 3.14) - 0.148,
                )
            ),
            sca,
            tx(j * 36 + 58 * p) @ ty(j * 61 + 73 * p),
        )

    actions = {}

    def choose(n, loop=False):
        ac = actions[n]
        rig.animation_data.action = ac
        rig.animation_data.action_slot = ac.slots[0]
        sc.frame_start = 1
        sc.frame_end = int(ac.frame_range.y) - (1 if loop else 0)
        sc.frame_set(1)

    def make_action(n, N):
        ac = bpy.data.actions.new(n)
        ac.use_fake_user = True
        rig.animation_data.action = ac
        actions[n] = ac
        previous = {}
        fit = 0
        for f in range(N + 1):
            D, shift, err, _ = pose(n, f)
            fit = max(fit, err)
            for name, r in D.items():
                if name == "Root":
                    continue
                pb = rig.pose.bones[name]
                P = D[bones[name][2]]
                b = B[name]
                q = b.inverted() @ P.inverted() @ r @ b
                if name in previous and previous[name].dot(q) < 0:
                    q.negate()
                previous[name] = q
                pb.rotation_quaternion = q
                pb.keyframe_insert("rotation_quaternion", frame=f + 1, group=name)
                if name == "Pelvis":
                    pb.location = b.inverted() @ shift
                    pb.keyframe_insert("location", frame=f + 1, group=name)
            if n in ["Steam", "Reel"] or f in [0, N]:
                tt = (f - 383) if n == "Reel" else f if n == "Steam" else 0
                for s, S in [(1, ".L"), (-1, ".R")]:
                    for j in range(NPUFF):
                        name = "Jet.%02d" % j + S
                        pb = rig.pose.bones[name]
                        tr, sca, q = jet(tt, j, s)
                        pb.location = B[name].inverted() @ tr
                        pb.rotation_quaternion = B[name].inverted() @ q @ B[name]
                        pb.scale = V((sca.x, sca.z, sca.y))
                        for path in ["location", "rotation_quaternion", "scale"]:
                            pb.keyframe_insert(path, frame=f + 1, group=name)
        print("Clip", n, "reach gap", fit, flush=True)
        if n != "Reel":
            ac.asset_mark()
            ac.asset_data.description = {
                "Idle": "Weight transfer and look around",
                "Kick": "Lunge and high kick with a planted support foot",
                "Walk": "Walk in place, 4.55 units per 76 frames",
                "Steam": "Pressure release with twin steam jets",
            }[n]
        for title, fr in {
            "Idle": [],
            "Walk": [("Left plant", 1), ("Right plant", 39)],
            "Kick": [("Load", 14), ("Knee up", 34), ("Strike", 44), ("Plant", 75)],
            "Steam": [("Pressurise", 24), ("Release", 30), ("Clear", 119)],
            "Reel": [],
        }[n]:
            ac.pose_markers.new(title).frame = fr

    for name, N in times.items():
        make_action(name, N)
    choose("Idle", True)

    def volume():
        mt = bpy.data.materials.new("High pressure • water vapor")
        mt.use_nodes = True
        nt = mt.node_tree
        nt.nodes.clear()

        def node(n, x, y):
            a = nt.nodes.new(n)
            a.location = x, y
            return a

        def l(f, t):
            nt.links.new(f, t)

        def op(oper, x, y, a, b):
            n = node("ShaderNodeMath", x, y)
            n.operation = oper
            for i, p in enumerate([a, b]):
                if isinstance(p, (float, int)):
                    n.inputs[i].default_value = p
                else:
                    l(p, n.inputs[i])
            return n.outputs[0]

        tc = node("ShaderNodeTexCoord", -1050, 200)
        grad = node("ShaderNodeVectorMath", -833, 420)
        grad.operation = "DISTANCE"
        grad.inputs[1].default_value = (0.5, 0.5, 0.5)
        l(tc.outputs[0], grad.inputs[0])
        noise = node("ShaderNodeTexNoise", -826, 32)
        noise.inputs["Scale"].default_value = 5.35
        noise.inputs["Detail"].default_value = 3.5
        noise.inputs["Roughness"].default_value = 0.63
        noise.inputs["Distortion"].default_value = 0.24
        l(tc.outputs[0], noise.inputs[0])
        fall = op("MULTIPLY", -546, 423, grad.outputs["Value"], 2.08)
        field = op("ADD", -508, 108, noise.outputs["Fac"], 0.147)
        den = op("SUBTRACT", -292, 303, field, fall)
        den = op("MAXIMUM", -99, 303, den, 0.0)
        den = op("MULTIPLY", 82, 303, den, 6.92)
        vol = node("ShaderNodeVolumePrincipled", 339, 344)
        vol.inputs["Color"].default_value = (0.945, 0.974, 0.993, 1)
        vol.inputs["Anisotropy"].default_value = 0.18
        l(den, vol.inputs["Density"])
        dest = node("ShaderNodeOutputMaterial", 688, 375)
        l(vol.outputs[0], dest.inputs["Volume"])
        mesh = bpy.data.meshes.new("Vapor domain")
        m = bmesh.new()
        bmesh.ops.create_cube(m, size=2.32)
        m.to_mesh(mesh)
        m.free()
        mesh.materials.append(mt)
        for s, S in [(1, ".L"), (-1, ".R")]:
            for i in range(NPUFF):
                name = "Jet.%02d" % i + S
                a = add(effects, bpy.data.objects.new("Steam " + name, mesh))
                a.parent = rig
                a.parent_type = "BONE"
                a.parent_bone = name
                a.location = (0, -arm.bones[name].length, 0)
                a.display_type = "TEXTURED"
                a.hide_select = True

    volume()
