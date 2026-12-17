"""Fast checks for multi-actor recipes and analysis selection. No Blender required."""
from pathlib import Path
import contextlib
import io
import json
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import cast_config as cast
import motion

EX = ROOT / "example"


def cli(*parts):
    args = motion.parser().parse_args(list(map(str, parts)))
    with contextlib.redirect_stdout(io.StringIO()) as out:
        args.run(args)
    return json.loads(out.getvalue())


def project(**kw):
    return dict(title="Cast test", motion="dance.vmd", **kw)


class Roster(unittest.TestCase):
    def test_legacy_defaults(self):
        cfg = project()
        actor, = cast.resolve(cfg)
        self.assertEqual(actor["id"], "Sola")
        self.assertEqual(actor["attachments"], [])
        self.assertEqual(actor["profile"], {"arm": 1, "leg": 1, "headset": True})
        self.assertNotIn("actors", cfg)

    def test_catalog_and_schema_agree(self):
        data = cli("catalog")
        self.assertEqual(set(data["models"]), set(cast.SCHEMA["properties"]["model"]["enum"]))
        self.assertEqual(set(data["attachments"]), {"tail","ears"})
        for key, part in data["attachments"].items():
            self.assertEqual(part["type"]["default"], key)
        self.assertEqual(data["attachments"]["tail"]["parent"]["default"], "pelvis")
        self.assertEqual(data["attachments"]["ears"]["parent"]["default"], "head")

    def test_default_profiles_and_position(self):
        cfg = project(actors=[dict(id="One", model="kuri"), dict(id="Two", model="kuri")])
        first, second = cast.resolve(cfg)
        self.assertEqual((first["x"],second["x"]),(-.98,.98))
        self.assertEqual(first["profile"]["leg"],.79)
        first["profile"]["leg"] = 1.2
        self.assertEqual(second["profile"]["leg"],.79)
        self.assertEqual(cast.resolve(cfg)[0]["profile"]["leg"],.79)

    def test_preflight_examples(self):
        for name, frames in [("project",2862),("indigo",112),("duo",150),("swap",24),("reuse",90)]:
            with self.subTest(name=name):
                self.assertEqual(cli("validate",EX/(name+".json"))["frames"],frames)
        a,b = cast.validate(EX/"duo.json")["actors"]
        self.assertTrue(a["mirror"])
        self.assertFalse(b["mirror"])
        self.assertEqual([p["type"] for p in b["attachments"]],["tail","ears"])
        self.assertEqual(cast.validate(EX/"reuse.json")["actors"][1]["profile"]["arm"],.94)

    def test_names_and_ambiguous_input(self):
        a = dict(id="One",model="sola")
        for cfg in [project(id="../x"), project(actors=[]), project(actors=[a]*9),
                    project(actors=[a,{**a,"id":"one"}]), project(actors=[a],mirror=True),
                    project(actors=[dict(a,source_offset=-1)]), project(model="unregistered"),
                    project(model="glb"), project(asset="x.glb"), project(profile={"extra":1}),
                    project(profile={"palette":{"teal":["blue"]}}), project(delivery={"width":1200}),
                    project(actors=[dict(a,x=float("nan"))]), project(mirror=1)]:
            with self.subTest(cfg=cfg),self.assertRaises(ValueError):
                cast.resolve(cfg)

    def test_attachment_guards(self):
        for x in [dict(type="exec"),dict(type="tail",segments=3),dict(type="tail",segments=17),
                  dict(type="tail",side=True),dict(type="tail",parent="head"),
                  dict(type="tail",offset_m=[0,1]),dict(type="tail",length_m=float("inf")),
                  dict(type="ears",segments=8),dict(type="ears",size=10),
                  dict(type="tail",pattern="Unknown"),dict(type="tail",follow=-.1)]:
            with self.subTest(part=x),self.assertRaises(ValueError):
                cast.resolve(project(attachments=[x]))
        with self.assertRaisesRegex(ValueError,"duplicate attachment"):
            cast.resolve(project(attachments=[dict(type="tail"),dict(type="ears",id="tAiL")]))
        actor, = cast.resolve(project(attachments=[dict(type="tail"),dict(type="tail",id="Second",side=-1)]))
        self.assertEqual([p["segments"] for p in actor["attachments"]],[8,8])

    def test_rest_asset(self):
        path = EX/"indigo-base.glb"
        raw = path.read_bytes()
        obj = json.loads(raw[20:20+struct.unpack_from("<I",raw,12)[0]])
        self.assertEqual(len(obj["skins"][0]["joints"]),64)
        self.assertFalse(obj.get("animations"))
        self.assertFalse(any("attachment" in n.get("extras",{}) for n in obj["nodes"]))
        self.assertAlmostEqual(cast.skin_info(path)["leg"],.92,places=5)
        with self.assertRaisesRegex(ValueError,"must match"):
            cast.resolve(project(model="glb",asset=path.name,profile={"leg":1.2}),EX)

    def test_bad_glb(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"invalid.glb"
            for data in [b"short",b"?"*45]:
                p.write_bytes(data)
                with self.assertRaises(ValueError):
                    cast.skin_info(p)
            for obj in [{"skins":[{},{}]}, {"skins":[{}],"buffers":[{"uri":"other.bin"}]}]:
                body = json.dumps(obj).encode()
                p.write_bytes(struct.pack("<4sIII4s",b"glTF",2,len(body)+20,len(body),b"JSON")+body)
                with self.assertRaises(ValueError):
                    cast.skin_info(p)


class Operations(unittest.TestCase):
    def test_cut_keeps_other_actor_and_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/"shot.json"
            src = motion.data(EX/"reuse.json")
            with self.assertRaisesRegex(ValueError,"--actor"):
                cli("cut",650,672,out,"--recipe",EX/"reuse.json","--leg",.9)
            self.assertFalse(out.exists())
            cfg = cli("cut",650,672,out,"--recipe",EX/"reuse.json","--leg",.9,"--actor","kUri")["recipe"]
            self.assertEqual(cfg["actors"][0]["profile"]["leg"],.9)
            self.assertEqual((out.parent/cfg["actors"][1]["asset"]).resolve(),EX/"indigo-base.glb")
            self.assertEqual(cfg["actors"][1]["attachments"],src["actors"][1]["attachments"])
            self.assertEqual(cli("validate",out)["frames"],23)

    def test_extract_needs_subject(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/"movement.vmd"
            with self.assertRaisesRegex(ValueError,"--actor"):
                cli("extract",EX/"duo.json",out)
            res = cli("extract",EX/"duo.json",out,"--actor","Kuri")
            self.assertTrue(res["mirror"])
            self.assertEqual(res["frames"],150)
            self.assertEqual(motion.Clip(out).last,149)

    def test_lookup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            actors=[{"id":"A","report":"."},{"id":"B","report":"actors/02"}]
            (root/"actors/02").mkdir(parents=True)
            (root/"actors.json").write_text(json.dumps({"actors":actors}))
            for i, item in enumerate(actors):
                data={"events":[{"first":1,"last":2,"label":"test","type":"turn","peak":1+i}]}
                (root/item["report"]/"motion.json").write_text(json.dumps(data))
            self.assertEqual(cli("find","turn","--report",root)["matches"][0]["peak"],1)
            self.assertEqual(cli("find","turn","--report",root,"--actor","b")["matches"][0]["peak"],2)
            with self.assertRaisesRegex(ValueError,"Unknown actor"):
                cli("find","turn","--report",root,"--actor","other")
            actors[0]["report"]="../escape"
            (root/"actors.json").write_text(json.dumps({"actors":actors}))
            with self.assertRaisesRegex(ValueError,"inside"):
                cast.reports(root)

if __name__ == "__main__":
    unittest.main()
