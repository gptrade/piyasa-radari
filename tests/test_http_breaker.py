import requests

from radar import http


class _Sess:
    def __init__(self, exc=None):
        self.calls, self.exc = [], exc

    def request(self, method, url, **kw):
        self.calls.append(url)
        if self.exc:
            raise self.exc
        r = requests.Response()
        r.status_code = 200
        return r


def test_unreachable_host_skipped_for_rest_of_run(monkeypatch):
    s = _Sess(requests.ConnectTimeout("timeout"))
    monkeypatch.setattr(http, "_session", s)
    monkeypatch.setattr(http.time, "sleep", lambda x: None)
    assert http.get("https://www.tcmb.gov.tr/a") is None
    assert len(s.calls) == 2                         # bir yeniden deneme, sonra kesici
    assert http.get("https://www.tcmb.gov.tr/b") is None
    assert len(s.calls) == 2                         # aynı sunucuya ikinci istek gitmez
    assert "www.tcmb.gov.tr" in http.DEAD
    ok = _Sess()
    monkeypatch.setattr(http, "_session", ok)
    assert http.get("https://example.org/x") is not None   # başka sunucu etkilenmez


def test_http_errors_do_not_trip_breaker(monkeypatch):
    class S(_Sess):
        def request(self, method, url, **kw):
            self.calls.append(url)
            r = requests.Response()
            r.status_code = 404
            return r
    s = S()
    monkeypatch.setattr(http, "_session", s)
    assert http.get("https://example.org/a") is None
    assert http.get("https://example.org/b") is None
    assert len(s.calls) == 2 and not http.DEAD
