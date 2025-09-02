from typing import Type, Any, Dict, Optional
from pydantic import BaseModel, Field
from urllib.parse import quote_plus
import os
import requests
import threading
import time
from time import monotonic

from crewai.tools import BaseTool

from .rate_limiter import TokenBucketRateLimiter


class EstateIntelInput(BaseModel):
    """Input schema for EstateIntelTool.

    Fields:
    - query: search string (location, estate name, filters, etc.)
    - api_key: optional API key to override the environment variable
    - endpoint: which Estate Intel endpoint to call (locations/prices/indices/property)
    - cache_ttl: optional cache TTL (seconds) for identical requests
    """
    query: Optional[str] = Field(None, description="Search query for listings (location, keywords, etc.)")
    api_key: Optional[str] = Field(None, description="Optional API key to override ESTATE_INTEL_API_KEY")
    sector: Optional[str] = Field(None, description="Property sector (e.g. residential, land)")
    country_code: Optional[str] = Field(None, description="Optional country code to filter results, e.g. 'NG'")
    slug: Optional[str] = Field(None, description="Optional area slug to filter results")
    limit: Optional[int] = Field(None, description="Optional maximum number of results to return")
    endpoint: Optional[str] = Field("locations", description="API endpoint to call: locations|prices|indices|property")
    cache_ttl: Optional[int] = Field(300, description="Time in seconds to cache identical responses (default 300s)")


# Shared process-wide rate limiter. Configure with environment variables if needed.
_RPS = float(os.getenv("ESTATE_INTEL_RPS", "1"))
_BURST = int(os.getenv("ESTATE_INTEL_BURST", "5"))
_RATE_LIMITER = TokenBucketRateLimiter(rate=_RPS, capacity=_BURST)

# Simple in-memory TTL cache for API responses: {cache_key: (timestamp, data)}
_CACHE: Dict[str, Any] = {}
_CACHE_LOCK = threading.Lock()


class EstateIntelTool(BaseTool):
    """Tool to fetch real estate data from Estate Intel API and related endpoints.

    - Uses a shared token-bucket rate limiter to avoid exceeding free-plan limits.
    - Supports multiple endpoints via the `endpoint` input field.
    - Uses a small in-memory TTL cache to avoid repeated identical requests.
    """

    name: str = "estate_intel_tool"
    description: str = "Fetch live real estate data (listings, pricing, availability, indices) from Estate Intel API"
    args_schema: Type[BaseModel] = EstateIntelInput

    def _make_cache_key(self, url: str, params: dict, headers: dict) -> str:
        key = f"{url}|{sorted(params.items())}|{headers.get('API-KEY','')[:6]}"
        return quote_plus(key)

    def _cached_get(self, url: str, headers: dict, params: dict, ttl: int) -> Any:
        cache_key = self._make_cache_key(url, params, headers)
        now = monotonic()
        with _CACHE_LOCK:
            item = _CACHE.get(cache_key)
            if item:
                ts, data = item
                if now - ts < ttl:
                    return data
                else:
                    del _CACHE[cache_key]

        # Acquire a token from the shared limiter before making the request
        _RATE_LIMITER.consume()

        resp = requests.get(url, headers=headers, params=params, timeout=15)
        try:
            data = resp.json()
        except Exception:
            data = {"raw_text": resp.text}

        with _CACHE_LOCK:
            _CACHE[cache_key] = (now, data)

        return data, resp.status_code

    def _build_url(self, endpoint: str, slug: Optional[str] = None) -> str:
        base = "https://api.estateintel.com"
        if endpoint == "locations":
            return f"{base}/locations"
        if endpoint == "prices":
            return f"{base}/prices"
        if endpoint == "indices":
            return f"{base}/indices"
        if endpoint == "property" and slug:
            return f"{base}/properties/{quote_plus(slug)}"
        # default
        return f"{base}/locations"

    def _run(
        self,
        query: Optional[str] = None,
        api_key: Optional[str] = None,
        sector: Optional[str] = None,
        country_code: Optional[str] = None,
        slug: Optional[str] = None,
        limit: Optional[int] = None,
        endpoint: str = "locations",
        cache_ttl: int = 300,
    ) -> Dict[str, Any]:
        """Run the tool.

        Parameters mirror the `EstateIntelInput` model. The `endpoint` parameter
        controls which Estate Intel resource is fetched. Results are cached for
        `cache_ttl` seconds to reduce repeated calls.
        """
        key = api_key or os.getenv("ESTATE_INTEL_API_KEY") or "YOUR_API_KEY_HERE"

        url = self._build_url(endpoint=endpoint, slug=slug)

        headers = {
            "API-KEY": key,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

        params: Dict[str, Any] = {}
        if sector:
            params["sector"] = sector
        if country_code:
            params["country_code"] = country_code
        if slug:
            params["slug"] = slug
        if query:
            params["q"] = query

        try:
            # Use the cached-get wrapper which also enforces rate limiting
            result, status = self._cached_get(url, headers=headers, params=params, ttl=cache_ttl)

            if status != 200:
                return {"error": "non-200 response", "status_code": status, "body": result}

            # If the endpoint returned a top-level results list, keep it
            if isinstance(result, dict) and "results" in result and isinstance(result["results"], list):
                results = result["results"]
            else:
                # Try common shapes
                if isinstance(result, dict):
                    data = result.get("data") or result
                    results = data.get("locations") or data.get("prices") or data.get("indices") or data.get("results") or []
                elif isinstance(result, list):
                    results = result
                else:
                    results = []

            # Apply client-side filters when relevant (locations)
            if endpoint == "locations":
                # If results are dicts, apply field-based filtering; otherwise
                # return raw results unchanged (useful for mocked/simple tests).
                if all(isinstance(loc, dict) for loc in results):
                    q_lower = (query or "").strip().lower()

                    def matches(loc: dict) -> bool:
                        if slug and (loc.get("slug", "") or "").lower() != slug.lower():
                            return False
                        if country_code and (loc.get("country_code", "") or "").lower() != country_code.lower():
                            return False
                        if q_lower:
                            name = (loc.get("name", "") or "").lower()
                            city = (loc.get("city", "") or "").lower()
                            return q_lower in name or q_lower in city
                        return True

                    filtered = [loc for loc in results if matches(loc)]
                else:
                    # Non-dict results (e.g., simple lists from tests); don't attempt to filter
                    filtered = results
            else:
                filtered = results

            if limit is not None and isinstance(limit, int) and limit > 0:
                filtered = filtered[:limit]

            return {"success": True, "count": len(filtered), "results": filtered}

        except Exception as exc:
            return {"error": "request_exception", "message": str(exc)}
