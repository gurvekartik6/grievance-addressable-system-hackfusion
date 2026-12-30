"""No provider calls, database or credentials required."""
import hashlib
import hmac
import json
import subprocess
import time
import unittest
import uuid
from generate_outbox import export, HERE


class OutboxWorkflow(unittest.TestCase):
    def test_graph(self):
        self.assertEqual(json.loads((HERE/'JanSahayak_Outbox.json').read_text()),export)
        self.assertFalse(export['active'])
        self.assertFalse(any(n['type'].endswith(('scheduleTrigger','postgres')) for n in export['nodes']))
        nodes={n['name']:n for n in export['nodes']}
        for edge in export['connections'].values():
            for branch in edge['main']:
                for step in branch:
                    self.assertIn(step['node'],nodes)
        self.assertEqual(nodes['Receive assignment event']['parameters']['authentication'],'headerAuth')
        self.assertEqual(nodes['Send signed completion']['parameters']['body'],'={{ $json.body }}')
        self.assertNotIn('credentials',json.dumps(export))

    def test_lifecycle_and_signature(self):
        validate=next(n['parameters']['jsCode'] for n in export['nodes'] if n['type'].endswith('.code'))
        stamp=str(int(time.time()))
        dispatch,source=str(uuid.uuid4()),str(uuid.uuid4())
        body=json.dumps(dict(dispatch_id=dispatch,event_id=source,status='completed'),separators=(',',':'))
        signature='sha256='+hmac.new(b'fixture',(stamp+'.'+body).encode(),hashlib.sha256).hexdigest()
        headers={'idempotency-key':dispatch,'x-jansahayak-timestamp':stamp,'x-jansahayak-signature':signature}
        def sample(kind):
            return dict(headers=headers,body=dict(dispatch_id=dispatch,event_id=source,event_type=kind))
        items=[sample(k) for k in ('grievance.submitted','offline.submitted','exotel.submitted',
               'execution.sla_breached','execution.sla_escalated','execution.officer_designated','lifecycle.closed',
               'execution.sla_alert','execution.officer_reassigned','execution.assignment_acknowledged',
               'execution.assignment_unavailable','lifecycle.resolution_proposed','lifecycle.resolved',
               'lifecycle.reopened','lifecycle.clarification_requested')]
        items+=[items[0],sample('unknown'),dict(items[0],headers={}),
                dict(items[0],body=dict(items[0]['body'],phone='private')),
                dict(items[0],headers={**headers,'x-jansahayak-timestamp':'1000000000'})]
        script="""const run=new Function('$input',process.argv[1]);
        console.log(JSON.stringify(JSON.parse(process.argv[2]).map(json=>run({first:()=>({json})})[0].json)))"""
        rows=json.loads(subprocess.check_output(['node','-e',script,validate,json.dumps(items)]))
        self.assertEqual(rows[0],rows[15])
        for row in rows[:16]:
            self.assertEqual(row['body'],body)
            self.assertEqual(row['signature'],signature)
        self.assertEqual(rows[16:],[{'valid':False}]*4)


if __name__=='__main__':
    unittest.main()
