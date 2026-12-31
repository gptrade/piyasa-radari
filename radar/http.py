"""HTTP yardımcıları: nazik User-Agent, zaman aşımı, tekrar deneme."""
from __future__ import annotations

import logging
import os
import time

import requests

log = logging.getLogger("radar.http")

# Bazı haber siteleri (ör. PR Newswire) bot kimlikli istekleri 404/403 ile reddediyor.
DEFAULT_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/128.0 Safari/537.36 piyasa-radari/1.0")
# SEC, iletişim e-postası içeren bir User-Agent ister: SEC_USER_AGENT secret'ında tanımla.
SEC_UA = os.environ.get("SEC_USER_AGENT") or "piyasa-radari research bot (set SEC_USER_AGENT)"

_session = requests.Session()

# Bu çalıştırmada başarısız olan istekler (panelde "Kaynak durumu" altında gösterilir).
FAILURES: list[tuple[str, str]] = []


# Bu çalıştırmada bağlantı kurulamayan sunucular: aynı turda yeniden denenmez. Bir sunucu çöktüğünde (ör. 31 Aralık'ta
# tcmb.gov.tr / evds) her istek 3 × 20 sn bekleyip turu 20 dk sınırına taşıyordu; ilk bağlantı hatasından sonra atlanır.
DEAD: dict[str, str] = {}
_CONN_ERRORS = (requests.ConnectionError, requests.Timeout)


def _host(url: str) -> str:
    from urllib.parse import urlparse
    return urlparse(url).netloc or url[:60]


def note_failure(url: str, reason: str) -> None:
    FAILURES.append((_host(url), reason))


def get(url: str, *, headers: dict | None = None, params: dict | None = None,
        timeout: int = 20, retries: int = 2) -> requests.Response | None:
    return _request("GET", url, headers=headers, params=params, timeout=timeout, retries=retries)


def post(url: str, *, json: dict | None = None, headers: dict | None = None,
         timeout: int = 30, retries: int = 2) -> requests.Response | None:
    return _request("POST", url, headers=headers, json=json, timeout=timeout, retries=retries)


def _request(method: str, url: str, retries: int, **kw) -> requests.Response | None:
    headers = {"User-Agent": DEFAULT_UA, "Accept-Language": "tr,en;q=0.8"}
    headers.update(kw.pop("headers", None) or {})
    host = _host(url)
    if host in DEAD:
        note_failure(url, f"{DEAD[host]} (turda atlandı)")
        return None
    for attempt in range(retries + 1):
        try:
            r = _session.request(method, url, headers=headers, **kw)
            if r.status_code == 200:
                return r
            if r.status_code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            log.warning("%s %s -> HTTP %s", method, url[:120], r.status_code)
            note_failure(url, f"HTTP {r.status_code}")
            return None
        except requests.RequestException as e:
            conn = isinstance(e, _CONN_ERRORS) and not isinstance(e, requests.exceptions.ChunkedEncodingError)
            if attempt < min(retries, 1 if conn else retries):      # bağlantı hatasında en fazla bir yeniden deneme
                time.sleep(2 * (attempt + 1))
                continue
            if conn:
                DEAD[host] = type(e).__name__
                log.warning("%s %s -> %s; %s bu turda atlanacak", method, url[:120], e, host)
                note_failure(url, type(e).__name__)
                return None
            if attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            log.warning("%s %s -> %s", method, url[:120], e)
            note_failure(url, type(e).__name__)
    return None
