"""Durable demo graph factory; caller must isolate and authorize threads."""
from contextlib import contextmanager
from backend.app.agents.workflow import build_graph

@contextmanager
def durable_demo_graph(datasets, connection_string):
    from langgraph.checkpoint.postgres import PostgresSaver
    with PostgresSaver.from_conn_string(connection_string) as saver:
        # Provision saver.setup() separately with a migration role.
        yield build_graph(datasets, saver)
