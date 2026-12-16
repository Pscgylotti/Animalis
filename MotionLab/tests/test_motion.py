"""Standard library regression tests. Run python -m unittest discover -s tests -v."""
import contextlib
import hashlib
import io
import json
import math
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import vmd
import motion
from vmd import Clip, LINE, REST, Track, bezier, slerp, sample_grid

EX=ROOT/'example'
def cli(*parts):
    args=motion.parser().parse_args(list(map(str,parts)))
    with contextlib.redirect_stdout(io.StringIO()) as out:
        args.run(args)
    return json.loads(out.getvalue())

class Interpolation(unittest.TestCase):
    def test_clock(self):
        self.assertEqual(sample_grid({},2)[0],[0,1,2])
        self.assertEqual(sample_grid({'in':1,'out':1,'rate':.65},5)[0],[1])
        frames,_=sample_grid(motion.data(EX/'remix.json'),1)
        self.assertEqual(len(frames),116)
        self.assertAlmostEqual(frames[-1],864.75)
        for d in ({'out':-1},{'rate':0},{'rate':math.nan},{'in':.5},{'in':6,'out':5},{'out':50000}):
            with self.assertRaises(ValueError):sample_grid(d,30)
    def test_bezier(self):
        self.assertEqual(bezier(LINE,.125),.125)
        self.assertAlmostEqual(bezier((0,127,127,127),.5),.875,places=4)
        self.assertLess(bezier((90,10,124,100),.5),.5)
    def test_quaternions(self):
        q=(0.,0.,0.,1.)
        self.assertEqual(slerp(q,(0,0,0,-1),.5),q)
        self.assertAlmostEqual(slerp(q,(0,0,1,0),.5)[2],math.sqrt(.5))
        self.assertEqual(vmd.norm((0,0,0,0)),q)
    def test_duplicate_and_hold(self):
        t=Track([(0,0,None),(9,1,None),(9,.9,None)],'morph')
        self.assertEqual(t(10),.9)
        self.assertEqual(t(-1),0)
        self.assertAlmostEqual(t(5),.5)
        t=Track([(3,(1,)*8,(LINE,)*6),(4,(2,)*8,(LINE,)*6)],'camera')
        self.assertEqual(t(3.75),(1,)*8)
        self.assertEqual(t(4),(2,)*8)
    def test_normalise(self):
        self.assertEqual(vmd.name('左足ＩＫ'.encode('cp932')+b'\0\xfd'),'左足IK')
        self.assertEqual(vmd.name('右親指２'),'右親指2')
    def test_invalid_data(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'bad.vmd'
            for raw in (b'wrong',b'Vocaloid Motion Data 0002',b'Vocaloid Motion Data 0002'.ljust(50,b'\0')+b'\xff'*4):
                p.write_bytes(raw)
                with self.assertRaises(ValueError):Clip(p)
    def test_synthetic_ik_switch(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'ik.vmd'
            key='左足ＩＫ'.encode('cp932')
            raw=struct.pack('<30s20sI',b'Vocaloid Motion Data 0002',b'Test',1)
            raw+=struct.pack('<15sI7f64s',key,0,*REST,bytes(64))
            raw+=struct.pack('<5I',0,0,0,0,2)
            raw+=struct.pack('<IBI20sB',3,1,1,key,0)
            raw+=struct.pack('<IBI20sB',6,1,1,key,1)
            p.write_bytes(raw)
            c=vmd.mirror_actor(Clip(p))
            self.assertTrue(c.enabled('右足IK',1));self.assertFalse(c.enabled('右足IK',3))
            vmd.write_dance(c,[4,5,6],Path(temp)/'part.vmd')
            c=Clip(Path(temp)/'part.vmd')
            self.assertFalse(c.enabled('右足IK',0));self.assertTrue(c.enabled('右足IK',2))
            self.assertEqual(c.raw['bones']['右足IK'],'右足ＩＫ'.encode('cp932'))

class Example(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clip=Clip(EX/'dance.vmd')
    def test_motion(self):
        s=self.clip.summary()
        self.assertEqual((s['bone_keys'],s['morph_keys'],s['last_frame']),(14160,1279,2809))
        self.assertEqual(self.clip.bone('unknown',123),REST)
        self.assertEqual(self.clip.morph('unknown',123),0.)
    def test_camera(self):
        c=Clip(EX/'camera.json')
        self.assertEqual(len(c.camera.frames),70)
        self.assertEqual(sum(y-x==1 for x,y in zip(c.camera.frames,c.camera.frames[1:])),29)
        self.assertTrue(all(math.isfinite(x) for k in range(2862) for x in c.camera(k)))
    def test_query(self):
        self.assertEqual(cli('find','快速转身')['hits'],7)
        self.assertEqual(cli('find','wink')['hits'],1)
        self.assertEqual(cli('like',316,'--limit',1)['matches'][0]['frame'],1120)
        with self.assertRaises(ValueError):cli('like',0)
    def test_round_trip_with_mirroring(self):
        with tempfile.TemporaryDirectory() as temp:
            f=Path(temp)/'试验片段.json'
            v=f.with_suffix('.vmd')
            r=cli('cut',790,865,f,'--rate',.65,'--leg',.86,'--front','--mirror')['recipe']
            self.assertNotIn('camera',r)
            self.assertEqual((f.parent/r['motion']).resolve(),(EX/'dance.vmd').resolve())
            self.assertEqual(cli('extract',f,v)['frames'],116)
            test=Clip(v)
            self.assertEqual(test.last,115)
            self.assertEqual(test.raw['bones']['右人指1'],self.clip.raw['bones']['右人指1'])
            for i in (0,1,23,44,79,102,115):
                t=790+i*.65
                for bone in self.clip.bones:
                    ref=vmd.reflect(self.clip.bone(bone,t))
                    self.assertLess(max(abs(x-y) for x,y in zip(ref,test.bone(vmd.other_side(bone),i))),1e-5)
                for name in self.clip.morphs:
                    self.assertAlmostEqual(self.clip.morph(name,t),test.morph(vmd.other_side(name),i),places=5)
            with self.assertRaises(FileExistsError):cli('extract',f,v)
    def test_indices(self):
        s=motion.data(EX/'analysis'/'motion.json')
        a=motion.data(EX/'analysis'/'study.json')
        self.assertEqual(len(a['signal']),s['frames'])
        self.assertTrue(all(len(x)==3*len(a['keys']) for x in a['xyz_mm']))
        self.assertEqual([i for cut in s['shots'] for i in range(cut['first'],cut['last']+1)],list(range(1,s['frames']+1)))
        self.assertTrue(all(1<=e['first']<=e['peak']<=e['last']<=s['frames'] for e in s['events']))
        self.assertTrue(s['qa']['finite'])
    def test_motion_comparison(self):
        base=EX/'analysis'
        r=cli('compare',base,'--range',300,350,'--ref-range',300,350)
        self.assertEqual(r['direction_error_deg']['max'],0)
        self.assertEqual(r['foot_contact_agreement'],1)
        t=cli('compare',EX/'experiments'/'remix','--ref-range',791,866)
        self.assertLess(t['direction_error_deg']['mean'],2)
        self.assertGreater(t['foot_contact_agreement'],.95)
        d=EX/'experiments'/'mirror'
        aligned=cli('compare',d,'--ref-range',791,866,'--mirror')
        wrong=cli('compare',d,'--ref-range',791,866)
        self.assertLess(aligned['direction_error_deg']['mean'],2)
        self.assertGreater(wrong['direction_error_deg']['mean'],10)
        with self.assertRaises(ValueError):cli('compare',d,'--range',0,1)
    def test_starter(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'new'/'dance.json'
            r=cli('init',EX/'dance.vmd',p,'--camera',EX/'camera.json')['recipe']
            self.assertEqual((p.parent/r['motion']).resolve(),(EX/'dance.vmd').resolve())
            self.assertFalse(r['show_title'])
            self.assertEqual(r['out'],2809)
            with self.assertRaises(FileExistsError):cli('init',EX/'dance.vmd',p)
            with self.assertRaises(ValueError):cli('init',EX/'camera.json',p.parent/'invalid.json')
    def test_packed_clips(self):
        for name in ('mirror','remix'):
            self.assertEqual(Clip(EX/(name+'.vmd')).last,115)
    def test_offline_page(self):
        with tempfile.TemporaryDirectory() as td:
            dest=Path(td)/'view.html'
            cli('review',dest)
            view=motion.read(dest)
            self.assertNotIn('__STUDY__',view)
            self.assertIn('"video":"WAVEFILE.mp4"',view)
            self.assertIn('"frames":2862',view)

if __name__=='__main__':unittest.main()
