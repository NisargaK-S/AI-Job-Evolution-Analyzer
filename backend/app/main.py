import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

from .errors import ApiError, register_handlers
from .schemas import API_VERSION, AnalyzeRequest, AnalyzeResponse, Health, MatchRequest, MatchResponse, TitlesResponse
from .service import EngineService
from .settings import get_settings

logging.basicConfig(level=logging.INFO)


def create_app(engine: EngineService | None = None) -> FastAPI:
    settings = get_settings()
    engine = engine or EngineService(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if engine.state == "idle":
            engine.start_background()      # loads in a background thread, so /v1/health answers while it warms up
        yield

    app = FastAPI(title="AI Job Evolution Analyzer API", version=API_VERSION, lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins,
                       allow_methods=["GET", "POST"], allow_headers=["*"])
    register_handlers(app)

    async def run(fn, *args):
        try:
            return await asyncio.wait_for(run_in_threadpool(fn, *args), timeout=settings.analyze_timeout_s)
        except asyncio.TimeoutError:
            raise ApiError(504, "TIMEOUT", "The analysis took too long. Please try again.")

    @app.get("/v1/health", response_model=Health)
    async def health():
        return engine.health()

    @app.post("/v1/match", response_model=MatchResponse)
    async def match(req: MatchRequest):
        return await run(engine.match, req.job_title.strip())

    @app.get("/v1/titles", response_model=TitlesResponse)
    async def titles(q: str = Query(min_length=2, max_length=120)):
        m = await run(engine.match, q.strip())
        return TitlesResponse(suggestions=m.resolution.candidates)

    @app.post("/v1/analyze", response_model=AnalyzeResponse)
    async def analyze(req: AnalyzeRequest):
        return await run(engine.analyze, req)

    return app


app = create_app()
