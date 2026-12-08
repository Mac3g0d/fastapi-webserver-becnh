"""Minimal FastAPI app used for the server benchmark: exactly three GET endpoints."""
import asyncio

from fastapi import FastAPI
from fastapi.responses import PlainTextResponse

# PlainTextResponse is used as response_class (instead of the default JSON
# response) so there is no pydantic validation/JSON serialization of the
# return value: the handler's string goes straight to the body. This keeps the
# framework overhead minimal so the benchmark mostly measures the server.
app = FastAPI(
    docs_url=None, redoc_url=None, openapi_url=None,  # no extra routes
    default_response_class=PlainTextResponse,
)


@app.get("/ok", response_class=PlainTextResponse)
async def ok() -> str:
    return "ok"


@app.get("/sleep/250", response_class=PlainTextResponse)
async def sleep_250() -> str:
    await asyncio.sleep(0.25)
    return "ok"


@app.get("/sleep/1000", response_class=PlainTextResponse)
async def sleep_1000() -> str:
    await asyncio.sleep(1)
    return "ok"
