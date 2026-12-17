"""Durable stage outputs only. Raw complaint data stays in the local closure."""
from sqlalchemy.engine import make_url
from backend.app.core.config import settings
from backend.app.agents.workflow import build_intake_graph

def checkpoint_connection():
    url=make_url(settings.database_url)
    mode=settings.database_ssl
    query={'sslmode':mode,'connect_timeout':'10','options':'-c statement_timeout=15000 -c lock_timeout=5000'}
    if mode=='verify-full':
        import certifi
        query['sslrootcert']=certifi.where()
    value=url.set(drivername='postgresql',host=url.host.replace('-pooler.','.'),query=query).render_as_string(hide_password=False)
    base,params=value.split('?',1)
    return base+'?'+params.replace('+','%20')

def resume_intake(datasets,local_state,thread, *, active_snapshot=False):
    from langgraph.checkpoint.postgres import PostgresSaver
    config={'configurable':{'thread_id':thread}}
    with PostgresSaver.from_conn_string(checkpoint_connection()) as saver:
        graph=build_intake_graph(datasets,checkpointer=saver,local_context=local_state,active_snapshot=active_snapshot)
        saved=graph.get_state(config)
        if saved.values:
            result=graph.invoke(None,config) if saved.next else saved.values
        else:
            result=graph.invoke({'stages':[]},config)
        if result.get('outcome') not in ('human_review_required','clarification_required'):
            raise ValueError('Advisory outcome unavailable')
        return result
