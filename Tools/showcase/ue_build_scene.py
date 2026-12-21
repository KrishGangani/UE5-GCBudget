"""Build the Showcase map /Game/Showcase/Maps/Showcase: "Night Shift", a steel distribution warehouse on a rainy night.
Rows of pallet racks loaded with boxes, crates, barrels and bags stand under high-bay lamps; the floor is polished concrete
with painted aisle lines; one dock door is open to a wet yard under sodium street lamps. Amber warning beacons on the rack
ends are wired to the garbage collector: AGCBShowcaseDirector flashes them on every GC cycle the benchmark's own workload
(UGCBBenchmarkSubsystem, -GCBConfig) triggers. Media only: the benchmark world (the engine's Template_Default map plus
the benchmark subsystem) is never opened or changed here.

Runs inside the editor (UE 5.8.4 Python) through the queue, after ue_import_assets.py:
    Tools/showcase/ue_python.bat Tools/showcase/ue_build_scene.py
The map and every material are rebuilt from scratch on each run, so the scene is reproducible from this file alone.
Copied from UE5-TestTrust's Showcase pipeline (materials, placement helpers) and adapted.

Units are centimetres. The hall's inside runs X -1800..1800 and Y -1200..1200, floor at Z 0, roof underside at Z 950.
Rack rows run along X; the dock doors are in the south wall (-Y), the yard lies beyond it.
"""
import math
import random

import unreal

ART = "/Game/Showcase/Art"
MAT = "/Game/Showcase/Materials"
MAP = "/Game/Showcase/Maps/Showcase"
MEL = unreal.MaterialEditingLibrary
assets = unreal.EditorAssetLibrary
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
COUNTS = {}


def log(msg):
    unreal.log("SHOWCASE_SCENE " + msg)


def mesh(asset_id):
    return unreal.load_asset(f"{ART}/{asset_id}/{asset_id}_2k/StaticMeshes/{asset_id}_2k")


def tex(path):
    return unreal.load_asset(f"{ART}/{path}")


# --- Materials ------------------------------------------------------------------------------------------------------------------
def new_material(name):
    path = f"{MAT}/{name}"
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, MAT, unreal.Material, unreal.MaterialFactoryNew())


def expr(mat, cls, x, y, **props):
    e = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def scalar(mat, name, value, x, y):
    return expr(mat, unreal.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=value)


def vector(mat, name, rgb, x, y):
    return expr(mat, unreal.MaterialExpressionVectorParameter, x, y, parameter_name=name,
                default_value=unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))


def custom_input(name):
    """A Custom node input (the struct has no keyword constructor in Python, so its field is set by name)."""
    ci = unreal.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def link(a, b, b_input, a_output=""):
    if not MEL.connect_material_expressions(a, a_output, b, b_input):
        raise RuntimeError(f"connect failed: {a.get_name()}.{a_output} -> {b.get_name()}.{b_input}")


def to_prop(a, prop, a_output=""):
    if not MEL.connect_material_property(a, a_output, prop):
        raise RuntimeError(f"property connect failed: {a.get_name()} -> {prop}")


def world_uv(mat, plane, tile_cm, x, y):
    """World position projected on one plane ("xy", "xz" or "yz") / tile size: UVs that don't depend on a mesh's own UVs,
    so a stretched cube shows its texture at true scale (no stretching)."""
    wp = expr(mat, unreal.MaterialExpressionWorldPosition, x, y)
    mask = {"xy": dict(r=True, g=True, b=False), "xz": dict(r=True, g=False, b=True), "yz": dict(r=False, g=True, b=True)}[plane]
    m = expr(mat, unreal.MaterialExpressionComponentMask, x + 150, y, a=False, **mask)
    link(wp, m, "")
    div = expr(mat, unreal.MaterialExpressionDivide, x + 300, y, const_b=tile_cm)
    link(m, div, "A")
    return div


def texture_sample(mat, texture, uv, x, y, normal=False):
    t = expr(mat, unreal.MaterialExpressionTextureSample, x, y, texture=texture)
    if normal:
        t.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    elif not texture.get_editor_property("srgb"):
        t.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    link(uv, t, "UVs")
    return t


def finish(mat):
    MEL.layout_material_expressions(mat)
    MEL.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


def texture_set(asset_id):
    """The colour, normal and roughness maps of a Poly Haven texture set (2k). Roughness comes from its own map, or from
    the green channel of the packed AO/roughness/metal map when only that one exists. Most sets call the colour map
    "diff", a few "col"."""
    base = f"{asset_id}/{asset_id}"

    def first(*suffixes):
        return next(tex(f"{base}_{s}_2k") for s in suffixes if assets.does_asset_exist(f"{ART}/{base}_{s}_2k"))

    rough = (first("rough"), "R") if assets.does_asset_exist(f"{ART}/{base}_rough_2k") else (first("arm"), "G")
    return first("diff", "col"), first("nor_gl"), rough


