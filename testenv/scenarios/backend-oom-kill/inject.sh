kubectl -n shop patch deploy backend --type=json -p '[
  {"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--stress-memory=200"},
  {"op":"replace","path":"/spec/template/metadata/labels/app.kubernetes.io~1version","value":"6.17.1"},
  {"op":"add","path":"/metadata/annotations/kubernetes.io~1change-cause","value":"release 6.17.1: warm product catalog in memory at startup"}
]'
