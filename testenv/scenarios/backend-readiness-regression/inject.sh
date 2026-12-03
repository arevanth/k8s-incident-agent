kubectl -n shop patch deploy backend --type=json -p '[
  {"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/readyz/v2"},
  {"op":"replace","path":"/spec/template/metadata/labels/app.kubernetes.io~1version","value":"6.17.2"},
  {"op":"add","path":"/metadata/annotations/kubernetes.io~1change-cause","value":"release 6.17.2: adopt v2 health endpoints"}
]'