def make_surface(name, asset_id, plane, tile_cm, tint=(1.0, 1.0, 1.0), rough_range=(0.0, 1.0), lines=None, metallic=0.0,
                 saturation=0.35):
    """A surface for stretched cubes: one texture set on world UVs of one plane. lines (floor only): painted aisle lines,
    ((y values of the line centres), width cm, (x0, x1), colour); the paint is worn where the concrete is dark, and the
    concrete's own colour is desaturated (saturation: 0 = grey, 1 = as scanned) so the brownish scan reads as grey."""
    m = new_material(name)
    diff, nor, (rough, rough_channel) = texture_set(asset_id)
    uv = world_uv(m, plane, tile_cm, -1600, 0)
    col = texture_sample(m, diff, uv, -1100, -300)
    nrm = texture_sample(m, nor, uv, -1100, 0, normal=True)
    rgh = texture_sample(m, rough, uv, -1100, 300)
    tint_v = vector(m, "Tint", tint, -1100, 550)
    if lines is None:
        mul = expr(m, unreal.MaterialExpressionMultiply, -600, -300)
        link(col, mul, "A", "RGB")
        link(tint_v, mul, "B")
        to_prop(mul, unreal.MaterialProperty.MP_BASE_COLOR)
        lerp = expr(m, unreal.MaterialExpressionLinearInterpolate, -600, 300, const_a=rough_range[0], const_b=rough_range[1])
        link(rgh, lerp, "Alpha", rough_channel)
        to_prop(lerp, unreal.MaterialProperty.MP_ROUGHNESS)
    else:
        ys, width, (x0, x1), paint_col = lines
        wp = expr(m, unreal.MaterialExpressionWorldPosition, -1100, 800)
        terms = " + ".join(f"step(abs(P.y - ({y:.1f})), {width / 2:.1f})" for y in ys)
        shade = expr(m, unreal.MaterialExpressionCustom, -600, -300, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT4,
                     code=(f"float inx = step({x0:.1f}, P.x) * step(P.x, {x1:.1f});\n"
                           f"float band = saturate({terms}) * inx;\n"
                           "float lum = dot(C, float3(0.3, 0.59, 0.11));\n"
                           "float wear = saturate((lum - 0.16) * 6.0);\n"
                           f"C = lerp(lum.xxx, C, {saturation});\n"
                           "float p = band * lerp(0.45, 1.0, wear);\n"
                           f"float3 col = lerp(C * T, float3({paint_col[0]}, {paint_col[1]}, {paint_col[2]}), p);\n"
                           f"float r = lerp(lerp({rough_range[0]}, {rough_range[1]}, R), 0.5, p);\n"
                           "return float4(col, r);"),
                     inputs=[custom_input("P"), custom_input("C"), custom_input("T"), custom_input("R")])
        link(wp, shade, "P")
        link(col, shade, "C", "RGB")
        link(tint_v, shade, "T")
        link(rgh, shade, "R", rough_channel)
        rgb = expr(m, unreal.MaterialExpressionComponentMask, -300, -300, r=True, g=True, b=True, a=False)
        link(shade, rgb, "")
        to_prop(rgb, unreal.MaterialProperty.MP_BASE_COLOR)
        alpha = expr(m, unreal.MaterialExpressionComponentMask, -300, 0, r=False, g=False, b=False, a=True)
        link(shade, alpha, "")
        to_prop(alpha, unreal.MaterialProperty.MP_ROUGHNESS)
    if metallic:
        to_prop(scalar(m, "Metallic", metallic, -600, 600), unreal.MaterialProperty.MP_METALLIC)
    to_prop(nrm, unreal.MaterialProperty.MP_NORMAL, "RGB")
    return finish(m)


def make_plain(name, rgb, roughness, metallic=0.0):
    m = new_material(name)
    to_prop(vector(m, "Color", rgb, -500, -200), unreal.MaterialProperty.MP_BASE_COLOR)
    to_prop(scalar(m, "Roughness", roughness, -500, 0), unreal.MaterialProperty.MP_ROUGHNESS)
    to_prop(scalar(m, "Metallic", metallic, -500, 150), unreal.MaterialProperty.MP_METALLIC)
    return finish(m)


def make_glow(name, color, strength):
    """Opaque glowing surface (a lamp's diffuser): opaque, so it shows in reflections and Lumen's screen traces."""
    m = new_material(name)
    to_prop(vector(m, "Base", (0.9, 0.9, 0.9), -500, -200), unreal.MaterialProperty.MP_BASE_COLOR)
    glow = vector(m, "GlowColor", color, -700, 100)
    gain = scalar(m, "GlowStrength", strength, -700, 250)
    mul = expr(m, unreal.MaterialExpressionMultiply, -400, 150)
    link(glow, mul, "A")
    link(gain, mul, "B")
    to_prop(mul, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    return finish(m)


def make_beacon_lens():
    """The beacons' amber lens: emissive = colour x (Idle + Glow x Strength). "Glow" (0..1) is the scalar parameter the
    director's dynamic material instance drives on every GC cycle (GCBShowcaseDirector.cpp)."""
    m = new_material("M_SC_BeaconLens")
    to_prop(vector(m, "Base", (0.55, 0.22, 0.02), -500, -300), unreal.MaterialProperty.MP_BASE_COLOR)
    to_prop(scalar(m, "Roughness", 0.25, -500, -150), unreal.MaterialProperty.MP_ROUGHNESS)
    shade = expr(m, unreal.MaterialExpressionCustom, -400, 150, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                 code="return C * (Idle + G * S);",
                 inputs=[custom_input("C"), custom_input("G"), custom_input("S"), custom_input("Idle")])
    link(vector(m, "GlowColor", BEACON_RGB, -800, 0), shade, "C")
    link(scalar(m, "Glow", 0.0, -800, 150), shade, "G")
    link(scalar(m, "GlowStrength", BEACON_GLOW, -800, 300), shade, "S")
    link(scalar(m, "Idle", 0.6, -800, 450), shade, "Idle")
    to_prop(shade, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    return finish(m)


def make_sky():
    """Unlit sky dome: the HDRI cube map seen along the view direction, rotated by Yaw."""
    m = new_material("M_SC_Sky")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("is_sky", True)
    cam = expr(m, unreal.MaterialExpressionCameraVectorWS, -900, 0)
    yaw = scalar(m, "YawDegrees", SKY_YAW, -900, 150)
    rot = expr(m, unreal.MaterialExpressionCustom, -600, 0, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
               code="float s = sin(radians(Yaw)); float c = cos(radians(Yaw)); float3 d = -Dir;\n"
                    "return float3(c * d.x - s * d.y, s * d.x + c * d.y, d.z);",
               inputs=[custom_input("Dir"), custom_input("Yaw")])
    link(cam, rot, "Dir")
    link(yaw, rot, "Yaw")
    cube = expr(m, unreal.MaterialExpressionTextureSampleParameterCube, -300, 0, parameter_name="Sky", texture=tex(HDRI))
    link(rot, cube, "UVs")
    gain = scalar(m, "Intensity", SKY_INTENSITY, -300, 250)
    mul = expr(m, unreal.MaterialExpressionMultiply, 0, 0)
    link(cube, mul, "A", "RGB")
    link(gain, mul, "B")
    to_prop(mul, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    return finish(m)


# --- Actors -------------------------------------------------------------------------------------------------------------------
def spawn(cls, loc, rot=(0.0, 0.0, 0.0), label=None, folder=None):
    a = actors.spawn_actor_from_class(cls, unreal.Vector(*loc), unreal.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2]))
    if label:
        a.set_actor_label(label)
    if folder:
        a.set_folder_path(folder)
    return a


def place(static_mesh, loc, yaw=0.0, scale=1.0, label=None, folder="Dressing", materials=None, shadows=True, pitch=0.0, roll=0.0):
    a = spawn(unreal.StaticMeshActor, loc, (roll, pitch, yaw), label, folder)
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.STATIC)
    c.set_static_mesh(static_mesh)
    c.set_world_scale3d(unreal.Vector(scale, scale, scale) if not isinstance(scale, tuple) else unreal.Vector(*scale))
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    c.set_editor_property("cast_shadow", shadows)
    for i, mat in (materials or {}).items():
        c.set_material(i, mat)
    COUNTS[folder] = COUNTS.get(folder, 0) + 1
    return a


