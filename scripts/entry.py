"""Ponto de entrada único (script e executável).

    iped-ia-mcp.exe                 -> assistente: pergunta as pastas e sobe Web APIs + MCP + Open WebUI
    iped-ia-mcp.exe --modo mcp      -> só o servidor MCP (usado internamente)
    iped-ia-mcp.exe --modo webapi   -> só as Web APIs do IPED, uma por caso (usado internamente)
    iped-ia-mcp.exe --modo verificar [arquivo]   -> confere a cadeia de hash da auditoria
    iped-ia-mcp.exe --selftest      -> confere que tudo foi empacotado (usado no CI)
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
for path in (HERE, HERE / "src"):  # script: usa o repositório; executável: o que foi empacotado
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from iped_mcp.version import VERSION  # noqa: E402


def _fix_std_streams() -> None:
    """Executável sem console (janela): `print` não pode quebrar. Ligamos ao console de quem chamou, se houver; senão, descartamos."""
    if sys.stdout is not None and sys.stderr is not None and sys.stdin is not None:
        return
    if sys.platform == "win32" and len(sys.argv) > 1:  # chamado de um terminal com argumentos: mostra a saída lá
        try:
            import ctypes

            if ctypes.windll.kernel32.AttachConsole(-1):  # type: ignore[attr-defined]  # ATTACH_PARENT_PROCESS
                sys.stdout = sys.stdout or open("CONOUT$", "w", encoding="utf-8", errors="replace")  # noqa: SIM115
                sys.stderr = sys.stderr or open("CONOUT$", "w", encoding="utf-8", errors="replace")  # noqa: SIM115
        except Exception:  # noqa: BLE001
            pass
    null = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    sys.stdout = sys.stdout or null
    sys.stderr = sys.stderr or null
    sys.stdin = sys.stdin or open(os.devnull, encoding="utf-8")  # noqa: SIM115


def main(argv: list[str] | None = None) -> int:
    _fix_std_streams()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--modo", choices=["gui", "iniciar", "mcp", "webapi", "verificar", "instalar-webui"], default=None)
    ap.add_argument("--version", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--root", help="pasta do IPED (com jre/ e lib/iped-webapi.jar)")
    ap.add_argument("--sources", help="multicases.json (padrão: gerado a partir da pasta de casos)")
    ap.add_argument("--cases-dir", help="pasta de um caso ou que contém vários casos")
    ap.add_argument("--mcp-port", type=int, default=8000)
    ap.add_argument("--webui-port", type=int, default=3737, help="porta própria: outra origem evita cache/sessão de outros apps em localhost:3000")
    ap.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    ap.add_argument("--motor", choices=["auto", "strata", "ollama"], default="", help="motor de IA: auto (Strata se estiver aberto, senão Ollama), strata ou ollama (padrão: o da configuração, ou auto)")
    ap.add_argument("--modelo", default="", help="modelo do Ollama usado no 'Analista IPED' (padrão: o primeiro encontrado)")
    ap.add_argument("--ferramentas", default="", help="ferramentas do IPED mostradas ao modelo no Open WebUI, separadas por vírgula (padrão: as essenciais)")
    ap.add_argument("--num-ctx", type=int, default=0, help="contexto (tokens) do modelo no Open WebUI (padrão: 16384)")
    ap.add_argument("--subagentes", action="store_true", help="liga os subagentes do Open WebUI (ferramenta delegate_task, em primeiro plano, 1 por vez); padrão: desligado")
    ap.add_argument("--subagentes-simultaneos", type=int, default=0, help="quantos subagentes ao mesmo tempo (padrão 1; use 2 ou mais só para comparar tempos)")
    ap.add_argument("--no-webui", action="store_true")
    ap.add_argument("--no-token", action="store_true")
    ap.add_argument("--sem-destrutivas", action="store_true", help="(já é o padrão) tools que removem/renomeiam/apagam marcadores ficam sempre desligadas")
    args, rest = ap.parse_known_args(argv)
    if args.modo is None:  # sem argumentos (duplo clique) abre a janela; com argumentos, o modo de console
        args.modo = "gui" if not (argv if argv is not None else sys.argv[1:]) else "iniciar"

    if args.version:
        print(f"iped-ia-mcp {VERSION}")
        return 0
    if args.selftest:
        from iped_mcp import launch_webapi, server  # noqa: F401  (o lançador das Web APIs é importável)

        tools = asyncio.run(server.build_server(audit=False).list_tools())
        prompt = HERE / "prompts" / "analista.md"
        ok = len(tools) >= 20 and prompt.is_file()
        from iped_mcp import deps, gui, gui_app, progress, ui_theme, widgets, wizard  # noqa: F401  (a janela é importável)

        if sys.platform == "win32":
            import tkinter  # noqa: F401  (tem de estar empacotado)
        print(f"selftest {'ok' if ok else 'FALHOU'}: {len(tools)} tools, prompt={prompt.is_file()}")
        return 0 if ok else 1
    if args.modo != "gui" and not sys.stdout.isatty():  # saída em pipe (janela do programa): sempre UTF-8
        for stream in (sys.stdout, sys.stderr):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                pass
    if args.modo == "instalar-webui":
        from iped_mcp import webui_launcher

        return webui_launcher.install_open_webui()
    if args.modo == "mcp":
        from iped_mcp import server

        return server.main()
    if args.modo == "webapi":
        for stream in (sys.stdout, sys.stderr):  # no .exe a saída em pipe fica em buffer e a linha de pronto nunca chega
            try:
                stream.reconfigure(line_buffering=True, write_through=True)
            except Exception:  # noqa: BLE001
                pass
        from iped_mcp import launch_webapi

        return launch_webapi.main(["--root", args.root or ".", "--sources", args.sources or "multicases.json", *rest])
    if args.modo == "verificar":
        from iped_mcp.security import SecurityConfig, verify_chain

        target = Path(rest[0]) if rest else SecurityConfig.from_env().audit_path
        if not target.is_file():
            print(f"Arquivo de auditoria não encontrado: {target}", file=sys.stderr)
            return 2
        ok, n, why = verify_chain(target)
        print(f"{'ÍNTEGRO' if ok else 'ADULTERADO'}: {n} registros verificados" + (f" ({why})" if why else ""))
        return 0 if ok else 1

    if args.modo == "gui":
        from iped_mcp import gui

        return gui.main()

    from iped_mcp import webui_launcher

    code = 1
    try:
        code = webui_launcher.run(args)
    except Exception as exc:  # noqa: BLE001
        print(f"ERRO inesperado: {exc!r}", file=sys.stderr)
    if code != 0 and sys.stdin and sys.stdin.isatty() and sys.stdout.isatty():  # não fechar a janela antes de ler o erro
        try:  # no Windows o NUL também parece um terminal: sem stdin real, input() dá EOFError
            input("\nPressione Enter para fechar…")
        except (EOFError, OSError):
            pass
    return code


if __name__ == "__main__":
    raise SystemExit(main())
