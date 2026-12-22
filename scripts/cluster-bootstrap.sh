#!/usr/bin/env bash
# Applies the parts of the blueprint that need no operator, in the order they depend on
# each other. With no option it changes nothing: the cluster is asked to check each file.
#
#   scripts/cluster-bootstrap.sh            check, change nothing
#   scripts/cluster-bootstrap.sh --apply    apply, after you confirm the name of the cluster
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 2

files=(
  policies/pod-security.yaml          # the namespaces come first, the rest lives in them
  pci-dss/cde-namespace.yaml
  rbac/service-accounts.yaml
  rbac/cluster-roles.yaml
  rbac/namespace-roles.yaml
  pci-dss/access-controls.yaml
  hardening/scc-profiles.yaml
  policies/network-policies.yaml
  network/egress-firewall.yaml
  network/ingress-config.yaml
  hardening/cluster-hardening.yaml    # last: the API servers restart after it
)

apply=no
case "${1:-}" in
  "") ;;
  --apply) apply=yes ;;
  -h | --help) sed -n '2,6p' "$0" | cut -c3-; exit 0 ;;
  *) echo "Unknown option: $1" >&2; exit 2 ;;
esac

command -v oc >/dev/null || { echo "oc is not installed" >&2; exit 2; }
server=$(oc whoami --show-server 2>/dev/null) && user=$(oc whoami 2>/dev/null) ||
  { echo "Not signed in to a cluster. Run oc login first." >&2; exit 2; }
echo "Cluster: $server"
echo "User:    $user"
echo

mode=(--dry-run=server)
if [ "$apply" = yes ]; then
  read -r -p "Type the address of the cluster to apply to it: " answer
  [ "$answer" = "$server" ] || { echo "Not the same address, nothing was changed."; exit 1; }
  mode=()
fi

failed=0
for file in "${files[@]}"; do
  echo "$file"
  oc apply "${mode[@]+"${mode[@]}"}" -f "$file" 2>&1 | sed 's/^/  /'
  if [ "${PIPESTATUS[0]}" -ne 0 ]; then
    failed=$((failed + 1))
    [ "$apply" = yes ] && { echo; echo "Stopped at $file. What stands above it was applied, and perhaps a part of it."; exit 1; }
  fi
done

echo
if [ "$apply" = yes ]; then
  echo "Applied. The encryption of etcd goes on for a while, follow it with scripts/compliance-check.sh."
  echo "Sign in, the node settings and the parts with an operator are in docs/deployment-guide.md."
elif [ "$failed" -gt 0 ]; then
  echo "$failed of ${#files[@]} files were not accepted. On a new cluster that is expected for what"
  echo "belongs in the three namespaces, until the first two files are applied."
  exit 1
else
  echo "All ${#files[@]} files are accepted. Nothing was changed."
fi