def rotate(v, roll, pitch, yaw):
    """A vector turned by an Unreal rotator (degrees): the rows of FRotationMatrix (RotationTranslationMatrix.h:72-85), as a row vector."""
    sp, cp = math.sin(math.radians(pitch)), math.cos(math.radians(pitch))
    sy, cy = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    sr, cr = math.sin(math.radians(roll)), math.cos(math.radians(roll))
    rows = ((cp * cy, cp * sy, sp), (sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp),
            (-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp))
    return tuple(v[0] * rows[0][i] + v[1] * rows[1][i] + v[2] * rows[2][i] for i in range(3))


BOUNDS = {}


def bounds(asset_id):
    if asset_id not in BOUNDS:
        b = mesh(asset_id).get_bounding_box()
        BOUNDS[asset_id] = ((b.min.x, b.min.y, b.min.z), (b.max.x, b.max.y, b.max.z))
    return BOUNDS[asset_id]


def size_of(asset_id):
    lo, hi = bounds(asset_id)
    return tuple(hi[i] - lo[i] for i in range(3))


def place_centred(asset_id, centre_xy, base_z, yaw=0.0, scale=1.0, folder="Dressing", pitch=0.0, roll=0.0, shadows=True):
    """Places a mesh by the centre of its turned bounds (XY) and their lowest point (Z), so a scan's arbitrary pivot and a
    prop laid on its side don't matter: the eight corners of the bounds are turned and scaled, then measured."""
    lo, hi = bounds(asset_id)
    s = scale if isinstance(scale, tuple) else (scale, scale, scale)
    corners = [rotate((x * s[0], y * s[1], z * s[2]), roll, pitch, yaw)
               for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    cx = 0.5 * (min(c[0] for c in corners) + max(c[0] for c in corners))
    cy = 0.5 * (min(c[1] for c in corners) + max(c[1] for c in corners))
    loc = (centre_xy[0] - cx, centre_xy[1] - cy, base_z - min(c[2] for c in corners))
    return place(mesh(asset_id), loc, yaw, scale, folder=folder, pitch=pitch, roll=roll, shadows=shadows)


def fit_scale(asset_id, longest_xy):
    """Uniform scale that makes the mesh's longer horizontal side longest_xy cm."""
    sx, sy, _ = size_of(asset_id)
    return longest_xy / max(sx, sy)


def box(centre, size, material, folder="Building", label=None, shadows=True):
    """An engine cube (100 cm) stretched to size (cm) around centre; its material uses world UVs, so nothing stretches."""
    return place(unreal.load_asset("/Engine/BasicShapes/Cube"), centre, 0.0, (size[0] / 100.0, size[1] / 100.0, size[2] / 100.0),
                 label=label, folder=folder, materials={0: material}, shadows=shadows)


def span_box(x0, x1, y0, y1, z0, z1, material, folder="Building", shadows=True):
    return box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), material, folder, shadows=shadows)


def cylinder(centre, radius, height, material, folder="Building", shadows=True):
    return place(unreal.load_asset("/Engine/BasicShapes/Cylinder"), (centre[0], centre[1], centre[2]), 0.0,
                 (radius / 50.0, radius / 50.0, height / 100.0), folder=folder, materials={0: material}, shadows=shadows)


# --- The building --------------------------------------------------------------------------------------------------------------
HX, HY, ROOF, WALL = 1800.0, 1200.0, 950.0, 30.0          # inside half-sizes, roof underside, wall thickness
PLINTH = 120.0                                            # concrete block up to this height, metal cladding above
DOORS_X = (-1000.0, 0.0, 1000.0)                          # dock doors in the south wall (centres)
DOOR_W, DOOR_H = 320.0, 380.0
OPEN_DOOR = 0.0                                           # the door that stands open (the others are shut)
TRUSS_STEP = 600.0                                        # roof trusses along X


