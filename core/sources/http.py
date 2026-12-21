"""Cliente HTTP partilhado, com retries e throttling por anfitrião."""
from __future__ import annotations

import threading
import time
from urllib.parse import urlparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from ..config import HTTP_TIMEOUT, USER_AGENT

_sessions: dict[int, requests.Session] = {}
_last_call: dict[str, float] = {}
_lock = threading.Lock()

# intervalo mínimo entre pedidos ao mesmo anfitrião (segundos)
MIN_INTERVAL = {"api.gdeltproject.org": 5.5, "news.google.com": 1.0}


def http(total_retries: int = 3) -> requests.Session:
    if total_retries not in _sessions:
        s = requests.Session()
        retry = Retry(total=total_retries, backoff_factor=1.5,
                      status_forcelist=(429, 500, 502, 503, 504),
                      allowed_methods=("GET", "POST"))
        s.mount("https://", HTTPAdapter(max_retries=retry))
        s.mount("http://", HTTPAdapter(max_retries=retry))
        s.headers.update({"User-Agent": USER_AGENT})
        _sessions[total_retries] = s
    return _sessions[total_retries]


def get(url: str, *, max_retries: int | None = None, **kwargs) -> requests.Response:
    host = urlparse(url).netloc
    wait = MIN_INTERVAL.get(host, 0)
    if wait:
        with _lock:
            elapsed = time.time() - _last_call.get(host, 0)
            if elapsed < wait:
                time.sleep(wait - elapsed)
            _last_call[host] = time.time()
    kwargs.setdefault("timeout", HTTP_TIMEOUT)
    return http(max_retries if max_retries is not None else 3).get(url, **kwargs)
