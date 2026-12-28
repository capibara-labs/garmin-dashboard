"""The visitor's IP behind our Cloudflare Worker: believed only from Cloudflare and from our own zone (web/edge.py, auth.ip_de)."""
from types import SimpleNamespace

import pytest

from web import auth, edge

BASE = "https://ahilallevas.com"
CLOUDFLARE = "172.68.10.4"


def peticion(xff, **cabeceras):
    return SimpleNamespace(headers={"x-forwarded-for": xff, **cabeceras}, client=None,
                           app=SimpleNamespace(state=SimpleNamespace(settings=SimpleNamespace(base_url=BASE))))


def test_through_our_worker_each_visitor_keeps_their_own_ip():
    buena = {"cf-worker": "ahilallevas.com"}
    assert auth.ip_de(peticion(f"9.9.9.9, {CLOUDFLARE}", **buena, **{"cf-connecting-ip": "201.1.2.3"})) == "201.1.2.3"
    assert auth.ip_de(peticion("2a06:98c0:3600::103", **buena, **{"cf-connecting-ip": "2806:2f0::1"})) == "2806:2f0::/64"   # an IPv6 home counts as one (auth.una_por_casa)


@pytest.mark.parametrize("xff, cabeceras", [
    ("5.5.5.5", {"cf-worker": "ahilallevas.com", "cf-connecting-ip": "1.2.3.4"}),   # not from Cloudflare: the headers are the visitor's own
    (CLOUDFLARE, {"cf-worker": "otro.com", "cf-connecting-ip": "1.2.3.4"}),   # somebody else's Worker
    (CLOUDFLARE, {"cf-connecting-ip": "1.2.3.4"}),
    (CLOUDFLARE, {"cf-worker": "ahilallevas.com", "cf-connecting-ip": "<script>"}),
    ("1.1.1.1, 5.5.5.5", {}),
])
def test_otherwise_the_ip_is_the_one_cloud_run_wrote(xff, cabeceras):
    assert auth.ip_de(peticion(xff, **cabeceras)) == xff.split(",")[-1].strip()


def test_without_a_base_url_nothing_is_believed():
    assert edge.visitor_ip(CLOUDFLARE, {"cf-worker": "", "cf-connecting-ip": "1.2.3.4"}, "") is None


def test_a_weak_etag_from_the_proxy_still_says_nothing_changed():
    from web import lecturas
    sin = SimpleNamespace(headers={})
    etag = lecturas.json_con_huella(sin, {"a": 1}, {}).headers["etag"]
    for enviado in (etag, f"W/{etag}"):
        assert lecturas.json_con_huella(SimpleNamespace(headers={"if-none-match": enviado}), {"a": 1}, {}).status_code == 304
    assert lecturas.json_con_huella(SimpleNamespace(headers={"if-none-match": 'W/"otra"'}), {"a": 1}, {}).status_code == 200
