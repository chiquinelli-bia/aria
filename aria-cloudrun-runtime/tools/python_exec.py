import subprocess
import sys


def run_python(code: str) -> str:
    """Executa código Python curto e determinístico em subprocesso isolado."""
    proc = subprocess.run(
        [sys.executable, "-I", "-c", code],
        capture_output=True,
        text=True,
        timeout=5,
    )
    if proc.returncode != 0:
        return f"Erro na execução Python: {proc.stderr.strip()[:600]}"
    return (proc.stdout or "").strip()[:2000] or "Executado sem saída."