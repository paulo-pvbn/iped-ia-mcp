"""Sobe uma Web API do IPED (um processo Java) para cada caso de um ``multicases.json`` e as mantém vivas.

Uso: ``python -m iped_mcp.launch_webapi --root <pasta do IPED> --sources multicases.json``

Para cada caso: grava um JSON só com ele, reserva a próxima porta livre (a partir de ``--start-port``),
inicia ``java -jar lib/iped-webapi.jar`` e espera a rota ``/sources`` responder. Quando todas respondem,
imprime uma linha legível por máquina por caso e a linha final de pronto (contrato com a janela):

    IPED-WEBAPI {"source": "caso1", "url": "http://127.0.0.1:1234", "pid": 4242}
    IPED-WEBAPI-PRONTO

Ctrl+C, fechamento da janela ou sinal de término encerram todas as JVMs. No Windows elas ficam num Job Object
que o sistema fecha junto com este processo, mesmo numa queda abrupta.
"""

from __future__ import annotations

import argparse
import atexit
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

LINE = "IPED-WEBAPI"
READY = "IPED-WEBAPI-PRONTO"
DIED = "IPED-WEBAPI-CAIU"


class LaunchError(RuntimeError):
    pass


# ----------------------------------------------------------------------------------------------- entrada
def read_cases(path: Path) -> list[dict]:
    """Lista ``[{"id","path",...}]`` validada: não vazia, ids textuais e únicos, pasta informada."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except FileNotFoundError as exc:
        raise LaunchError(f"Arquivo de casos não encontrado: {path}") from exc
    except json.JSONDecodeError as exc:
        raise LaunchError(f"{path} não é um JSON válido ({exc.msg}, linha {exc.lineno}).") from exc
    if not isinstance(data, list) or not data:
        raise LaunchError(f"{path} precisa ser uma lista com pelo menos um caso: [{{\"id\": ..., \"path\": ...}}].")
    seen: set[str] = set()
    for n, case in enumerate(data, start=1):
        if not isinstance(case, dict) or not str(case.get("id") or "").strip() or not str(case.get("path") or "").strip():
            raise LaunchError(f"Caso {n} de {path} precisa de 'id' e 'path'.")
        cid = str(case["id"]).strip()
        if cid in seen:
            raise LaunchError(f"Id de caso repetido em {path}: {cid!r}.")
        seen.add(cid)
    return data


def java_and_jar(root: Path) -> tuple[Path, Path]:
    java = root / "jre" / "bin" / ("java.exe" if os.name == "nt" else "java")
    jar = root / "lib" / "iped-webapi.jar"
    missing = [str(p) for p in (java, jar) if not p.is_file()]
    if missing:
        raise LaunchError("Pasta do IPED incompleta; faltam: " + ", ".join(missing))
    return java, jar


def port_is_free(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((host, port))
        except OSError:
            return False
    return True


def pick_ports(count: int, host: str, start: int, is_free: Callable[[str, int], bool] = port_is_free, span: int = 500) -> list[int]:
    chosen: list[int] = []
    port = start
    while len(chosen) < count:
        if port >= start + span or port > 65535:
            raise LaunchError(f"Não achei {count} portas livres a partir de {start}.")
        if is_free(host, port):
            chosen.append(port)
        else:
            print(f"Porta {port} ocupada; tentando a seguinte.", flush=True)
        port += 1
    return chosen


def probe_host(host: str) -> str:
    return "127.0.0.1" if host in ("0.0.0.0", "", "::") else host


def responds(url: str, timeout: float = 2.0) -> bool:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # sempre local, sem proxy do sistema
    try:
        with opener.open(url.rstrip("/") + "/sources", timeout=timeout) as resp:
            return resp.status == 200
    except OSError:
        return False


# ------------------------------------------------------------------------------------- Job Object (Windows)
def windows_job():
    """Job Object que encerra os filhos quando este processo some. ``None`` fora do Windows ou se falhar."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes

    class Basic(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD),
        ]  # fmt: skip

    class Extended(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", Basic), ("IoInfo", ctypes.c_uint64 * 6),
            ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]  # fmt: skip

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        return None
    info = Extended()
    info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not kernel32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):  # ExtendedLimitInformation
        return None

    def attach(proc: subprocess.Popen) -> None:
        handle = getattr(proc, "_handle", None)  # só existe num Popen de verdade
        if handle is not None:
            kernel32.AssignProcessToJobObject(job, wintypes.HANDLE(int(handle)))

    return attach


def terminate_tree(proc: subprocess.Popen) -> None:
    """Pede para a JVM (e o que ela abriu) encerrar: grupo de processos no Linux/macOS, terminate no Windows."""
    try:
        if os.name != "nt":
            os.killpg(proc.pid, signal.SIGTERM)
        else:
            proc.terminate()
    except (OSError, ProcessLookupError):
        pass


# ------------------------------------------------------------------------------------------------ execução
@dataclass
class Running:
    case_id: str
    url: str
    proc: subprocess.Popen
    reported_dead: bool = False