def south_wall(mats):
    y0, y1 = -HY - WALL, -HY
    outer_x = HX + WALL
    edges = [-outer_x] + [e for c in DOORS_X for e in (c - DOOR_W / 2, c + DOOR_W / 2)] + [outer_x]
    for i in range(0, len(edges), 2):
        span_box(edges[i], edges[i + 1], y0, y1, 0.0, PLINTH, mats["block_xz"])
        span_box(edges[i], edges[i + 1], y0, y1, PLINTH, ROOF + 40.0, mats["clad_xz"])
    for c in DOORS_X:
        span_box(c - DOOR_W / 2, c + DOOR_W / 2, y0, y1, DOOR_H, ROOF + 40.0, mats["clad_xz"])
        for x0, x1 in ((c - DOOR_W / 2 - 14, c - DOOR_W / 2), (c + DOOR_W / 2, c + DOOR_W / 2 + 14)):   # steel jambs
            span_box(x0, x1, y0 - 6, y1 + 6, 0.0, DOOR_H + 14, mats["yellow"], folder="Doors")
        span_box(c - DOOR_W / 2 - 14, c + DOOR_W / 2 + 14, y0 - 6, y1 + 6, DOOR_H, DOOR_H + 14, mats["steel"], folder="Doors")
        span_box(c - DOOR_W / 2, c + DOOR_W / 2, -HY + 4, -HY + 160, -1.0, 1.5, mats["dock_plate"], folder="Doors")  # dock leveller
        for x in (c - DOOR_W / 2 - 30, c + DOOR_W / 2 + 30):                                                   # rubber bumpers
            span_box(x - 12, x + 12, y0 - 22, y0, 40.0, 80.0, mats["rubber"], folder="Doors")
        if c == OPEN_DOOR:
            drum = place(unreal.load_asset("/Engine/BasicShapes/Cylinder"), (c, -HY + 40, DOOR_H + 45), 0.0,
                         (0.6, 0.6, (DOOR_W + 20) / 100.0), folder="Doors", materials={0: mats["shutter"]}, pitch=90.0)
            drum.set_actor_label("OpenDoorDrum")
        else:                                                                                                 # closed shutter
            span_box(c - DOOR_W / 2, c + DOOR_W / 2, -HY - 12, -HY - 4, 0.0, DOOR_H, mats["shutter"], folder="Doors")


def other_walls(mats):
    outer_x, outer_y = HX + WALL, HY + WALL
    span_box(-outer_x, outer_x, HY, outer_y, 0.0, PLINTH, mats["block_xz"])
    span_box(-outer_x, outer_x, HY, outer_y, PLINTH, ROOF + 40.0, mats["clad_xz"])
    for x0, x1 in ((-outer_x, -HX), (HX, outer_x)):
        span_box(x0, x1, -outer_y, outer_y, 0.0, PLINTH, mats["block_yz"])
        span_box(x0, x1, -outer_y, outer_y, PLINTH, ROOF + 40.0, mats["clad_yz"])


def roof(mats):
    outer_x, outer_y = HX + WALL, HY + WALL
    span_box(-outer_x, outer_x, -outer_y, outer_y, ROOF, ROOF + 30.0, mats["roof"])
    n = int(2 * HX / TRUSS_STEP)
    for k in range(1, n):                                 # steel trusses across the hall: bottom chord, top chord, posts
        x = -HX + k * TRUSS_STEP
        span_box(x - 8, x + 8, -HY, HY, ROOF - 110, ROOF - 96, mats["truss"], folder="Trusses")
        span_box(x - 8, x + 8, -HY, HY, ROOF - 14, ROOF, mats["truss"], folder="Trusses")
        for y in range(int(-HY) + 200, int(HY), 400):
            span_box(x - 5, x + 5, y - 5, y + 5, ROOF - 96, ROOF - 14, mats["truss"], folder="Trusses")
    for y in (-800.0, -400.0, 0.0, 400.0, 800.0):        # purlins along the hall
        span_box(-HX, HX, y - 6, y + 6, ROOF - 26, ROOF, mats["truss"], folder="Trusses")


# --- The racks -------------------------------------------------------------------------------------------------------------------
BAY = 270.0                       # bay width along X (two pallets side by side)
RACK_D = 110.0                    # rack depth (Y)
LEVELS = (0.0, 220.0, 440.0)      # top of the floor / of each beam level (cm)
UPRIGHT_H = 640.0
RACK_X0 = -1620.0                 # west end of every rack row
BAYS = 10
# Rack blocks (y0, y1): the north-wall row (single) and two back-to-back doubles (two racks 20 cm apart).
BLOCKS = [(HY - 20 - RACK_D, HY - 20), (520.0, 760.0), (-60.0, 180.0)]
# Rack faces: (aisle-side edge y, direction of the aisle: +1 = +Y, -1 = -Y). A face spans RACK_D away from its edge.
RACKS = [(BLOCKS[0][0], -1), (BLOCKS[1][1], +1), (BLOCKS[1][0], -1), (BLOCKS[2][1], +1), (BLOCKS[2][0], -1)]
DOCK_LINE = -560.0                # the dock floor starts south of this line
LOAD_SEED = 4
FILL = 0.86                       # share of pallet slots that hold a pallet


def rack(y_front, facing, mats):
    """One single-depth rack along X: upright frames at every bay boundary, front and back beams per level. y_front is the
    rack's edge on the aisle side (facing = +1: aisle at +Y, the rack spans y_front - RACK_D .. y_front)."""
    y_a, y_b = (y_front - RACK_D, y_front) if facing > 0 else (y_front, y_front + RACK_D)
    for k in range(BAYS + 1):
        x = RACK_X0 + k * BAY
        for y in (y_a + 4, y_b - 4):
            span_box(x - 4, x + 4, y - 4, y + 4, 0.0, UPRIGHT_H, mats["upright"], folder="Racks")
        for z in (60.0, 200.0, 340.0, 480.0, 600.0):     # horizontal braces of the frame
            span_box(x - 2, x + 2, y_a + 4, y_b - 4, z - 2, z + 2, mats["upright"], folder="Racks")
        span_box(x - 9, x + 9, y_a - 4 if facing < 0 else y_a, y_b + 4 if facing > 0 else y_b, 0.0, 1.0, mats["steel"], folder="Racks")
    for b in range(BAYS):
        x0, x1 = RACK_X0 + b * BAY + 4, RACK_X0 + (b + 1) * BAY - 4
        for z in LEVELS[1:]:
            for y in (y_a + 4, y_b - 4):
                span_box(x0, x1, y - 3, y + 3, z - 12, z, mats["beam"], folder="Racks")
    return y_a, y_b


