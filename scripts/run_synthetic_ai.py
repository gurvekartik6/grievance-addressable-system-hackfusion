"""Operator-only synthetic pipeline; never accepts free-text complaints."""
import argparse
import asyncio
from dotenv import load_dotenv

async def run(source):
    from backend.app.core.config import settings
    from scripts.isolated_target import require_isolated_target
    require_isolated_target(settings.database_url)
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.agents.gemini import Gemini
    from backend.app.agents.pipeline import run_synthetic
    from scripts.data_validation.loader import load_all_datasets
    async with AsyncSessionFactory() as db:
        result = await run_synthetic(db, Gemini(), load_all_datasets(), source, external_processing_allowed=True)
    print('Proposal generated; human review required; semantic references:', len(result['semantic']['evidence']))

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', required=True)
    parser.add_argument('--allow-external-synthetic', action='store_true')
    args = parser.parse_args()
    if not args.allow_external_synthetic: parser.error('Explicit synthetic processing opt-in required')
    load_dotenv(override=False)
    try: asyncio.run(run(args.source))
    except Exception: raise SystemExit('Synthetic pipeline failed; check isolated database and provider configuration') from None
