"""Small REST client for scientific systems (ELN, registration, assay DB): auth, paging, retries."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request


class ApiError(RuntimeError):
    pass


class RestClient:
    def __init__(self, base_url: str, token: str | None = None, retries: int = 3, backoff: float = 0.5,
                 timeout: float = 15):
        self.base = base_url.rstrip("/")
        self.token, self.retries, self.backoff, self.timeout = token, retries, backoff, timeout

    def _request(self, method: str, path: str, params: dict | None = None, body: dict | None = None):
        url = f"{self.base}/{path.lstrip('/')}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        for attempt in range(self.retries + 1):
            try:
                req = urllib.request.Request(url, data=data, method=method, headers=headers)
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    return json.loads(r.read() or b"null")
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503, 504) and attempt < self.retries:
                    time.sleep(self.backoff * 2 ** attempt)
                    continue
                raise ApiError(f"{method} {url}: HTTP {e.code}") from e
            except urllib.error.URLError as e:
                if attempt < self.retries:
                    time.sleep(self.backoff * 2 ** attempt)
                    continue
                raise ApiError(f"{method} {url}: {e.reason}") from e

    def get(self, path, **params):
        return self._request("GET", path, params)

    def post(self, path, body):
        return self._request("POST", path, body=body)

    def paginate(self, path, page_size: int = 50, **params):
        """Follows {'items': [...], 'next_page': n | null} style paging."""
        page = 1
        while page:
            res = self.get(path, page=page, page_size=page_size, **params)
            yield from res["items"]
            page = res.get("next_page")
