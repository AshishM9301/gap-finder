"""gap-finder ai — T-002 stub. T-004 replaces this with the real service."""

from fastapi import FastAPI

app = FastAPI(title="gap-finder ai", version="0.1.0")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
