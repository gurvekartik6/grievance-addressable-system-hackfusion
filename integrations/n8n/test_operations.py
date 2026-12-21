from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import unittest
from backend.app.services.n8n_operations import notices


class Operations(unittest.TestCase):
    def test_daily(self):
        now = datetime.now(timezone.utc)
        old = now - timedelta(days=2)
        cases = [(1, 'A', old, 'o', old)] * 2 + [(2, 'B', None, 'z', now)]
        staff = [('a','A','staff_department'), ('o','A','staff_officer'), ('z','B','staff_officer'),
                 ('admin',None,'demo_admin'), ('c',None,'citizen'), ('x','B','staff_officer')]
        results = list(notices(cases, staff, now))
        self.assertEqual(results, list(notices(cases, staff, now)))
        self.assertEqual([r['recipient_user_id'] for r in results], ['a','o','admin'])
        self.assertEqual(results[0]['payload']['overdue'], 1)
        self.assertEqual(results[1]['payload']['pending'], 1)
        self.assertNotEqual(results[0]['id'], next(notices(cases, staff, now+timedelta(days=1)))['id'])

    def test_schedule(self):
        data = json.loads(Path(__file__).with_name('JanSahayak_Daily.json').read_text())
        self.assertEqual(data['settings']['timezone'], 'Asia/Kolkata')
        self.assertEqual(data['nodes'][1]['parameters']['genericAuthType'], 'httpHeaderAuth')
        self.assertFalse(data['active'])
