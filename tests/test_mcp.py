"""Servidor MCP de LinkedIn: dry-run, idempotencia, validaciones y llamada live con HTTP simulado."""
import httpx
import pytest

from mcp_linkedin import server


@pytest.fixture(autouse=True)
def entorno(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTOPS_SALIDAS", str(tmp_path))
    for v in ("LINKEDIN_LIVE", "LINKEDIN_ACCESS_TOKEN", "LINKEDIN_PERSON_URN"):
        monkeypatch.delenv(v, raising=False)


def test_dry_run_guarda_payload_y_no_llama_a_la_red():
    r = server.publish_post("Hola mundo")
    assert r["estado"] == "dry-run"
    assert list(server._salidas().glob("post_*.json"))


def test_idempotencia_por_hash():
    server.publish_post("Mismo post")
    assert server.publish_post("Mismo post  ")["estado"] == "duplicado"


def test_validaciones():
    assert server.publish_post("x", "OTRA")["estado"] == "error"
    assert server.publish_post("   ")["estado"] == "error"


def test_live_sin_credenciales_falla(monkeypatch):
    monkeypatch.setenv("LINKEDIN_LIVE", "1")
    assert server.publish_post("Post")["estado"] == "error"


def test_live_publica_con_http_simulado(monkeypatch):
    monkeypatch.setenv("LINKEDIN_LIVE", "1")
    monkeypatch.setenv("LINKEDIN_ACCESS_TOKEN", "tok")
    monkeypatch.setenv("LINKEDIN_PERSON_URN", "urn:li:person:abc")
    vistas = []

    def handler(req: httpx.Request):
        vistas.append(req)
        return httpx.Response(201, headers={"x-restli-id": "urn:li:share:1"})

    c = httpx.Client(transport=httpx.MockTransport(handler))
    r = server.publish_post("Post real", cliente=c)
    assert r == {"estado": "publicado", "hash": r["hash"], "post_id": "urn:li:share:1"}
    assert vistas[0].headers["authorization"] == "Bearer tok"


def test_preview_no_escribe():
    assert server.preview_post("abc")["modo"] == "dry-run"
    assert not list(server._salidas().glob("post_*.json"))
