#!/bin/zsh
# Double-click in Finder: CNN-feature experiment for the eyelid anaemia check (about 2-5 minutes).
# Installs torchvision + pandas into backend/.venv if missing, downloads ImageNet weights once,
# embeds the 214 cached crops, runs the CV evaluation. Writes docs/evaluation/anemia-cnn.md and scripts/anemia-cnn.log.
cd "$(dirname "$0")/../backend" || exit 1
{
  source .venv/bin/activate || { echo "no backend/.venv"; exit 1; }
  python -c "import torchvision, pandas" 2>/dev/null || pip install -q torchvision pandas
  # python.org builds of Python on macOS do not use the system certificates; use certifi's bundle (still verified).
  python -c "import certifi" 2>/dev/null || pip install -q certifi
  export SSL_CERT_FILE="$(python -c 'import certifi; print(certifi.where())')"
  python -m evaluation.anemia_cnn_eval embed && python -m evaluation.anemia_cnn_eval evaluate
  echo "exit code $?"
} 2>&1 | tee ../scripts/anemia-cnn.log
read "?Done. Press Enter to close. "
