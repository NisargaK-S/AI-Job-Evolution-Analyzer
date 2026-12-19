import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

from .errors import ApiError, register_handlers
from .runner import JobRunner
from .schemas import API_VERSION, AnalyzeRequest, AnalyzeResponse, Health, MatchRequest, MatchResponse, TitlesResponse
from .service import EngineService
from .settings import get_settings

logging.basicConfig(level=logging.INFO)


def create_app(engine: EngineService | None = None, runner: JobRunner | None = None) -> FastAPI:
    settings = get_settings()
    engine = engine or EngineService(settings)
    runner = runner or JobRunner(settings.analyze_timeout_s, settings.max_pending)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if engine.state == "idle":
            engine.start_background()      # loads in a background thread, so /v1/health answers while it warms up
        yield
        runner.shutdown()

    app = FastAPI(title="AI Job Evolution Analyzer API", version=API_VERSION, lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins,
                       allow_methods=["GET", "POST"], allow_headers=["*"])
    register_handlers(app)

    run = runner.run                   # bounded, deadline-aware execution (see runner.py)

    @app.get("/v1/health", response_model=Health)
    async def health():
        return engine.health()

    @app.post("/v1/match", response_model=MatchResponse)
    async def match(req: MatchRequest):
        return await run(engine.match, req.job_title.strip())

    @app.get("/v1/titles", response_model=TitlesResponse)
    async def titles(q: str = Query(min_length=2, max_length=120)):
        try:
            m = await run(engine.match, q.strip())
        except ApiError as e:
            if e.code == "BUSY":                       # autocomplete is best-effort: no suggestions while an analysis runs
                return TitlesResponse(suggestions=[])
            raise
        return TitlesResponse(suggestions=m.resolution.candidates)

    @app.post("/v1/analyze", response_model=AnalyzeResponse)
    async def analyze(req: AnalyzeRequest):
        return await run(engine.analyze, req)

    return app


app = create_app()
