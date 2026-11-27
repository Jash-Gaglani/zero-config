from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import config
from .db import Base, engine, SessionLocal
from .deps import HTTPExceptionWithBody
from .seed.seed import run_seed_if_empty

app = FastAPI(title="Enterprise API Management Toolkit")

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        run_seed_if_empty(db)
    finally:
        db.close()


@app.exception_handler(HTTPExceptionWithBody)
async def handle_tombstone(request: Request, exc: HTTPExceptionWithBody):
    return JSONResponse(status_code=exc.status_code, content=exc.body)


@app.exception_handler(StarletteHTTPException)
async def handle_http_exception(request: Request, exc: StarletteHTTPException):
    if isinstance(exc.detail, dict) and "error" in exc.detail:
        return JSONResponse(status_code=exc.status_code, content=exc.detail)
    return JSONResponse(status_code=exc.status_code, content={
        "error": {"code": "ERROR", "message": str(exc.detail), "details": {}}
    })


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError):
    issues = [{"path": ".".join(str(p) for p in e["loc"]), "message": e["msg"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={
        "error": {"code": "VALIDATION", "message": "Validation failed", "details": {"issues": issues}}
    })


@app.post("/api/admin/reset-seed")
def reset_seed():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        run_seed_if_empty(db)
    finally:
        db.close()
    return {"status": "reset"}


from .routers import catalog, governance, tester
app.include_router(catalog.router)
app.include_router(governance.router)
app.include_router(tester.router)
