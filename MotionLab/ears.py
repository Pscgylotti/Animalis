"""Two separately posed ears. Head turns and vertical acceleration excite a damped spring."""
from math import radians, exp, sin, tanh
import numpy as np
from mathutils import Vector as V, Quaternion as Q
from art import Geo, PAL
from solver import SCALE, X
from mounts import add_bones, host_transforms
from bake import multichannel

COLOURS = {
    "fox":   (("ff7c4e","ba294d"), ("5f2443","31203e"), ("fff3cb","ffb976"), ("f77878","b6375e")),
    "snow":  (("fffbe6","e0cae4"), ("9e85c8","584c96"), ("ffd1d6","ef789c"), ("ff9eaf","cc4481")),
    "night": (("4e4578","241d49"), ("2c274c","18162d"), ("ffe6ae","ff969d"), ("ed7791","a94982")),
}


def install(scene, arm, col, cfg):
    name, parent = cfg["id"], cfg["parent"]
    scale = cfg["size"]
    fur = COLOURS[cfg["pattern"]]
    PAL.update(zip(("earFur", "earTips", "earTuft", "earBlush"), fur))
    anchor = arm.data.bones[parent].tail_local.copy() + V(cfg["offset_m"])
    samples = host_transforms(scene, arm, parent)
    ears = []
    geo = Geo()
    for sign, side in ((1, "L"), (-1, "R")):
        key = f"ATT.{name}.{side}"
        base = anchor / SCALE + V((sign*1.13, .03, -.17))
        tip = base + V((sign*.76, .12, 2.26))*scale
        ears.append((key, parent, base*SCALE, tip*SCALE, False))

        # Tapered, rounded triangular shells with a dark tuft and inset pad.
        def layer(rows, material):
            loft = []
            for z, x, w, d, y in rows:
                p = base + V((sign*x, y, z))*scale
                loft.append((p.z, w*scale, d*scale, p.y, p.x))
            geo.loft(loft, material, key, 32, .87)
        layer([(-.27, .00, .46, .30,  .11), (.20, .04, .794, .518,  .045),
               (.46, .12, .807, .489, .03), (.91, .27, .684, .417,  .03),
               (1.36,.43, .50, .314, .05), (1.63,.54, .37, .265, .06),
               (1.94,.65, .221, .167, .09), (2.18,.74, .100, .090, .115),
               (2.26,.76, .015, .012, .12)],
              lambda i,j: "earTips" if i >= 5 else "earFur")
        layer([(.22,.04,.455,.11,-.34), (.54,.15,.568,.114,-.398),
               (1.04,.34,.375,.10,-.335), (1.47,.51,.18,.084,-.21),
               (1.84,.636,.016,.03,-.13)], "earTuft")
        layer([(.37,.08,.344,.055,-.483), (.63,.18,.369,.068,-.471),
               (1.01,.35,.243,.051,-.406), (1.42,.51,.014,.036,-.287)], "earBlush")
        for k in range(3):
            start = base + V((sign*(.17+k*.19),-.47,.36))*scale
            end = start + V((sign*(k-1)*.17,-.053,.35+.135*(k%2)))*scale
            geo.tube([(*start,.178*scale),(*start.lerp(end,.5),.137*scale),
                      (*end,.008)],"earTuft",key,12,div=3)
    add_bones(arm, name, ears)
    mesh = geo.build(arm["actor_id"]+" • "+name, col, arm, .022)

    fps = scene.render.fps / scene.render.fps_base
    def derivative(array):
        return np.gradient(array)*fps if len(array)>1 else np.zeros_like(array)
    heading = np.array([m.to_quaternion() @ V((0,-1,0)) for m in samples])
    turn = derivative(np.unwrap(np.arctan2(heading[:,0], -heading[:,1])))
    vertical = derivative(derivative(np.array([(m @ anchor).z for m in samples])))
    for sign, (key, *_) in zip((1,-1), ears):
        pb = arm.pose.bones[key]
        pb.rotation_mode = "QUATERNION"
        rest = arm.data.bones[key].matrix_local.to_quaternion()
        angle = vel = 0.
        values = []
        for i in range(len(samples)):
            # A short staggered flick, superimposed on the response to the head.
            t = i / fps
            phase = (t + (.34 if sign>0 else .22)) % 2.1 - 1.05
            flick = exp(-65*phase*phase) * sin(27*phase)
            target = (.21*flick + .12*tanh(.42*turn[i])*sign + .084*tanh(.12*vertical[i]))
            for _ in range(4):
                vel += (36**2 * (target-angle) - 42*vel)/(4*fps)
                angle += vel/(4*fps)
            swing = angle * cfg["follow"]
            pose = Q((0,1,0), sign*(radians(cfg["spread_deg"])+swing)) @ Q(X, .56*swing)
            values.append((rest.inverted() @ pose @ rest).normalized())
        multichannel(arm.animation_data.action, pb.path_from_id("rotation_quaternion"), values, key)
    scene.frame_set(scene.frame_start)
    return mesh
