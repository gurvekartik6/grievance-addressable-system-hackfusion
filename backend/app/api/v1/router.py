
from fastapi import APIRouter

from backend.app.api.v1.endpoints import departments, health

router = APIRouter()

router.include_router(
    health.router,
    prefix="/health",
    tags=["Health"],
)

router.include_router(
    departments.router,
    prefix="/departments",
    tags=["Departments"],
)

from backend.app.api.v1.endpoints import categories
router.include_router(categories.router, prefix='/categories', tags=['Categories'])

from backend.app.api.v1.endpoints import citizen
router.include_router(citizen.router, tags=['Citizen'])

from backend.app.api.v1.endpoints import reviews
router.include_router(reviews.router, tags=["Review"])

from backend.app.api.v1.endpoints import intelligence
router.include_router(intelligence.router,tags=['Intelligence'])

from backend.app.api.v1.endpoints import execution
router.include_router(execution.router,tags=['Execution'])

from backend.app.api.v1.endpoints import civic
router.include_router(civic.router,tags=['Civic intelligence'])

from backend.app.api.v1.endpoints import workspace
router.include_router(workspace.router,tags=['Workspace'])

from backend.app.api.v1.endpoints import lifecycle
router.include_router(lifecycle.router,tags=['Lifecycle'])

from backend.app.api.v1.endpoints import enrollment
router.include_router(enrollment.router,tags=['Staff enrollment'])

from backend.app.api.v1.endpoints import operations
router.include_router(operations.router,tags=['Operations'])

from backend.app.api.v1.endpoints import assistance
router.include_router(assistance.router,tags=['Agent assistance'])

from backend.app.api.v1.endpoints import staff_email
router.include_router(staff_email.router,tags=['Staff email access'])

from backend.app.api.v1.endpoints import department_policies
router.include_router(department_policies.router, tags=['Department policies'])

from backend.app.api.v1.endpoints import demo
router.include_router(demo.router,tags=['Isolated demo'])

from backend.app.api.v1.endpoints import communication
router.include_router(communication.router,tags=['Isolated communication'])

from backend.app.api.v1.endpoints import devops
router.include_router(devops.router,tags=['DevOps'])

from backend.app.api.v1.endpoints import civic_access
router.include_router(civic_access.router,tags=['Civic access'])

from backend.app.api.v1.endpoints import community
router.include_router(community.router,tags=['Community incidents'])

from backend.app.api.v1.endpoints import offline_sync
router.include_router(offline_sync.router, tags=['Offline synchronization'])

from backend.app.api.v1.endpoints import offline_attachments
router.include_router(offline_attachments.router, tags=['Offline attachments'])
from backend.app.api.v1.endpoints import policy_releases
router.include_router(policy_releases.router, tags=["Policy releases"])

from backend.app.api.v1.endpoints import case_history
router.include_router(case_history.router,tags=['Case history'])

from backend.app.api.v1.endpoints import voice
router.include_router(voice.router, prefix="/voice", tags=["Voice"])
