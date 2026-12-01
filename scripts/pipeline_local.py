"""Repite en local los controles del pipeline que no necesitan Docker ni OpenTofu.

No reemplaza a GitHub Actions: la imagen y el despliegue simulado se ejecutan alli.
Uso: python scripts/pipeline_local.py
"""
import subprocess  # nosec B404
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PY = sys.executable
ETAPAS = [
    ("Pruebas", [PY, "-m", "pytest", "-v", "-W", "ignore", "-p", "no:cacheprovider"]),
    ("Seguridad (Bandit)", [PY, "-m", "bandit", "-q", "-r", "servicio", "ia", "rpa", "iot",
                            "chatbot", "kpi", "scripts", "--severity-level", "medium"]),
    ("Esquema de Compose", [PY, "-m", "check_jsonschema", "--builtin-schema",
                            "vendor.compose-spec", "compose.yml"]),
    ("Esquema del workflow", [PY, "-m", "check_jsonschema", "--builtin-schema",
                              "vendor.github-workflows", ".github/workflows/ci.yml"]),
]

print(f"Pipeline local - {datetime.now().astimezone().isoformat(timespec='seconds')}", flush=True)
for nombre, comando in ETAPAS:
    print(f"\n=== {nombre} ===", flush=True)
    if subprocess.run(comando, cwd=RAIZ).returncode:  # nosec B603
        print(f"\nBLOQUEADO en '{nombre}'. Las etapas siguientes no se ejecutan.")
        sys.exit(1)
print("\nControles locales correctos. La imagen y el despliegue se ejecutan en GitHub Actions.")
