import os
from contextlib import asynccontextmanager
from pathlib import Path

import psycopg
from fastapi import FastAPI

from tontine.assistant.router import router as assistant
from tontine.auth.router import router as auth
from tontine.metrics import instrument
from tontine.payments.router import router as payments
from tontine.rounds.router import router as rounds

ROOT = Path(__file__).resolve().parent.parent

@asynccontextmanager
async def lifespan(_: FastAPI):
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.execute((ROOT / "schema.sql").read_text())
    yield

app = FastAPI(lifespan=lifespan)
for r in (auth, rounds, payments, assistant):
    app.include_router(r)
instrument(app)
