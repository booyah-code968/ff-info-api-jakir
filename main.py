import os
import time
from typing import Any, Dict, Tuple
import httpx
from fastapi import FastAPI, HTTPException, Query

app = FastAPI(title="Free Fire UID Info API")

CACHE_TTL_SECONDS = 300  # ৫ মিনিট
_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}


@app.get("/")
def root() -> Dict[str, str]:
    return {"status": "OK", "service": "Free Fire UID Info API"}


@app.get("/api/v1/player/{uid}")
async def get_player_info(
    uid: str,
    region: str = Query(default="BD", min_length=2, max_length=5),
) -> Dict[str, Any]:
    if not uid.isdigit() or not (6 <= len(uid) <= 15):
        raise HTTPException(status_code=400, detail="Invalid Free Fire UID")

    normalized_region = region.upper()
    cache_key = f"{normalized_region}:{uid}"
    now = time.time()

    cached = _cache.get(cache_key)
    if cached and cached[0] > now:
        return {"cached": True, **cached[1]}

    base_url = os.getenv("FF_API_BASE_URL", "").strip()
    api_key = os.getenv("FF_API_KEY", "").strip()

    if not base_url:
        raise HTTPException(
            status_code=500,
            detail="FF_API_BASE_URL is not configured in Environment Variables",
        )

    headers = {}
    if api_key:
        headers["x-api-key"] = api_key

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                base_url,
                params={"uid": uid, "region": normalized_region},
                headers=headers,
            )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Upstream request failed: {exc}") from exc

    if response.status_code != 200:
        raise HTTPException(
            status_code=response.status_code,
            detail="Upstream API returned an error",
        )

    raw_data = response.json()
    payload = {
        "uid": uid,
        "region": normalized_region,
        "fetched_at": int(now),
        "data": raw_data,
    }
    _cache[cache_key] = (now + CACHE_TTL_SECONDS, payload)
    return {"cached": False, **payload}
