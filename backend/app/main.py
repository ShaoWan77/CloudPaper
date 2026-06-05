from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import concepts, graph, papers, qa, tasks
from app.config import ALLOWED_ORIGIN_REGEX, ALLOWED_ORIGINS, APP_NAME, APP_VERSION
from app.database import init_db

app = FastAPI(title=APP_NAME, version=APP_VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=ALLOWED_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    init_db()


@app.get("/health")
def health():
    return {"status": "ok", "app": APP_NAME, "version": APP_VERSION}


app.include_router(papers.router, prefix="/api")
app.include_router(tasks.router, prefix="/api")
app.include_router(concepts.router, prefix="/api")
app.include_router(graph.router, prefix="/api")
app.include_router(qa.router, prefix="/api")
