kubectl -n shop patch service backend --type=merge -p '{
  "metadata":{"annotations":{"lab.example/change":"prep canary: route only to 6.18.0"}},
  "spec":{"selector":{"app.kubernetes.io/name":"backend","app.kubernetes.io/version":"6.18.0"}}
}'
