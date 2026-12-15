from fastapi import APIRouter

from app.api.routes import (
    auth,
    engagement,
    feedback,
    health,
    moderation,
    news,
    pipeline,
    provenance,
    push,
    seo,
    user_feed_preferences,
    user_library,
    user_listening,
)

api_router: APIRouter = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router)
api_router.include_router(user_library.router)
api_router.include_router(user_listening.router)
api_router.include_router(user_feed_preferences.router)
api_router.include_router(feedback.router)
api_router.include_router(engagement.router, prefix="/engagement", tags=["engagement"])
api_router.include_router(push.router, prefix="/push", tags=["push"])
api_router.include_router(news.router, prefix="/news", tags=["news"])
api_router.include_router(seo.router)
api_router.include_router(moderation.router, prefix="/moderation", tags=["moderation"])
api_router.include_router(pipeline.router, prefix="/pipeline", tags=["pipeline"])
api_router.include_router(provenance.router)
