from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

from config import get_settings

SETTINGS = get_settings()  # fail fast on invalid production config

from observability import RequestIdMiddleware, configure_logging, configure_sentry, health_router

configure_logging(SETTINGS)
configure_sentry(SETTINGS)

from routers.application_router import router as application_router
from routers.auth_router import router as auth_router
from routers.calendar_router import router as calendar_router
from routers.connector_router import router as connector_router
from routers.discovery_router import router as discovery_router
from routers.feed_router import router as feed_router
from routers.github_router import router as github_router
from routers.growth_router import router as growth_router
from routers.job_router import router as job_router
from routers.match_router import router as match_router
from routers.notification_router import router as notification_router
from routers.profile_router import router as profile_router
from routers.resume_router import router as resume_router
from routers.review_router import router as review_router
from routers.resume_studio_router import router as resume_studio_router
from routers.today_router import router as today_router


app = FastAPI(
    title="CareerPilot API",
    version="2.0.0",
    description="Student-first job discovery, evidence matching, resume tailoring, and application tracking.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=SETTINGS.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

(Path(__file__).resolve().parent / "data" / "resumes").mkdir(parents=True, exist_ok=True)

app.add_middleware(RequestIdMiddleware)

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(calendar_router)
app.include_router(profile_router)
app.include_router(connector_router)
app.include_router(resume_router)
app.include_router(review_router)
app.include_router(discovery_router)
app.include_router(feed_router)
app.include_router(job_router)
app.include_router(match_router)
app.include_router(notification_router)
app.include_router(resume_studio_router)
app.include_router(github_router)
app.include_router(application_router)
app.include_router(growth_router)
app.include_router(today_router)


@app.get("/")
def root():
    return {"message": "CareerPilot API is running."}
