from .auth import router as auth_router
from .users import router as users_router
from .training import router as training_router
from .incidents import router as incidents_router
from .uploads import router as uploads_router
# add to app/routes/__init__.py
from .promote import router as promote_router
from .ai_assistant import router as ai_assistant_router
