kubectl -n shop patch configmap backend-config --type=merge -p '{"data":{"HTTP_PORT":"98980"}}'
kubectl -n shop annotate deploy backend --overwrite kubernetes.io/change-cause="config: tune backend listener settings"
kubectl -n shop rollout restart deploy/backend
