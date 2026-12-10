from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

from iped_mcp import llm_backends as llm


def serve(routes: dict[str, object], delay: float = 0.0) -> HTTPServer:
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a) -> None:
            pass

        def do_GET(self) -> None:
            if delay:
                time.sleep(delay)
            if self.path in routes:
                body = json.dumps(routes[self.path]).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.end_headers()

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def url(srv: HTTPServer) -> str:
    return f"http://127.0.0.1:{srv.server_address[1]}"


STRATA_ROUTES = {"/v1/models": {"object": "list", "data": [{"id": "qwen-flash", "context_length": 16384}]}}
OLLAMA_ROUTES = {"/api/tags": {"models": [{"name": "qwen3:8b"}]}}


def test_detect_strata_and_ollama_with_fake_servers() -> None:
    s, o = serve(STRATA_ROUTES), serve(OLLAMA_ROUTES)
    try:
        got = llm.detect_strata(url(s))
        assert got and got.name == "strata" and got.models == ["qwen-flash"] and got.ctx == 16384
        got = llm.detect_ollama(url(o))
        assert got and got.name == "ollama" and got.models == ["qwen3:8b"]
    finally:
        s.shutdown()
        o.shutdown()


def test_detect_absent_or_empty_returns_none_within_3s() -> None:
    empty = serve({"/v1/models": {"data": []}, "/api/tags": {"models": []}})
    slow = serve(STRATA_ROUTES, delay=5)
    try:
        start = time.monotonic()
        assert llm.detect_strata("http://127.0.0.1:9") is None  # nada escutando
        assert llm.detect_strata(url(empty)) is None  # no ar, mas sem modelo
        assert llm.detect_ollama(url(empty)) is None
        assert llm.detect_strata(url(slow), timeout=1) is None  # não responde a tempo
        assert time.monotonic() - start < 3 + 1
    finally:
        empty.shutdown()
        slow.shutdown()


def test_priority_auto_prefers_strata_and_falls_back_to_ollama() -> None:
    st = llm.Backend("strata", "http://s", ["m"])
    ol = llm.Backend("ollama", "http://o", ["m"])
    assert llm.choose("auto", lambda: st, lambda: ol)[0] is st
    assert llm.choose("auto", lambda: None, lambda: ol)[0] is ol  # Strata fora do ar
    assert llm.choose(None, lambda: None, lambda: ol)[0] is ol  # padrão = auto
    assert llm.choose("desconhecido", lambda: st, lambda: ol)[0] is st


def test_priority_forced_modes() -> None:
    st = llm.Backend("strata", "http://s", ["m"])
    ol = llm.Backend("ollama", "http://o", ["m"])
    called: list[str] = []

    def strata() -> llm.Backend:
        called.append("strata")
        return st

    assert llm.choose("ollama", strata, lambda: ol)[0] is ol
    assert called == []  # motor_ia=ollama nem sonda o Strata
    backend, err = llm.choose("strata", lambda: None, lambda: ol)
    assert backend is None and "Strata" in err  # não cai no Ollama


def test_none_available_gives_portuguese_message() -> None:
    backend, err = llm.choose("auto", lambda: None, lambda: None)
    assert backend is None
    assert err == llm.NONE_MESSAGE and "Nenhum motor de IA" in err and "Abra o Strata ou o Ollama" in err


def test_openai_env_and_status_text() -> None:
    env = llm.openai_env("http://127.0.0.1:11435/v1")
    assert env["ENABLE_OPENAI_API"] == "True" and env["OPENAI_API_BASE_URLS"] == "http://127.0.0.1:11435/v1"
    assert "não encontrado" in llm.status_text(None) and llm.STRATA_INSTALL_URL in llm.status_text(None)
    assert "detectado" in llm.status_text(llm.Backend("strata", "http://s", ["m"]))


def test_strata_makes_ollama_and_model_optional_in_dependencies() -> None:
    from iped_mcp import deps as dp

    class E(dp.Env):
        def __init__(self, strata, mode="auto") -> None:
            self._s, self._m = strata, mode

        def which(self, name):
            return None

        def is_file(self, path):
            return False

        def find_files(self, root, pattern, depth=4):
            return []

        def path_dirs(self):
            return []

        def vc_redist(self):
            return True

        def python_ok_for_webui(self):
            return True

        def webui_found(self):
            return True

        def ollama_models(self, url):
            return None

        def ollama_exe(self):
            return None

        def strata(self):
            return self._s

        def motor_mode(self):
            return self._m

    def by_key(env):
        return {d.key: d for d in dp.check_all("", env=env)}

    with_strata = by_key(E(llm.Backend("strata", "http://s", ["qwen"])))
    assert with_strata["strata"].status == dp.OK
    assert not with_strata["ollama"].required and not with_strata["model"].required
    without = by_key(E(None))
    assert without["strata"].status == dp.OPTIONAL and without["ollama"].required and without["model"].required
    only = by_key(E(None, "strata"))
    assert only["strata"].required and only["strata"].status == dp.MISSING and not only["ollama"].required


def test_detect_strata_tries_terminal_and_app_ports(monkeypatch) -> None:
    app = serve(STRATA_ROUTES)
    try:
        monkeypatch.setattr(llm, "STRATA_URLS", ("http://127.0.0.1:9", url(app)))
        got = llm.detect_strata()
        assert got is not None and got.url == url(app)
    finally:
        app.shutdown()
