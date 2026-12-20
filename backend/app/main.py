import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

from .errors import register_handlers
from .ratelimit import RateLimiter, dependency
from .runner import JobRunner
from .schemas import API_VERSION, AnalyzeRequest, AnalyzeResponse, Health, MatchRequest, MatchResponse, TitlesResponse
from .service import EngineService
from .settings import Settings, get_settings

logging.basicConfig(level=logging.INFO)


def create_app(engine: EngineService | None = None, runner: JobRunner | None = None,
               settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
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

    heavy_limit = dependency(RateLimiter(settings.rate_limit_heavy, name="heavy"), settings.trust_proxy)
    titles_limit = dependency(RateLimiter(settings.rate_limit_titles, name="titles"), settings.trust_proxy)

    run = runner.run                   # bounded, deadline-aware execution (see runner.py)

    @app.get("/v1/health", response_model=Health)
    async def health():
        return engine.health()

    @app.post("/v1/match", response_model=MatchResponse, dependencies=[Depends(heavy_limit)])
    async def match(req: MatchRequest):
        return await run(engine.match, req.job_title.strip())

    @app.get("/v1/titles", response_model=TitlesResponse, dependencies=[Depends(titles_limit)])
    async def titles(q: str = Query(min_length=2, max_length=120)):
        return engine.titles(q.strip())      # plain text search over the loaded title tables: instant, no runner needed

    @app.post("/v1/analyze", response_model=AnalyzeResponse, dependencies=[Depends(heavy_limit)])
    async def analyze(req: AnalyzeRequest):
        return await run(engine.analyze, req)

    return app


app = create_app()
