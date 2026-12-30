"""Offline validation; does NOT claim n8n or Postgres runtime execution."""
import json
import subprocess
import unittest
import uuid
from pathlib import Path
from generate_workflow import workflow

HERE = Path(__file__).resolve().parent

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.export = json.loads((HERE / "JanSahayak_Assignment_Workflow.json").read_text())
        self.nodes = {n["name"]: n for n in self.export["nodes"]}

    def test_export_matches_generator(self):
        self.assertEqual(self.export, workflow)
        self.assertFalse(self.export["active"])
        self.assertEqual(len(self.nodes), len(self.export["nodes"]))
        self.assertEqual(len({n["id"] for n in self.nodes.values()}), len(self.nodes))
        self.assertFalse(self.export["settings"]["saveManualExecutions"])
        for source, edges in self.export["connections"].items():
            self.assertIn(source, self.nodes)
            for branch in edges["main"]:
                for edge in branch:
                    self.assertIn(edge["node"], self.nodes)
        self.assertEqual(self.nodes["Receive assignment event"]["parameters"]["authentication"], "headerAuth")
        self.assertEqual(self.nodes["Receive assignment event"]["parameters"]["responseMode"], "responseNode")
        self.assertNotIn("credentials", json.dumps(self.export))
        self.assertNotIn("N8N_CALLBACK_SECRET", json.dumps(self.export))

    def test_validation(self):
        event = {"dispatch_id":str(uuid.uuid4()),"event_id":str(uuid.uuid4()),"event_type":"execution.officer_designated"}
        def item(body, header=None):
            return {"body":body,"headers":{"idempotency-key":event["dispatch_id"] if header is None else header,
                                         "authorization":"Bearer test-only-not-a-secret"}}
        good = [item(event)] + [item(dict(event,event_type=k)) for k in ('execution.officer_reassigned','execution.assignment_acknowledged','execution.assignment_unavailable','execution.sla_alert','lifecycle.resolution_proposed','lifecycle.resolved')]
        bad = [item(None), item([]), item("test"), item({}), item(dict(event,extra="private data")),
               item(dict(event,event_type="execution.invalid")),item(dict(event,event_type=None)),
               item(dict(event,dispatch_id="invalid")),item(dict(event,event_id="invalid")),
               item(dict(event,dispatch_id=123)),item(dict(event,event_id=None)),item(event,"wrong"),
               {"body": event,"headers":{}}, {"headers": {}}, item(dict(event,event_id=event["event_id"].upper()))]
        script = """
const run = new Function('$input', process.argv[1]);
const fixtures = JSON.parse(process.argv[2]);
const results = fixtures.map(json => run({first:() => ({json})})[0].json);
console.log(JSON.stringify(results));
"""
        result = subprocess.run(["node","-e",script,self.nodes["Validate event contract"]["parameters"]["jsCode"],
                                 json.dumps(good+bad)],capture_output=True,text=True,check=True)
        results = json.loads(result.stdout)
        self.assertEqual(results[:len(good)],[dict(valid=True,**x["body"]) for x in good])
        self.assertEqual(results[len(good):],[{"valid":False}]*len(bad))

    def test_callback_transport_contract(self):
        p = self.nodes["Send signed completion"]["parameters"]
        self.assertEqual(p["method"],"POST")
        self.assertEqual(p["url"],"https://jansahayak-api-cm0q.onrender.com/api/v1/webhooks/n8n")
        self.assertEqual(p["contentType"],"raw")
        self.assertEqual(p["body"],"={{ $json.body }}")
        self.assertFalse(p["options"]["redirect"]["redirect"]["followRedirects"])
        self.assertEqual({h["name"] for h in p["headerParameters"]["parameters"]},
                         {"X-Jansahayak-Timestamp","X-Jansahayak-Signature"})
        self.assertIn("received === true", self.nodes["Settle current lease"]["parameters"]["options"]["queryReplacement"])
        for name in ("Record event once","Settle current lease"):
            self.assertIn("$1::uuid", self.nodes[name]["parameters"]["query"])
            self.assertNotIn("{{", self.nodes[name]["parameters"]["query"])
        self.assertEqual(self.export["connections"]["Record event once"]["main"][0][0]["node"],"Acknowledge committed event")
        self.assertEqual(self.export["connections"]["Acknowledge committed event"]["main"][0][0]["node"],"Accepted event?")

if __name__ == "__main__":
    unittest.main(verbosity=2)
