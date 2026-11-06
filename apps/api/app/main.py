"""gap-finder api — T-002 stub. T-003 replaces this with the real service."""

from fastapi import FastAPI

app = FastAPI(title="gap-finder api", version="0.1.0")


@app.get("/api/v1/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
