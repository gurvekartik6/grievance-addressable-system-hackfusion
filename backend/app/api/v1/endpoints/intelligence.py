from uuid import UUID
from fastapi import APIRouter, Depends
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.agents.orchestration import preview_case
from scripts.data_validation.loader import load_all_datasets
router=APIRouter()
@router.get('/officer/grievances/{case_id}/intelligence')
async def preview(case_id:UUID, actor=Depends(principal), db=Depends(get_db_session)):
    return await preview_case(db,actor,case_id,load_all_datasets())
