"""使用模擬回覆驗證歷史策略，禁止實際網路連線。"""
import csv
import unittest
from unittest.mock import patch

import evaluate_exp011 as historical
import test_exp010 as baseline


class Historical(baseline.Evaluation):
    def setUp(self):
        super().setUp()
        for ctx in (patch.object(historical, 'OUT', self.out),
                    patch.object(baseline.e, 'main', historical.main)):
            ctx.start()
            self.addCleanup(ctx.stop)

    def test_bad_model(self):
        with patch.object(historical, 'MODEL', baseline.e.MODEL), self.assertRaises(ValueError):
            historical.main(['--host','127.0.0.1','--trial','1'])
        self.assertFalse(list(self.out.iterdir()))

    def test_five(self):
        for trial in range(1,6):
            folder, report, cmds = self.simulate(trial=trial)
            self.assertEqual(report['trained_steps'],9884)
            self.assertEqual(report['periods'],{'4':92})
            self.assertEqual(report['confirmed_moves'],100)
            self.assertTrue(report['greedy'])
            self.assertEqual(cmds[:7],['status','reset','status','distance','home','pose','distance'])
            with (folder/'evaluation.csv').open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual([int(r['action']) for r in rows],[3]+[4,6,5,7]*24+[4,6,5])
            self.assertEqual({(int(r['next_upper']),int(r['next_lower'])) for r in rows},
                             {(1600,1500),(1800,1500),(1800,1700),(1600,1700)})
        self.simulate()
        self.assertEqual(len(list(self.out.iterdir())),6)


if __name__=='__main__':
    unittest.main()
