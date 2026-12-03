kubectl -n shop patch deploy backend --type=json -p '[
  {"op":"replace","path":"/spec/template/spec/containers/0/resources/requests/cpu","value":"16"},
  {"op":"replace","path":"/spec/template/spec/containers/0/resources/limits/cpu","value":"16"},
  {"op":"replace","path":"/spec/template/metadata/labels/app.kubernetes.io~1version","value":"6.17.3"},
  {"op":"add","path":"/metadata/annotations/kubernetes.io~1change-cause","value":"release 6.17.3: performance tier sizing"}
]'
