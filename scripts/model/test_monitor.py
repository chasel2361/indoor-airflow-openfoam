import json
import tempfile
import unittest
from parallel import solve
from pathlib import Path

import numpy as np

from monitor import decision, finite, run, stability, velocity_change


class TestMonitor(unittest.TestCase):
    def setUp(self):
        self.c = json.loads(Path(__file__).with_name('criteria.json').read_text())

    def test_parallel_restart_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = Path(tmp)
            (case/'100').mkdir()
            (case/'system').mkdir()
            (case/'system/controlDict').write_text('endTime 100;')
            for i in range(4):
                (case/f'processor{i}'/('0' if i==3 else '100')).mkdir(parents=True)
            with self.assertRaisesRegex(ValueError,'restart times disagree'):
                solve(case,100,200,4)
            with self.assertRaisesRegex(ValueError,'partition count'):
                solve(case,100,200,2)
            with self.assertRaisesRegex(ValueError,'matching --ranks'):
                solve(case,100,200,1)

    def test_volume_weight(self):
        old = np.array([[0,0,0],[1,0,0]])
        new = np.array([[1,0,0],[1,0,0]])
        self.assertAlmostEqual(velocity_change(old,new,np.array([1,3])),.5)

    def test_drift(self):
        s = np.zeros((40,14))
        s[20:,13] = .006
        stat = stability(s,np.r_[np.ones(20),np.ones(20)*1.11],self.c)
        self.assertGreater(stat['speed_ratio'],1)
        self.assertGreater(stat['pressure_ratio'],1)
        self.assertAlmostEqual(stat['speed_range'],0)

    def test_divergence(self):
        for bad in [np.nan,np.inf,1e30]:
            with self.assertRaises(FloatingPointError):
                finite(np.array([bad]))

    def test_reset_and_cap(self):
        row = {key:0 for key in self.c['residual']}
        row.update(iteration=500,flow=0,kitchen=.005,field=0,speed_range=0,
                   bounding=0,speed_ratio=0,pressure_ratio=0)
        self.assertEqual(decision(row,self.c,2),('CONTINUE',0,['kitchen']))
        row['iteration']=10000
        self.assertEqual(decision(row,self.c,0)[0],'NOT_CONVERGED')

    def test_replay_and_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = Path(tmp)
            (case/'criteria.json').write_text(json.dumps(self.c))
            np.savez(case/'monitor.npz',volumes=[.1,.2],gap_faces=[0],internal=1,
                     livingSupply=1,kitchenSupply=1,returnAir=1)
            for t in range(100,801,100):
                folder = case/str(t)
                folder.mkdir()
                fields = dict(U='(1 0 0)',k='.01',epsilon='.01')
                for field,val in fields.items():
                    (folder/field).write_text(f'internalField uniform {val};')
                (folder/'phi').write_text('''internalField uniform .075;
boundaryField {
 livingSupply {value uniform -.175;}
 kitchenSupply {value uniform -.075;}
 returnAir {value uniform .25;}
}''')
                probes = case/'postProcessing/seats'/str(t-100)
                probes.mkdir(parents=True)
                for field,val in [('U',' (1 0 0)'),('p',' 1')]:
                    (probes/field).write_text(''.join(str(i)+val*18+'\n' for i in range(t-90,t+1,10)))
                step = ''.join(f'Solving for {k}, Initial residual = 1e-7, Final residual = 0\n'
                               for k in self.c['residual'])
                log = ''.join(f'Time = {i}s\n{step}' for i in range(t-99,t+1))
                (case/f'log.foamRun.{t}').write_text(log+'End\n')
                if t==500:
                    self.assertEqual(run(case,False)[-1]['streak'],1)
            rows = run(case,False)
            self.assertEqual(rows[-1]['status'],'CONVERGED')
            self.assertEqual(rows[-1]['iteration'],700)
            self.assertEqual(len(run(case,False)),7)


if __name__=='__main__':
    unittest.main()
