"""Generate a portable, credential-free n8n workflow export."""
import json
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
VALIDATE = """const item = $input.first().json;
const body = item.body;
const headers = item.headers || {};
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const eventTypes = new Set(['execution.officer_designated', 'execution.officer_reassigned','execution.assignment_acknowledged','execution.assignment_unavailable','execution.sla_alert','lifecycle.resolution_proposed','lifecycle.resolved','grievance.submitted','lifecycle.reopened','lifecycle.clarification_requested','lifecycle.closed']);
const valid = body !== null && typeof body === 'object' && !Array.isArray(body)
  && Object.keys(body).sort().join(',') === 'dispatch_id,event_id,event_type'
  && typeof body.dispatch_id === 'string' && uuid.test(body.dispatch_id)
  && typeof body.event_id === 'string' && uuid.test(body.event_id)
  && eventTypes.has(body.event_type)
  && headers['idempotency-key'] === body.dispatch_id;
return [{json: valid ? {valid: true, dispatch_id: body.dispatch_id, event_id: body.event_id,
  event_type: body.event_type} : {valid: false}}];"""
nodes = []
def add(name, type_, version, pos, params, **kw):
    nodes.append({"parameters":params,"id":str(uuid.uuid5(uuid.NAMESPACE_URL,"jansahayak:n8n:"+name)),
                  "name":name,"type":"n8n-nodes-base."+type_,"typeVersion":version,
                  "position":pos,**kw})
def boolean_if(name, pos, expr):
    add(name,"if",2.2,pos,{"conditions":{"options":{"caseSensitive":True,"leftValue":"","typeValidation":"strict","version":2},
        "conditions":[{"id":str(uuid.uuid5(uuid.NAMESPACE_URL,name)),"leftValue":expr,"rightValue":"",
        "operator":{"type":"boolean","operation":"true","singleValue":True}}],"combinator":"and"},"options":{}})
def postgres(name,pos,query,params=None):
    options={}
    if params:
        options["queryReplacement"]=params
    add(name,"postgres",2.6,pos,{"operation":"executeQuery","query":query,"options":options})
def respond(name,pos,body,status):
    add(name,"respondToWebhook",1.4,pos,{"respondWith":"json","responseBody":body,
         "options":{"responseCode":status}})

add("Receive assignment event","webhook",2,[0,0],{"httpMethod":"POST","path":"jansahayak-assignment-events",
    "authentication":"headerAuth","responseMode":"responseNode","options":{}},
    webhookId=str(uuid.uuid5(uuid.NAMESPACE_URL,"jansahayak:assignment-webhook")))
add("Validate event contract","code",2,[240,0],{"jsCode":VALIDATE})
boolean_if("Valid event?",[480,0],"={{ $json.valid }}")
respond("Reject invalid event",[720,180],'={{ {accepted:false,error:"invalid_event"} }}',400)
postgres("Record event once",[720,-100],
    "SELECT * FROM jansahayak_n8n.record_event($1::uuid, $2::uuid, $3::text)",
    "={{ [$json.dispatch_id, $json.event_id, $json.event_type] }}")
respond("Acknowledge committed event",[960,-100],
    '={{ $json.accepted === true ? {accepted:true,dispatch_id:$json.dispatch_id} : {accepted:false,error:"dispatch_conflict"} }}',
    "={{ $json.http_status }}")
boolean_if("Accepted event?",[1200,-100],"={{ $json.accepted === true }}")
add("Retry due callbacks","scheduleTrigger",1.2,[1200,200],{"rule":{"interval":[{"field":"minutes","minutesInterval":15}]}})
postgres("Claim and sign callback",[1440,0],"SELECT * FROM jansahayak_n8n.claim_callback()")
boolean_if("Callback available?",[1680,0],"={{ typeof $json.dispatch_id === 'string' && typeof $json.lease_id === 'string' && typeof $json.body === 'string' && typeof $json.signature === 'string' && typeof $json.stamp === 'string' }}")
add("Send signed completion","httpRequest",4.2,[1920,0],{
    "method":"POST","url":"https://jansahayak-api-cm0q.onrender.com/api/v1/webhooks/n8n",
    "sendHeaders":True,"headerParameters":{"parameters":[
        {"name":"X-Jansahayak-Timestamp","value":"={{ $json.stamp }}"},
        {"name":"X-Jansahayak-Signature","value":"={{ $json.signature }}"}]},
    "sendBody":True,"contentType":"raw","rawContentType":"application/json","body":"={{ $json.body }}",
    "options":{"timeout":15000,"redirect":{"redirect":{"followRedirects":False}},
               "response":{"response":{"fullResponse":True,"neverError":True,"responseFormat":"json"}}}})
nodes[-1]["onError"]="continueRegularOutput"
postgres("Settle current lease",[2160,0],
    "SELECT jansahayak_n8n.finish_callback($1::uuid, $2::uuid, $3::boolean) AS applied",
    "={{ [$('Claim and sign callback').first().json.dispatch_id, $('Claim and sign callback').first().json.lease_id, $json.statusCode === 200 && $json.body?.received === true] }}")

def one(name):
    return [{"node":name,"type":"main","index":0}]
def conn(*targets):
    return {"main":[one(t) if t else [] for t in targets]}
connections={
    "Receive assignment event":conn("Validate event contract"),
    "Validate event contract":conn("Valid event?"),
    "Valid event?":conn("Record event once","Reject invalid event"),
    "Record event once":conn("Acknowledge committed event"),
    "Acknowledge committed event":conn("Accepted event?"),
    "Accepted event?":conn("Claim and sign callback",None),
    "Retry due callbacks":conn("Claim and sign callback"),
    "Claim and sign callback":conn("Callback available?"),
    "Callback available?":conn("Send signed completion",None),
    "Send signed completion":conn("Settle current lease"),
}
workflow={"name":"JanSahayak — Assignment event journal and signed completion",
          "nodes":nodes,"connections":connections,"active":False,
          "settings":{"executionOrder":"v1","timezone":"Asia/Kolkata","executionTimeout":90,
                      "saveDataErrorExecution":"none","saveDataSuccessExecution":"none",
                      "saveManualExecutions":False,"saveExecutionProgress":False},
          "pinData":{},"tags":[]}
if __name__=="__main__":
    (HERE/"JanSahayak_Assignment_Workflow.json").write_text(json.dumps(workflow,indent=2,ensure_ascii=False)+"\n")
