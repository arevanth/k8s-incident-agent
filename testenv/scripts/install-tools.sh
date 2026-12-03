#!/usr/bin/env bash
# Downloads pinned kind, kubectl and helm into testenv/.bin, verifying checksums.
set -euo pipefail
. "$(dirname "$0")/../env.sh"
BIN="$TESTENV_DIR/.bin"; mkdir -p "$BIN"
OS=$(uname -s | tr '[:upper:]' '[:lower:]')
ARCH=$(uname -m); case "$ARCH" in x86_64) ARCH=amd64;; aarch64|arm64) ARCH=arm64;; esac
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT

sha_check() { # file expected
  local got; got=$(shasum -a 256 "$1" | awk '{print $1}')
  [[ "$got" == "$2" ]] || { echo "checksum mismatch for $1" >&2; exit 1; }
}

have() { [[ -x "$BIN/$1" ]] && "$BIN/$1" $2 2>/dev/null | grep -q "$3"; }

if have kind version "${KIND_VERSION}"; then echo "kind ${KIND_VERSION} present"; else
  url="https://kind.sigs.k8s.io/dl/${KIND_VERSION}/kind-${OS}-${ARCH}"
  curl -fsSL -o "$TMP/kind" "$url"
  sha_check "$TMP/kind" "$(curl -fsSL "$url.sha256sum" | awk '{print $1}')"
  install -m 0755 "$TMP/kind" "$BIN/kind"; echo "installed kind ${KIND_VERSION}"
fi

if have kubectl "version --client" "${KUBECTL_VERSION}"; then echo "kubectl ${KUBECTL_VERSION} present"; else
  url="https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/${OS}/${ARCH}/kubectl"
  curl -fsSL -o "$TMP/kubectl" "$url"
  sha_check "$TMP/kubectl" "$(curl -fsSL "$url.sha256")"
  install -m 0755 "$TMP/kubectl" "$BIN/kubectl"; echo "installed kubectl ${KUBECTL_VERSION}"
fi

if have helm version "${HELM_VERSION}"; then echo "helm ${HELM_VERSION} present"; else
  f="helm-${HELM_VERSION}-${OS}-${ARCH}.tar.gz"
  curl -fsSL -o "$TMP/$f" "https://get.helm.sh/$f"
  sha_check "$TMP/$f" "$(curl -fsSL "https://get.helm.sh/$f.sha256sum" | awk '{print $1}')"
  tar -xzf "$TMP/$f" -C "$TMP"
  install -m 0755 "$TMP/${OS}-${ARCH}/helm" "$BIN/helm"; echo "installed helm ${HELM_VERSION}"
fi