@dataclass
class Launcher:
    root: Path
    cases_file: Path
    host: str = "127.0.0.1"
    start_port: int = 1234
    ready_timeout: float = 240.0
    java_opts: Sequence[str] = ()
    spawn: Callable[..., subprocess.Popen] = subprocess.Popen
    check: Callable[[str], bool] = responds
    is_free: Callable[[str, int], bool] = port_is_free
    out: Callable[[str], None] = lambda s: print(s, flush=True)
    terminate: Callable[[subprocess.Popen], None] = lambda p: terminate_tree(p)
    running: list[Running] = field(default_factory=list)
    _tmp: Path | None = None
    _stopped: bool = False

    def start(self) -> list[Running]:
        cases = read_cases(self.cases_file)
        java, jar = java_and_jar(self.root)
        ports = pick_ports(len(cases), self.host, self.start_port, self.is_free)
        self._tmp = Path(tempfile.mkdtemp(prefix="iped-webapi-"))
        attach = windows_job()
        for case, port in zip(cases, ports):
            cid = str(case["id"]).strip()
            one = self._tmp / f"{len(self.running) + 1}.json"
            # O Java no Windows lê este arquivo em cp1252: acentos vão como \uXXXX para o caminho chegar certo.
            one.write_text(json.dumps([case], ensure_ascii=True), encoding="ascii")
            cmd = [str(java), *self.java_opts, "-jar", str(jar), f"--sources={one}", f"--host={self.host}", f"--port={port}"]
            self.out(f"Iniciando o caso {cid} na porta {port}…")
            extra = {"start_new_session": True} if os.name != "nt" else {"creationflags": 0x00000200}  # novo grupo
            proc = self.spawn(cmd, cwd=str(self.root), stdin=subprocess.DEVNULL, **extra)
            if attach:
                attach(proc)
            self.running.append(Running(cid, f"http://{probe_host(self.host)}:{port}", proc))
        self._wait_ready()
        for r in self.running:
            self.out(f"{LINE} " + json.dumps({"source": r.case_id, "url": r.url, "pid": r.proc.pid}, ensure_ascii=False))
        self.out(READY)
        return self.running

    def _wait_ready(self) -> None:
        pending = {r.case_id: r for r in self.running}
        deadline = time.monotonic() + self.ready_timeout
        while pending:
            for cid, r in list(pending.items()):
                code = r.proc.poll()
                if code is not None:
                    raise LaunchError(f"A Web API do caso {cid} encerrou ao iniciar (código {code}). Veja as mensagens do Java acima.")
                if self.check(r.url):
                    self.out(f"Caso {cid} respondendo em {r.url}")
                    del pending[cid]
            if pending and time.monotonic() > deadline:
                raise LaunchError(f"As Web APIs não responderam em {int(self.ready_timeout)} s: {', '.join(pending)}.")
            if pending:
                time.sleep(1.0)

    def watch(self, interval: float = 2.0, stop: threading.Event | None = None) -> int:
        """Fica vigiando; avisa cada JVM que cair. Volta 1 quando todas caíram, 0 quando ``stop`` é acionado."""
        stop = stop or threading.Event()
        while not stop.is_set():
            alive = 0
            for r in self.running:
                code = r.proc.poll()
                if code is None:
                    alive += 1
                elif not r.reported_dead:
                    r.reported_dead = True
                    self.out(f"{DIED} " + json.dumps({"source": r.case_id, "code": code}))
            if self.running and alive == 0:
                return 1
            stop.wait(interval)
        return 0

    def stop(self, grace: float = 5.0) -> None:
        if self._stopped:
            return
        self._stopped = True
        for r in self.running:
            if r.proc.poll() is None:
                self.terminate(r.proc)
        end = time.monotonic() + grace
        for r in self.running:
            try:
                r.proc.wait(timeout=max(0.1, end - time.monotonic()))
            except subprocess.TimeoutExpired:
                r.proc.kill()
        if self._tmp:
            shutil.rmtree(self._tmp, ignore_errors=True)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Sobe uma Web API do IPED por caso de um multicases.json.")
    ap.add_argument("--root", default=".", help="pasta do IPED (com jre/ e lib/iped-webapi.jar)")
    ap.add_argument("--sources", default="multicases.json", help='lista JSON [{"id","path"}]')
    ap.add_argument("--host", default="127.0.0.1", help="interface de escuta (padrão: só este computador)")
    ap.add_argument("--start-port", type=int, default=1234)
    ap.add_argument("--ready-timeout", type=float, default=240.0, help="segundos para cada Web API responder")
    ap.add_argument("--java-opt", action="append", default=[], help="opção extra para o Java (repita), ex.: -Xmx8g")
    return ap.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    launcher = Launcher(Path(args.root), Path(args.sources), args.host, args.start_port, args.ready_timeout, args.java_opt)
    stop = threading.Event()

    def on_signal(signum, _frame) -> None:
        stop.set()

    for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), on_signal)
    atexit.register(launcher.stop)
    try:
        launcher.start()
        print("Pressione Ctrl+C para encerrar todas as Web APIs.", flush=True)
        code = launcher.watch(stop=stop)
    except LaunchError as exc:
        print(f"ERRO: {exc}", file=sys.stderr, flush=True)
        code = 1
    finally:
        launcher.stop()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
