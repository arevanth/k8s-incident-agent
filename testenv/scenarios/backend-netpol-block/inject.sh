kubectl -n shop apply -f - <<'YAML'
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: backend-restrict-ingress
  namespace: shop
  annotations: {lab.example/change: "SEC-1234: restrict backend ingress to known callers"}
spec:
  podSelector: {matchLabels: {app.kubernetes.io/name: backend}}
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector: {matchLabels: {app.kubernetes.io/name: loadgen}}
        - namespaceSelector: {matchLabels: {kubernetes.io/metadata.name: observability}}
YAML
