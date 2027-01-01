from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db import init_db
from app.dashboard.router import router as dashboard_router
from app.news.router import router as news_router
from app.ipo.router import router as ipo_router
from app.stocks.router import router as stocks_router
from app.analysis.router import router as analysis_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Stock Manager API",
    version="1.0.0",
    lifespan=lifespan,
)

# =============================================================================
# CORS Configuration
# Allows the React frontend to communicate with FastAPI.
# =============================================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard_router)
app.include_router(news_router)
app.include_router(ipo_router)
app.include_router(stocks_router)
app.include_router(analysis_router)
