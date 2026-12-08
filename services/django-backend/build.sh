#!/bin/sh
set -eu

python -m pip install -r requirements.txt
# Serve the same pinned renderer from Studio17 so browsers can load it locally.
notation_archive=$(mktemp)
trap 'rm -f "$notation_archive"' EXIT
curl --fail --silent --show-error --location --retry 3 --max-time 30 \
    https://registry.npmjs.org/opensheetmusicdisplay/-/opensheetmusicdisplay-2.1.2.tgz \
    --output "$notation_archive"
python - "$notation_archive" <<'PYTHON'
import hashlib
import sys
from pathlib import Path

expected = "e86b1469865fe247935d4466662d46e46dda460583e64accf377125ce4f19b5c"
actual = hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()
if actual != expected:
    raise SystemExit("OpenSheetMusicDisplay archive checksum did not match.")
PYTHON
notation_vendor=bands/static/bands/vendor
tar -xOzf "$notation_archive" package/build/opensheetmusicdisplay.min.js > "$notation_vendor/opensheetmusicdisplay-2.1.2.min.js"
tar -xOzf "$notation_archive" package/LICENSE > "$notation_vendor/opensheetmusicdisplay-LICENSE.txt"
python manage.py collectstatic --noinput
