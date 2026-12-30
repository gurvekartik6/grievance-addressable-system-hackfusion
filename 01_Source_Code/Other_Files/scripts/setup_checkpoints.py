"""Explicit production-main checkpoint provisioning and synthetic recovery smoke test."""
import os
from uuid import uuid4
from dotenv import load_dotenv
from sqlalchemy.engine import make_url
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from backend.app.agents.workflow import build_reference_graph

def main():
    load_dotenv(override=False)
    from backend.app.core.config import settings
    url = make_url(settings.database_url)
    expected = os.environ.get("JANSAHAYAK_MAIN_DB_HOST")
    if not expected or url.host != expected or settings.environment != "production" or settings.database_ssl != "verify-full":
        raise SystemExit("Explicit production main host and verified TLS required")
    direct = url.host.replace("-pooler.", ".")
    url = url.set(drivername="postgresql", host=direct, query={"sslmode":"verify-full", "sslrootcert":os.environ["PGSSLROOTCERT"]})
    conn = url.render_as_string(hide_password=False)
    ref = "synthetic-checkpoint-" + str(uuid4())
    config = {"configurable":{"thread_id":ref}}
    with PostgresSaver.from_conn_string(conn) as saver:
        saver.setup()
        graph = build_reference_graph(saver)
        graph.invoke({"case_id":ref,"version":1}, config)
        assert graph.get_state(config).next == ("review",)
        print("Checkpoint schema and interrupt PASS", flush=True)
    with PostgresSaver.from_conn_string(conn) as saver:
        graph = build_reference_graph(saver)
        state = graph.get_state(config)
        assert state.values["case_id"] == ref and state.values["version"] == 1
        assert state.next == ("review",)
        result = graph.invoke(Command(resume={"approved":False}), config)
        assert result["outcome"] == "manual_reconciliation_required"
        assert not graph.get_state(config).next
        print("Persistent recovery and resume PASS", flush=True)
    print("Synthetic test thread:", ref)

if __name__ == "__main__":
    main()
