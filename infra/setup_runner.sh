#!/bin/bash
# Registra un runner self-hosted de GitHub Actions en la EC2 EP3 (una sola vez).
# Uso (como ec2-user, NO root): bash infra/setup_runner.sh <TOKEN>
# El token se obtiene en GitHub: Settings → Actions → Runners → New self-hosted runner.
# El token expira en 1 hora y no se guarda en ningún archivo del repositorio.
set -euo pipefail
TOKEN="${1:?Falta el token de registro del runner}"
REPO_URL="https://github.com/vicenteehueichapan-boop/ep3-preflop-sixmax"
VERSION=$(curl -fsSL https://api.github.com/repos/actions/runner/releases/latest | python3 -c 'import json,sys; print(json.load(sys.stdin)["tag_name"].lstrip("v"))')
mkdir -p "$HOME/actions-runner" && cd "$HOME/actions-runner"
curl -fsSLo runner.tar.gz "https://github.com/actions/runner/releases/download/v${VERSION}/actions-runner-linux-x64-${VERSION}.tar.gz"
tar xzf runner.tar.gz && rm runner.tar.gz
./config.sh --unattended --url "$REPO_URL" --token "$TOKEN" --name ep3-preflop-ec2 --labels ep3-preflop --replace
sudo ./svc.sh install "$USER"
sudo ./svc.sh start
echo "Runner registrado con la etiqueta ep3-preflop. Activa la variable de repositorio DEPLOY_ENABLED=true para desplegar."
