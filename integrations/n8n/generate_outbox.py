"""Reuse the assignment contract with FastAPI as the durable Neon journal."""
from copy import deepcopy
import json
from generate_workflow import HERE, workflow

export=deepcopy(workflow)
export['name']='JanSahayak — Lifecycle coordination with application outbox'
nodes={node['name']:node for node in export['nodes']}
receive=nodes['Receive assignment event']
receive['parameters']['path']='jansahayak-lifecycle'
receive['webhookId']='f256410b-2729-4ad2-88de-9695214701af'
validate=nodes['Validate event contract']['parameters']
validate['jsCode']=validate['jsCode'].replace("'lifecycle.closed'", """'lifecycle.closed','execution.sla_breached','execution.sla_escalated','offline.submitted','exotel.submitted'""").replace(
    'const valid =',"""const stamp=headers['x-jansahayak-timestamp'];
const signature=headers['x-jansahayak-signature'];
const valid = /^\\d{10,12}$/.test(stamp) && /^sha256=[a-f0-9]{64}$/.test(signature)
  && Math.abs(Date.now()/1000-Number(stamp))<300 &&""").replace(
    'event_type: body.event_type}',"""event_type: body.event_type, stamp, signature,
    body:JSON.stringify({dispatch_id:body.dispatch_id,event_id:body.event_id,status:'completed'})}""")
send=nodes['Send signed completion']
send['position']=[720,-100]
send['parameters']['options']['timeout']=7500
ack=nodes['Acknowledge committed event']['parameters']
ack['responseBody']='={{ $json.statusCode === 200 && $json.body?.received === true ? {accepted:true,dispatch_id:$("Validate event contract").first().json.dispatch_id} : {accepted:false} }}'
ack['options']['responseCode']='={{ $json.statusCode === 200 && $json.body?.received === true ? 200 : 502 }}'
edges=export['connections']
export['connections']={k:edges[k] for k in ['Receive assignment event','Validate event contract','Valid event?','Send signed completion']}
edges['Valid event?']['main'][0][0]['node']='Send signed completion'
edges['Send signed completion']['main'][0][0]['node']='Acknowledge committed event'
export['nodes']=[n for k,n in nodes.items() if k in export['connections'] or k in ('Reject invalid event','Acknowledge committed event')]
if __name__=='__main__':
    (HERE/'JanSahayak_Outbox.json').write_text(json.dumps(export,indent=2,ensure_ascii=False)+'\n')
