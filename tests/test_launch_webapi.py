import json
import threading
from pathlib import Path

import pytest

from iped_mcp import launch_webapi as lw


class FakeProc:
    _next = 100

    def __init__(self, cmd, **kw):
        FakeProc._next += 1
        self.pid, self.cmd, self.kw = FakeProc._next, cmd, kw
        self.code = None
        self.terminated = False

    def poll(self):
        return self.code

    def terminate(self):
        self.terminated, self.code = True, 0

    def wait(self, timeout=None):
        return self.code

    def kill(self):
        self.code = -9


@pytest.fixture
def iped(tmp_path):
    root = tmp_path / "IPED"
    (root / "jre" / "bin").mkdir(parents=True)
    (root / "lib").mkdir()
    for p in (root / "jre" / "bin" / "java", root / "jre" / "bin" / "java.exe", root / "lib" / "iped-webapi.jar"):
        p.write_text("")
    cases = tmp_path / "multicases.json"
    cases.write_text(json.dumps([{"id": "caso1", "path": "C:/casos/1"}, {"id": "caso2", "path": "C:/casos/2", "extra": 1}]))
    return root, cases


def make(iped, **kw):
    root, cases = iped
    lines: list[str] = []
    procs: list[FakeProc] = []

    def spawn(cmd, **k):
        procs.append(FakeProc(cmd, **k))
        return procs[-1]

    params = {"spawn": spawn, "terminate": lambda p: p.terminate(), "check": lambda url: True, "is_free": lambda h, p: p != 1235, "out": lines.append, "ready_timeout": 5}
    params.update(kw)
    return lw.Launcher(root, cases, **params), lines, procs


@pytest.mark.parametrize(
    "content, msg",
    [("[]", "pelo menos um"), ("{", "não é um JSON"), ('[{"id": "a"}]', "'id' e 'path'"), ('[{"id":"a","path":"x"},{"id":"a","path":"y"}]', "repetido")],
)
def test_read_cases_rejects_bad_files(tmp_path, content, msg):
    f = tmp_path / "m.json"
    f.write_text(content)
    with pytest.raises(lw.LaunchError, match=msg):
        lw.read_cases(f)


def test_missing_java_or_jar(tmp_path):
    with pytest.raises(lw.LaunchError, match="iped-webapi.jar"):
        lw.java_and_jar(tmp_path)


def test_pick_ports_skips_busy_and_gives_up():
    assert lw.pick_ports(2, "127.0.0.1", 1234, lambda h, p: p != 1235) == [1234, 1236]
    with pytest.raises(lw.LaunchError):
        lw.pick_ports(1, "127.0.0.1", 1234, lambda h, p: False, span=3)


def test_start_one_jvm_per_case_and_prints_machine_lines(iped):
    launcher, lines, procs = make(iped)
    launcher.start()
    assert len(procs) == 2
    cmd = procs[0].cmd
    assert cmd[1:3] == ["-jar", str(iped[0] / "lib" / "iped-webapi.jar")] and "--port=1234" in cmd and "--host=127.0.0.1" in cmd
    one = json.loads(Path(cmd[3].split("=", 1)[1]).read_text(encoding="utf-8"))
    assert one == [{"id": "caso1", "path": "C:/casos/1"}]
    assert "--port=1236" in procs[1].cmd  # 1235 ocupada
    machine = [json.loads(line.split(" ", 1)[1]) for line in lines if line.startswith(lw.LINE + " ")]
    assert [m["source"] for m in machine] == ["caso1", "caso2"] and machine[1]["url"] == "http://127.0.0.1:1236"
    assert lines[-1] == lw.READY
    tmp = launcher._tmp
    launcher.stop()
    assert not tmp.exists()


def test_jvm_that_dies_on_start_is_reported(iped):
    def spawn(cmd, **k):
        p = FakeProc(cmd)
        p.code = 1
        return p

    launcher, _, _ = make(iped, spawn=spawn)
    with pytest.raises(lw.LaunchError, match="encerrou ao iniciar"):
        launcher.start()


def test_ready_timeout(iped):
    launcher, _, _ = make(iped, check=lambda url: False, ready_timeout=0)
    with pytest.raises(lw.LaunchError, match="não responderam"):
        launcher.start()


def test_watch_reports_each_crash_and_ends_when_all_died(iped):
    launcher, lines, procs = make(iped)
    launcher.start()
    procs[0].code = 3
    stop = threading.Event()
    t = threading.Thread(target=lambda: launcher.watch(interval=0.01, stop=stop))
    t.start()
    import time

    time.sleep(0.05)
    stop.set()
    t.join()
    assert sum(line.startswith(lw.DIED) for line in lines) == 1
    procs[1].code = 0
    assert launcher.watch(interval=0.01) == 1


def test_parse_args_defaults_are_local():
    a = lw.parse_args([])
    assert a.host == "127.0.0.1" and a.start_port == 1234 and a.sources == "multicases.json"