def pallet(cx, cy, z, mats, rnd):
    """A 120 x 100 cm pallet: top deck, three stringers, bottom boards (wooden boxes, world-UV wood)."""
    for dx in (-50.0, 0.0, 50.0):
        span_box(cx + dx - 6, cx + dx + 6, cy - 50, cy + 50, z + 2, z + 12, mats["pallet"], folder="Pallets")
    span_box(cx - 60, cx + 60, cy - 50, cy + 50, z + 12, z + 15, mats["pallet"], folder="Pallets")
    for dy in (-44.0, 44.0):
        span_box(cx - 60, cx + 60, cy + dy - 6, cy + dy + 6, z, z + 2, mats["pallet"], folder="Pallets")
    return z + 15.0


LOADS = ("boxes", "boxes", "boxes", "crates", "military", "barrels", "bags", "containers")


def load(kind, cx, cy, z, max_h, rnd, level):
    """Goods on one pallet (centre cx, cy; deck top z), at most max_h cm high."""
    def jitter():
        return rnd.uniform(-2.5, 2.5)
    if kind == "barrels" and level < 2:
        asset = rnd.choice(("Barrel_01", "barrel_03"))
        s = fit_scale(asset, 56.0)
        for dx in (-30.0, 30.0):
            for dy in (-25.0, 25.0):
                place_centred(asset, (cx + dx, cy + dy), z, rnd.uniform(0, 360), s, folder="Goods")
        return
    if kind == "bags":
        s = fit_scale("cement_bag", 58.0)
        h = size_of("cement_bag")[2] * s
        for tier in range(min(5, int(max_h // max(h, 1.0)))):
            for dx in (-30.0, 30.0):
                yaw = (90.0 if tier % 2 == 0 else 0.0) + jitter()
                for dy in ((-24.0, 24.0) if tier % 2 == 0 else (0.0,)):
                    place_centred("cement_bag", (cx + dx, cy + dy), z + tier * h, yaw, s, folder="Goods")
        return
    if kind == "military":
        s = fit_scale("old_military_crate", 110.0)
        h = size_of("old_military_crate")[2] * s
        for tier in range(min(4, int(max_h // h))):
            place_centred("old_military_crate", (cx, cy), z + tier * h, jitter(), s, folder="Goods")
        return
    if kind in ("crates", "containers"):
        asset = rnd.choice(("plastic_crate_01", "plastic_crate_02", "plastic_crate_03")) if kind == "crates" else "industrial_pastic_container"
        s = fit_scale(asset, 58.0)
        h = size_of(asset)[2] * s
        sx, sy, _ = size_of(asset)
        yaw = 0.0 if sx >= sy else 90.0
        for tier in range(min(4, int(max_h // h))):
            for dx in (-30.0, 30.0):
                for dy in (-24.0, 24.0):
                    place_centred(asset, (cx + dx, cy + dy), z + tier * h, yaw + jitter() * 0.4, s, folder="Goods")
        return
    s = fit_scale("cardboard_box_01", 58.0)                # boxes: 2 x 2, two or three tiers
    h = size_of("cardboard_box_01")[2] * s
    sx, sy, _ = size_of("cardboard_box_01")
    yaw = 0.0 if sx >= sy else 90.0
    tiers = min(rnd.choice((2, 3, 3)), int(max_h // h))
    for tier in range(tiers):
        for dx in (-30.0, 30.0):
            for dy in (-24.0, 24.0):
                if tier == tiers - 1 and rnd.random() < 0.15:
                    continue                                  # a top box already picked
                place_centred("cardboard_box_01", (cx + dx, cy + dy), z + tier * h, yaw + jitter(), s, folder="Goods")


def fill_racks(mats):
    rnd = random.Random(LOAD_SEED)
    slots = filled = 0
    for y_front, facing in RACKS:
        y_a, y_b = rack(y_front, facing, mats)
        cy = 0.5 * (y_a + y_b)
        for b in range(BAYS):
            for level, z in enumerate(LEVELS):
                clear = (LEVELS[level + 1] - 12.0 - 8.0 if level + 1 < len(LEVELS) else UPRIGHT_H - 30.0) - z - 15.0
                for half in (-1, 1):
                    slots += 1
                    if rnd.random() > FILL:
                        continue
                    cx = RACK_X0 + b * BAY + BAY / 2 + half * 66.0 + rnd.uniform(-3, 3)
                    top = pallet(cx, cy + rnd.uniform(-3, 3), z, mats, rnd)
                    load(rnd.choice(LOADS), cx, cy, top, min(clear, 150.0), rnd, level)
                    filled += 1
    log(f"racks: {len(RACKS)} faces, {slots} pallet slots, {filled} pallets")
    return slots, filled


def rack_ends(mats):
    """Yellow end guards and the GC beacons on the east end of every rack block (where the aisles meet the cross aisle)."""
    x_end = RACK_X0 + BAYS * BAY
    beacons, lenses = [], []
    for i, (y0, y1) in enumerate(BLOCKS):
        for x in (x_end + 18, RACK_X0 - 18):
            span_box(x - 8, x + 8, y0 - 6, y1 + 6, 0.0, 30.0, mats["yellow"], folder="Racks")
        # Beacon on top of the end frame: a dark base, an amber lens (driven by the director) and its point light.
        bx, by, bz = x_end + 4, 0.5 * (y0 + y1), UPRIGHT_H
        cylinder((bx, by, bz + 6), 16.0, 12.0, mats["rubber"], folder="Beacons")
        lens = cylinder((bx, by, bz + 30), 13.0, 36.0, mats["beacon"], folder="Beacons", shadows=False)
        lens.set_actor_label(f"BeaconLens_{i}")
        lenses.append(lens)
        light = spawn(unreal.PointLight, (bx + 24, by, bz + 32), label=f"BeaconLight_{i}", folder="Beacons")
        lc = light.light_component
        lc.set_mobility(unreal.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
        lc.set_editor_property("intensity", BEACON_LUMENS)
        lc.set_editor_property("light_color", unreal.Color(r=BEACON_COLOR[0], g=BEACON_COLOR[1], b=BEACON_COLOR[2], a=255))
        lc.set_editor_property("attenuation_radius", 1400.0)
        lc.set_editor_property("source_radius", 6.0)
        lc.set_editor_property("cast_shadows", False)
        lc.set_editor_property("volumetric_scattering_intensity", 1.2)
        beacons.append(light)
    # One more over the open dock door, inside.
    cylinder((OPEN_DOOR + DOOR_W / 2 + 60, -HY + 20, DOOR_H + 60), 9.0, 12.0, mats["rubber"], folder="Beacons")
    lens = cylinder((OPEN_DOOR + DOOR_W / 2 + 60, -HY + 20, DOOR_H + 78), 8.0, 24.0, mats["beacon"], folder="Beacons", shadows=False)
    lens.set_actor_label("BeaconLens_Dock")
    lenses.append(lens)
    light = spawn(unreal.PointLight, (OPEN_DOOR + DOOR_W / 2 + 60, -HY + 40, DOOR_H + 80), label="BeaconLight_Dock", folder="Beacons")
    lc = light.light_component
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
    lc.set_editor_property("intensity", BEACON_LUMENS)
    lc.set_editor_property("light_color", unreal.Color(r=BEACON_COLOR[0], g=BEACON_COLOR[1], b=BEACON_COLOR[2], a=255))
    lc.set_editor_property("attenuation_radius", 1200.0)
    lc.set_editor_property("source_radius", 6.0)
    lc.set_editor_property("cast_shadows", False)
    lc.set_editor_property("volumetric_scattering_intensity", 1.2)
    beacons.append(light)
    return beacons, lenses


# --- Lights ----------------------------------------------------------------------------------------------------------------------
def high_bays(mats):
    """High-bay lamps over the aisles: the lamp scan hanging from the trusses' bottom chord, a glowing diffuser disc and a
    spot light pointing down."""
    lamp_h = size_of("hanging_industrial_lamp")[2] * LAMP_SCALE
    n = 0
    for y in LAMP_ROWS:
        for x in LAMP_PLAN[y]:
            top = ROOF - 110.0
            place_centred("hanging_industrial_lamp", (x, y), top - lamp_h, 0.0, LAMP_SCALE, folder="Lamps", shadows=False)
            place(unreal.load_asset("/Engine/BasicShapes/Cylinder"), (x, y, top - lamp_h + 1.0), 0.0,
                  (LAMP_DISC / 50.0, LAMP_DISC / 50.0, 0.01), folder="Lamps", materials={0: mats["lamp_glow"]}, shadows=False)
            s = spawn(unreal.SpotLight, (x, y, top - lamp_h - 4.0), (0.0, -90.0, 0.0), label=f"HighBay_{n}", folder="Lamps")
            c = s.light_component
            c.set_mobility(unreal.ComponentMobility.MOVABLE)
            c.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
            c.set_editor_property("intensity", HIGHBAY_LUMENS)
            c.set_editor_property("use_temperature", True)
            c.set_editor_property("temperature", 4800.0)
            c.set_editor_property("attenuation_radius", 1600.0)
            c.set_editor_property("outer_cone_angle", 62.0)
            c.set_editor_property("inner_cone_angle", 30.0)
            c.set_editor_property("source_radius", 18.0)
            c.set_editor_property("volumetric_scattering_intensity", 1.5)
            c.set_editor_property("cast_shadows", True)
            n += 1
    return n


def yard_lights():
    for i, (x, y, yaw) in enumerate(STREET_LAMPS):
        place_centred("street_lamp_01", (x, y), 0.0, yaw, folder="Yard", shadows=False)   # its head would shadow its own light
        s = spawn(unreal.SpotLight, (x, y, size_of("street_lamp_01")[2] - 30.0), (0.0, -80.0, yaw + 180.0), label=f"Sodium_{i}", folder="Yard")
        c = s.light_component
        c.set_mobility(unreal.ComponentMobility.MOVABLE)
        c.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
        c.set_editor_property("intensity", SODIUM_LUMENS)
        c.set_editor_property("use_temperature", True)
        c.set_editor_property("temperature", 2100.0)
        c.set_editor_property("attenuation_radius", 3000.0)
        c.set_editor_property("outer_cone_angle", 70.0)
        c.set_editor_property("inner_cone_angle", 35.0)
        c.set_editor_property("source_radius", 12.0)
        c.set_editor_property("volumetric_scattering_intensity", 1.5)
    # Security light over the open door, outside.
    place_centred("security_light", (OPEN_DOOR, -HY - WALL - 10), DOOR_H + 60, 270.0, folder="Yard")
    s = spawn(unreal.SpotLight, (OPEN_DOOR, -HY - WALL - 40, DOOR_H + 60), (0.0, -55.0, -90.0), label="DockSecurity", folder="Yard")
    c = s.light_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
    c.set_editor_property("intensity", SODIUM_LUMENS * 0.35)
    c.set_editor_property("use_temperature", True)
    c.set_editor_property("temperature", 4300.0)
    c.set_editor_property("attenuation_radius", 1500.0)
    c.set_editor_property("outer_cone_angle", 60.0)
    c.set_editor_property("volumetric_scattering_intensity", 1.0)


# --- The dressing -------------------------------------------------------------------------------------------------------------
def dress():
    for folder, items in PROPS.items():
        for item in items:
            asset_id, centre, base, yaw = item[:4]
            scale = item[4] if len(item) > 4 else 1.0
            pitch = item[5] if len(item) > 5 else 0.0
            roll = item[6] if len(item) > 6 else 0.0
            place_centred(asset_id, centre, base, yaw, scale, folder=folder, pitch=pitch, roll=roll)


def staging(mats):
    """Pallets waiting at the dock (the dock floor, between the main aisle and the south wall)."""
    rnd = random.Random(LOAD_SEED + 1)
    for (cx, cy, yaw) in STAGING:
        top = pallet(cx, cy, 0.0, mats, rnd)
        load(rnd.choice(("boxes", "crates", "containers", "boxes")), cx, cy, top, 130.0, rnd, 0)


def build_map(mats):
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if assets.does_asset_exist(MAP):
        assets.delete_asset(MAP)
    if not les.new_level(MAP):
        raise RuntimeError("new_level failed")

    # Sky and atmosphere -----------------------------------------------------------------------------------------------------
    sky = place(unreal.load_asset("/Engine/BasicShapes/Sphere"), (0, 0, 0), scale=200000.0, label="SkyDome", folder="Lighting",
                materials={0: mats["sky"]}, shadows=False)
    sky.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    skylight = spawn(unreal.SkyLight, (0, 0, 2000), label="SkyLight", folder="Lighting")
    slc = skylight.light_component
    slc.set_mobility(unreal.ComponentMobility.MOVABLE)
    slc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_CAPTURED_SCENE)
    slc.set_editor_property("real_time_capture", True)
    slc.set_editor_property("intensity", SKYLIGHT_INTENSITY)
    fog = spawn(unreal.ExponentialHeightFog, (0, 0, 0), label="HeightFog", folder="Lighting")
    fc = fog.component
    fc.set_editor_property("fog_density", FOG_DENSITY)
    fc.set_editor_property("fog_height_falloff", 0.05)
    fc.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.02, 0.025, 0.035, 1.0))
    fc.set_editor_property("enable_volumetric_fog", True)
    fc.set_editor_property("volumetric_fog_scattering_distribution", 0.6)
    fc.set_editor_property("volumetric_fog_extinction_scale", VOL_EXTINCTION)
    fc.set_editor_property("volumetric_fog_albedo", unreal.Color(r=230, g=232, b=235, a=255))
    ppv = spawn(unreal.PostProcessVolume, (0, 0, 0), label="PostProcess", folder="Lighting")
    ppv.set_editor_property("unbound", True)
    s = ppv.settings
    for prop, value in POST.items():
        s.set_editor_property("override_" + prop, True)
        s.set_editor_property(prop, value)
    ppv.set_editor_property("settings", s)

    # Ground, floor and building -------------------------------------------------------------------------------------------
    plane = unreal.load_asset("/Engine/BasicShapes/Plane")
    place(plane, (0, -3000, -2.0), scale=(90.0, 60.0, 1.0), label="Yard", folder="Terrain", materials={0: mats["yard"]}, shadows=False)
    span_box(-HX - WALL, HX + WALL, -HY - WALL, HY + WALL, -20.0, 0.0, mats["floor"], folder="Terrain")
    south_wall(mats)
    other_walls(mats)
    roof(mats)
    slots, filled = fill_racks(mats)
    beacons, lenses = rack_ends(mats)
    staging(mats)
    dress()
    lamps = high_bays(mats)
    yard_lights()

    # The director: beacons flash on every GC cycle of the benchmark workload ---------------------------------------------------
    d = spawn(unreal.GCBShowcaseDirector, (0, 0, 0), label="GCDirector", folder="Workload")
    d.set_editor_property("beacon_lights", beacons)
    d.set_editor_property("beacon_lenses", lenses)
    log(f"{lamps} high-bay lamps, {len(beacons)} beacons, {slots} slots / {filled} pallets; actors per folder {COUNTS}")

    # The default pawn spawns at the PlayerStart; keep it far below the yard, out of every shot.
    spawn(unreal.PlayerStart, (0, 0, -20000), label="PlayerStart_OutOfView", folder="Gameplay")
    if not les.save_current_level():
        raise RuntimeError("save_current_level failed")
    log(f"map saved: {MAP}")


# --- Scene data (tuned by looking at preview renders) -----------------------------------------------------------------------
HDRI = "kloppenheim_04/kloppenheim_04_4k"
SKY_YAW = 0.0
SKY_INTENSITY = 1.0
SKYLIGHT_INTENSITY = 1.0
FOG_DENSITY = 0.008
VOL_EXTINCTION = 10.0
BEACON_RGB = (1.0, 0.38, 0.03)
BEACON_COLOR = (255, 120, 18)
BEACON_GLOW = 60.0
BEACON_LUMENS = 1800.0
HIGHBAY_LUMENS = 6000.0
SODIUM_LUMENS = 9000.0
LAMP_SCALE = 1.0
LAMP_DISC = 22.0
LAMP_ROWS = (915.0, 350.0, -310.0, -880.0)        # aisle centres and the dock floor
LAMP_X = (-1400.0, -800.0, -200.0, 400.0, 1000.0, 1500.0)
# Which lamps of each row are on: a night shift lights the aisles in use. Aisle 1 has every other lamp (pools of light
# and dark between them); the dock row stops short of the east corner, so the high corner view is clear.
LAMP_PLAN = {915.0: (-1400.0, -200.0, 1000.0), 350.0: LAMP_X, -310.0: LAMP_X, -880.0: LAMP_X[:-1]}
STREET_LAMPS = [(700.0, -2300.0, 90.0), (-1500.0, -2600.0, 90.0)]
POST = {
    "dynamic_global_illumination_method": unreal.DynamicGlobalIlluminationMethod.LUMEN,
    "reflection_method": unreal.ReflectionMethod.LUMEN,
    "auto_exposure_method": unreal.AutoExposureMethod.AEM_MANUAL,
    "auto_exposure_apply_physical_camera_exposure": False,
    "auto_exposure_bias": -2.0,
    "bloom_intensity": 0.7,
    "bloom_threshold": -1.0,
    "vignette_intensity": 0.4,
    "film_grain_intensity": 0.07,
    "scene_fringe_intensity": 0.15,
    "lumen_final_gather_quality": 2.0,
    "lumen_reflection_quality": 2.0,
    "lumen_scene_lighting_quality": 2.0,
}
PROPS = {}
STAGING = []


def set_props():
    """Everything placed by hand: (asset id, bounds centre (x, y), lowest point z, yaw[, scale, pitch, roll])."""
    PROPS.update({
        "Dock": [
            ("hand_truck", (380, -1080), 0, 200.0), ("WetFloorSign_01", (-260, -700), 0, 30.0),
            ("industrial_storage_cart", (-1450, -1080), 0, 0.0), ("tool_cart", (1520, -1060), 0, 180.0),
            ("portable_generator", (1640, -700), 0, 250.0), ("propane_tank", (-1730, -900), 0, 0.0),
            ("propane_tank", (-1730, -820), 0, 40.0), ("metal_trash_can", (1720, -1120), 0, 0.0),
            ("ladder_sectioned_01", (-1765, -400), 0, 90.0), ("Barrel_02", (-560, -1100), 0, 10.0),
            ("Barrel_02", (-500, -1140), 0, 70.0), ("metal_jerrycan", (1450, -1140), 0, 20.0),
            ("plastic_jerrycan", (1400, -1150), 0, 80.0), ("oil_tin", (1500, -1150), 0, 0.0),
        ],
        "Walls": [
            ("korean_fire_extinguisher_01", (-1770, 200), 0, 90.0), ("fire_alarm", (-HX + 4, 260), 150, 90.0),
            ("utility_box_01", (HX - 12, -300), 120, 270.0), ("security_camera_01", (HX - 30, -HY + 40), 600, 135.0),
            ("industrial_wall_lamp", (-HX + 10, -600), 420, 90.0), ("industrial_wall_lamp", (HX - 10, 600), 420, 270.0),
        ],
        "Office": [
            ("metal_office_desk", (1500, 960), 0, 180.0), ("classic_laptop", (1490, 975), size_of("metal_office_desk")[2], 200.0, 0.55),
            ("metal_stool_02", (1480, 860), 0, 30.0),
        ],
        "YardProps": [
            ("covered_car", (1700, -2200), 0, 100.0), ("concrete_road_barrier", (-600, -1900), 0, 0.0),
            ("concrete_road_barrier", (-350, -1900), 0, 0.0), ("modular_chainlink_fence", (0, -3400), 0, 0.0),
        ],
    })
    STAGING.extend([(-700.0, -900.0, 0.0), (-850.0, -900.0, 0.0), (-700.0, -1020.0, 0.0), (600.0, -760.0, 0.0),
                    (740.0, -760.0, 0.0), (1200.0, -950.0, 0.0)])


def enable_nanite_on_imported_materials():
    """Interchange's glTF material instances don't carry the Nanite usage flag; without it a cooked or -game run draws the
    default material on every Nanite mesh ("missing usage flag Nanite"). An instance-level usage override fixes that."""
    for path in assets.list_assets(ART, recursive=True, include_folder=False):
        mi = unreal.load_asset(path)
        if isinstance(mi, unreal.MaterialInstanceConstant) and not MEL.has_material_usage(mi, unreal.MaterialUsage.MATUSAGE_NANITE):
            MEL.set_material_usage_override(mi, unreal.MaterialUsage.MATUSAGE_NANITE, True, True)
            assets.save_loaded_asset(mi)


def main():
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game"], True)
    enable_nanite_on_imported_materials()
    set_props()
    # Yellow lines 14 cm in front of every rack face, and one along the dock floor's edge.
    lines = (tuple(y + 14.0 * facing for y, facing in RACKS) + (DOCK_LINE,),
             10.0, (RACK_X0 - 40, RACK_X0 + BAYS * BAY + 40), (0.85, 0.62, 0.05))
    mats = {
        "sky": make_sky(),
        "floor": make_surface("M_SC_Floor", "brushed_concrete", "xy", 350.0, (0.62, 0.64, 0.66), (0.03, 0.22), lines=lines),
        "yard": make_surface("M_SC_Yard", "asphalt_04", "xy", 300.0, (0.6, 0.6, 0.62), (0.05, 0.4)),
        "block_xz": make_surface("M_SC_Block_XZ", "concrete_block_wall", "xz", 240.0, (0.8, 0.8, 0.8), (0.6, 1.0)),
        "block_yz": make_surface("M_SC_Block_YZ", "concrete_block_wall", "yz", 240.0, (0.8, 0.8, 0.8), (0.6, 1.0)),
        "clad_xz": make_surface("M_SC_Clad_XZ", "corrugated_iron_03", "xz", 260.0, (0.42, 0.45, 0.5), (0.35, 0.8)),
        "clad_yz": make_surface("M_SC_Clad_YZ", "corrugated_iron_03", "yz", 260.0, (0.42, 0.45, 0.5), (0.35, 0.8)),
        "roof": make_surface("M_SC_Roof", "corrugated_iron_03", "xy", 260.0, (0.35, 0.36, 0.38), (0.35, 0.8)),
        "pallet": make_surface("M_SC_Pallet", "raw_wooden_floor_01", "xy", 120.0, (0.95, 0.85, 0.7), (0.55, 0.95)),
        "upright": make_surface("M_SC_Upright", "blue_metal_plate", "xz", 150.0, (1.0, 1.0, 1.0), (0.3, 0.7)),
        "shutter": make_surface("M_SC_Shutter", "painted_metal_shutter", "xz", 250.0, (0.9, 0.9, 0.9), (0.35, 0.8)),
        "beam": make_plain("M_SC_Beam", (0.85, 0.28, 0.02), 0.45),
        "truss": make_plain("M_SC_Truss", (0.16, 0.16, 0.17), 0.55, 0.6),
        "steel": make_plain("M_SC_Steel", (0.22, 0.22, 0.22), 0.45, 1.0),
        "yellow": make_plain("M_SC_Yellow", (0.8, 0.55, 0.02), 0.5),
        "rubber": make_plain("M_SC_Rubber", (0.02, 0.02, 0.02), 0.85),
        "dock_plate": make_plain("M_SC_DockPlate", (0.18, 0.18, 0.18), 0.4, 1.0),
        "lamp_glow": make_glow("M_SC_LampGlow", (1.0, 0.96, 0.9), 60.0),
        "beacon": make_beacon_lens(),
    }
    build_map(mats)


main()
