"""Explicit opt-in live diagnostics. No secrets or exception details printed."""
import argparse
import asyncio
import os
from sqlalchemy import text
from dotenv import load_dotenv
from backend.app.agents.gemini import Gemini

async def check(production_main=False):
    load_dotenv(override=False)
    results={}
    try:
        from backend.app.core.config import settings
        from scripts.isolated_target import require_isolated_target
        if production_main:
            from sqlalchemy.engine import make_url
            if not settings.database_url or make_url(settings.database_url).host != os.getenv('JANSAHAYAK_MAIN_DB_HOST') or settings.environment != 'production' or settings.database_ssl != 'verify-full':
                raise ValueError('Production host or TLS mismatch')
        else:
            require_isolated_target(settings.database_url)
        from backend.app.infrastructure.database.session import AsyncSessionFactory
        async with AsyncSessionFactory() as db:
            await db.execute(text('SELECT 1'))
        results['Neon']='PASS'
    except Exception: results['Neon']='FAIL or unconfigured'
    try:
        g=Gemini(); await asyncio.to_thread(g.classify,'Synthetic demo road issue',{'C001':'Road issue'})
        await asyncio.to_thread(g.embed,'Synthetic diagnostic')
        results['Gemini']='PASS'
        for language, complaint in [('en','Synthetic demo: road has a pothole'),('hi','सड़क पर गड्ढा है'),('mr','रस्त्यावर खड्डा आहे')]:
            try:
                proposal = await asyncio.to_thread(g.classify,complaint,{'C001':'Road issue'})
                results['Gemini-'+language]='PASS' if proposal.language==language else 'FAIL language mismatch'
            except Exception:
                results['Gemini-'+language]='FAIL'
    except Exception: results['Gemini']='FAIL or unconfigured'
    try:
        from langfuse import get_client
        if not all(os.getenv(k) for k in ('LANGFUSE_PUBLIC_KEY','LANGFUSE_SECRET_KEY')): raise ValueError()
        client=get_client()
        if not client.auth_check(): raise ValueError()
        with client.start_as_current_observation(name='synthetic-connection-check',as_type='span'):
            pass
        client.flush()
        results['Langfuse']='PASS'  # Authentication and flush; remote ingestion not independently verified
    except Exception: results['Langfuse']='FAIL or unconfigured'
    for k,v in results.items(): print(k,v)
    return all(v=='PASS' for v in results.values())

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--live',action='store_true'); parser.add_argument('--production-main',action='store_true'); args=parser.parse_args()
    if not args.live: parser.error('Explicit --live required')
    raise SystemExit(0 if asyncio.run(check(args.production_main)) else 1)
