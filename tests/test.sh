#!/bin/sh
set -eu
# The verifier owns its result directory. The candidate uid cannot modify it.
mkdir -p /logs/verifier
chmod 755 /logs /logs/verifier
rm -f /logs/verifier/reward.txt /logs/verifier/ctrf.json /logs/verifier/junit.xml
set +e
pytest -q /tests/verify.py --junitxml=/logs/verifier/junit.xml
rc=$?
set -e
python3 /tests/junit_to_ctrf.py /logs/verifier/junit.xml /logs/verifier/ctrf.json || true
if [ "$rc" -eq 0 ]; then
  printf '1\n' > /logs/verifier/reward.txt
else
  printf '0\n' > /logs/verifier/reward.txt
fi
chmod 644 /logs/verifier/reward.txt /logs/verifier/ctrf.json 2>/dev/null || true
exit 0
