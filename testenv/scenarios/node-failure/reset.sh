# Runs before the namespace is rebuilt.
docker unpause incident-lab-worker2 >/dev/null 2>&1 || true
kubectl wait --for=condition=Ready node/incident-lab-worker2 --timeout=180s
