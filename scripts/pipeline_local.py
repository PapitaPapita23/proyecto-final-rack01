"""Ejecuta en local las mismas etapas que GitHub Actions. Necesita Docker en ejecucion.

Se detiene en la primera falla: si un control no pasa, no se construye ni se despliega.
Uso: python scripts/pipeline_local.py
"""
import shutil
import subprocess  # nosec B404
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PY = sys.executable
IMAGEN = "rack01-servicio:local"
TOFU = ["docker", "run", "--rm", "-v", f"{RAIZ / 'infra'}:/infra", "-w", "/infra",
        "ghcr.io/opentofu/opentofu:1.10"]
ETAPAS = [
    ("1. Pruebas", [PY, "-m", "pytest", "-v", "-W", "ignore", "-p", "no:cacheprovider"]),
    ("2. Seguridad (Bandit)", [PY, "-m", "bandit", "-q", "-r", "servicio", "ia", "rpa", "iot",
                               "chatbot", "kpi", "scripts", "--severity-level", "medium"]),
    ("3. IaC: formato", [*TOFU, "fmt", "-check"]),
    ("3. IaC: inicio", [*TOFU, "init", "-input=false", "-no-color"]),
    ("3. IaC: validacion", [*TOFU, "validate", "-no-color"]),
    ("3. IaC: plan", [*TOFU, "plan", "-input=false", "-no-color"]),
    ("3. Compose", ["docker", "compose", "config", "--quiet"]),
    ("3. Esquema del workflow", [PY, "-m", "check_jsonschema", "--builtin-schema",
                                 "vendor.github-workflows", ".github/workflows/ci.yml"]),
    ("4. Construir la imagen", ["docker", "build", "-q", "-t", IMAGEN, "."]),
    ("4. Despliegue simulado", [PY, "scripts/desplegar_simulado.py", IMAGEN]),
]

if not shutil.which("docker"):
    sys.exit("No se encontró Docker. Instálelo o ábralo antes de ejecutar el pipeline.")
print(f"Pipeline local - {datetime.now().astimezone().isoformat(timespec='seconds')}", flush=True)
for i, (nombre, comando) in enumerate(ETAPAS):
    print(f"\n=== {nombre} ===", flush=True)
    if subprocess.run(comando, cwd=RAIZ).returncode:  # nosec B603
        print(f"\nBLOQUEADO en '{nombre}'. No se ejecutaron:")
        for pendiente, _ in ETAPAS[i + 1:]:
            print(f"  - {pendiente}")
        sys.exit(1)
    print(f"[OK] {nombre}", flush=True)
print("\nPIPELINE CORRECTO: pasaron los controles y se hizo el despliegue simulado.")
