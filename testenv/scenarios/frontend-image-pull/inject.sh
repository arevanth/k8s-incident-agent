kubectl -n shop patch deploy frontend --type=json -p '[
  {"op":"replace","path":"/spec/template/spec/containers/0/image","value":"python:3.13.99-alpine"},
  {"op":"replace","path":"/spec/template/metadata/labels/app.kubernetes.io~1version","value":"1.5.0"},
  {"op":"add","path":"/metadata/annotations/kubernetes.io~1change-cause","value":"storefront 1.5.0: upgrade python runtime"}
]'
