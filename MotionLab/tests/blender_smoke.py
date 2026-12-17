"""Opt-in headless integration check. Run from MotionLab with python tests/blender_smoke.py."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT/"example"


def run(*args):
    result = subprocess.run([sys.executable, str(ROOT/"motion.py"), *map(str,args)],
                            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            env={**os.environ,"PYTHONUTF8":"1"})
    log = result.stdout.decode("utf8","replace")
    if result.returncode:
        raise RuntimeError(log[-2300:])
    return log


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def exercise(temp):
    a = temp/"actors"
    run("cut",645,664,temp/"clip.json","--recipe",EX/"duo.json")
    run("build",temp/"clip.json","--out",a,"--name","Duo","--mute")
    run("verify",a/"Duo.blend","--report",a)
    run("check-review",a/"Duo.blend","--report",a,"--out",a,"--percent",25,"--max-frames",2)
    review_report = read(a/"check-review.json")
    assert review_report["camera_checked"] and review_report["ok"]
    for rel in review_report["rendered_frames"].values():
        assert (a/rel).is_file()
    run("render",a/"Duo.blend",a/"short.mp4","--percent",25,"--range",1,2)
    assert (a/"short.mp4").is_file() and (a/"short.mp4").stat().st_size > 512
    run("glb",a/"Duo.blend",a/"pair.glb")
    run("verify",a/"pair.glb","--report",a)
    check = read(a/"glb-reimport.json")
    assert check["ok"] and check["evaluated"] == 20
    assert [x["bones"] for x in check["actors"]] == [72,74]
    assert sum(x["attachment_probe_checks"] for x in check["actors"]) == 20*3*18
    run("viewer",a/"pair.glb",temp/"player.html","--report",a)
    run("review",temp/"review.html","--report",a,"--actor","Sola")
    assert "__PAYLOAD__" not in (temp/"player.html").read_text(encoding="utf8")
    assert "Sola" in (temp/"review.html").read_text(encoding="utf8")
    run("glb",a/"Duo.blend",a/"solo.glb","--actor","Kuri")
    run("verify",a/"solo.glb","--report",a)
    assert read(a/"glb-reimport-Kuri.json")["bones"] == 72
    run("glb",a/"Duo.blend",a/"body.glb","--actor","Sola","--rest")
    # Load the exported body under a new id, give it another motion, and
    # share the scene with a second instance of the same built-in model.
    body = {"id":"Guest","model":"glb","asset":"actors/body.glb",
            "motion":str(EX/"mirror.vmd"),"source_offset":-645,
            "attachments":[{"type":"tail","segments":6,"pattern":"rings"}]}
    config = read(temp/"clip.json")
    config["actors"] = [{"id":"A","model":"kuri"},{"id":"B","model":"kuri","mirror":True},body]
    (temp/"second.json").write_text(json.dumps(config),encoding="utf8")
    b = temp/"reuse"
    run("build",temp/"second.json","--name","Reuse","--out",b,"--mute")
    run("verify",b/"Reuse.blend","--report",b)
    run("glb",b/"Reuse.blend",b/"reuse.glb")
    run("verify",b/"reuse.glb","--report",b)
    assert [x["bones"] for x in read(b/"glb-reimport.json")["actors"]] == [64,64,70]
    assert read(b/"actors/03/motion.json")["source_start"] == 0
    print("OK. Two-actor and three-actor builds, centred export, rest model reuse, animated GLB and both offline players.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="animalis-") as directory:
        exercise(Path(directory))
