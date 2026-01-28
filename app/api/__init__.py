"""API routers."""

from fastapi import APIRouter

from app.api import library, monitors, files, settings, notifications, artwork, browse, auth

api_router = APIRouter()

api_router.include_router(library.router, prefix="/library", tags=["library"])
api_router.include_router(monitors.router, prefix="/monitors", tags=["monitors"])
api_router.include_router(files.router, prefix="/files", tags=["files"])
api_router.include_router(settings.router, prefix="/settings", tags=["settings"])
api_router.include_router(notifications.router, prefix="/notifications", tags=["notifications"])
api_router.include_router(artwork.router, prefix="/artwork", tags=["artwork"])
api_router.include_router(browse.router, prefix="/browse", tags=["browse"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
