#!/usr/bin/env bash
# Lists what a person has to look at and decide: who holds what, and which workloads stand
# out. It reads and changes nothing. PCI DSS 7.2.4 asks for such a review every six months.
#
#   scripts/security-audit.sh > review-2027-01.txt
set -uo pipefail

for tool in oc jq; do
  command -v "$tool" >/dev/null || { echo "$tool is not installed" >&2; exit 2; }
done
oc whoami >/dev/null 2>&1 || { echo "Not signed in to a cluster. Run oc login first." >&2; exit 2; }

platform='test("^(default|openshift|openshift-.*|kube-.*)$")'

# title, resource, filter for jq
section() {
  echo
  echo "$1"
  local data out
  if ! data=$(oc get $2 -A -o json 2>/dev/null); then echo "  could not be read with this account"; return; fi
  out=$(jq -r "$3" <<<"$data" | sort -u)
  if [ -z "$out" ]; then echo "  none"; else sed 's/^/  /' <<<"$out"; fi
}

echo "Cluster: $(oc whoami --show-server)"
echo "Date:    $(date -u '+%Y-%m-%d %H:%M UTC')"

section "Who holds cluster-admin" clusterrolebindings \
  '.items[] | select(.roleRef.name == "cluster-admin") | .metadata.name as $b | .subjects[]? | "\(.kind) \(if .namespace then .namespace + "/" else "" end)\(.name)  through \($b)"'

section "Pods outside the platform with more than restricted-v2" pods \
  ".items[] | select(.metadata.namespace | $platform | not) | (.metadata.annotations[\"openshift.io/scc\"] // \"no SCC\") as \$scc | select(\$scc | IN(\"restricted-v2\", \"restricted-v3\", \"pci-cde-restricted\") | not) | \"\(.metadata.namespace)/\(.metadata.name)  \(\$scc)\""

section "Tokens of service accounts that never expire" "secrets --field-selector type=kubernetes.io/service-account-token" \
  ".items[] | select(.metadata.namespace | $platform | not) | \"\(.metadata.namespace)/\(.metadata.name)  for \(.metadata.annotations[\"kubernetes.io/service-account.name\"])\""

section "Routes without TLS" routes.route.openshift.io \
  '.items[] | select(.spec.tls == null) | "\(.metadata.namespace)/\(.metadata.name)  \(.spec.host)"'

section "Registries that images outside the platform come from" pods \
  ".items[] | select(.metadata.namespace | $platform | not) | .spec.containers[].image | if test(\"^[^/]+[.:][^/]*/\") then split(\"/\")[0] else \"no registry in the name of the image\" end"
