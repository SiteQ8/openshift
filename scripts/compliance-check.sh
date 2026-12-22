#!/usr/bin/env bash
# Compares a running cluster with what this blueprint sets. It reads and changes nothing.
#
#   scripts/compliance-check.sh
#
# PASS     as the blueprint has it
# FAIL     otherwise
# UNKNOWN  your account may not read it, so nothing is said about it
#
# Ends with 0 when everything passes, 1 when something fails or is unknown, 2 when it
# could not run. A pass says that a setting is in place, not that a requirement is met.
set -uo pipefail

for tool in oc jq; do
  command -v "$tool" >/dev/null || { echo "$tool is not installed" >&2; exit 2; }
done
oc whoami >/dev/null 2>&1 || { echo "Not signed in to a cluster. Run oc login first." >&2; exit 2; }

errors=$(mktemp)
trap 'rm -f "$errors"' EXIT
pass=0 fail=0 unknown=0

# an object as JSON, null when the cluster does not have it, "error" when it cannot be read
object() {
  local out
  if out=$(oc get "$@" -o json 2>"$errors"); then printf '%s' "$out"
  elif grep -qiE "not found|doesn't have a resource type" "$errors"; then printf 'null'
  else printf '"error"'
  fi
}

# text, requirement of PCI DSS, JSON, a filter for jq that gives true when all is well
check() {
  local word
  if [ "$3" = '"error"' ]; then word=UNKNOWN; unknown=$((unknown + 1))
  elif [ "$(jq -r "$4" <<<"$3" 2>/dev/null)" = true ]; then word=PASS; pass=$((pass + 1))
  else word=FAIL; fail=$((fail + 1))
  fi
  printf '  %-8s %-64s %s\n' "$word" "$1" "$2"
}

# names under a line that did not pass
list() { [ -n "$1" ] && sed 's/^/             /' <<<"$1"; }

echo "Cluster: $(oc whoami --show-server)"
echo "Date:    $(date -u '+%Y-%m-%d %H:%M UTC')"

echo
echo "Sign in"
kubeadmin=$(oc get secret kubeadmin -n kube-system -o name 2>"$errors" | jq -R . )
[ -z "$kubeadmin" ] && { grep -qi 'not found' "$errors" && kubeadmin=null || kubeadmin='"error"'; }
check "The account kubeadmin is gone" 2.2.2 "$kubeadmin" '. == null'
oauth=$(object oauth cluster)
check "People sign in through OpenID Connect and no other way" 8.4.2 "$oauth" \
  '(.spec.identityProviders // []) | length > 0 and all(.type == "OpenID")'
check "A session ends after fifteen idle minutes" 8.2.8 "$oauth" \
  '[(.spec.tokenConfig.accessTokenInactivityTimeout // "") | scan("([0-9]+)([hms])") | (.[0] | tonumber) * {"h": 3600, "m": 60, "s": 1}[.[1]]] | add // 0 | . > 0 and . <= 900'
check "Nobody makes projects for themselves" 7.2.2 "$(object clusterrolebinding self-provisioners)" \
  '. == null or ((.subjects // []) | length == 0)'

echo
echo "API server and etcd"
api=$(object apiserver cluster)
check "The bodies of changes are in the audit log" 10.2.1 "$api" '.spec.audit.profile | IN("WriteRequestBodies", "AllRequestBodies")'
check "TLS 1.2 is the oldest version" 4.2.1 "$api" '(.spec.tlsSecurityProfile.type // "Intermediate") | IN("Intermediate", "Modern")'
check "etcd is set to be encrypted" 3.6.1 "$api" '.spec.encryption.type | IN("aesgcm", "aescbc")'
check "and what was in it before is encrypted as well" 3.6.1 "$(object kubeapiserver cluster)" \
  'any(.status.conditions[]?; .type == "Encrypted" and .reason == "EncryptionCompleted")'
forwarder=$(object clusterlogforwarder.observability.openshift.io -A)
[ "$forwarder" = null ] && forwarder=$(object clusterlogforwarder.logging.openshift.io -A)
check "The audit log is forwarded out of the cluster" 10.3.3 "$forwarder" 'any(.items[]?.spec.pipelines[]?; .inputRefs | index("audit") != null)'

echo
echo "Network"
spaces=$(object namespaces)
policies=$(object networkpolicies.networking.k8s.io -A)
open='"error"'
if [ "$spaces" != '"error"' ] && [ "$policies" != '"error"' ]; then
  # both lists can be long, so they go in as files and not on the command line
  open=$(jq -s '.[0] as $n | .[1] as $p
    | [$p.items[] | select(.spec.podSelector == {} and ((.spec.policyTypes // []) | sort) == ["Egress", "Ingress"]
      and ((.spec.ingress // []) | length) == 0 and ((.spec.egress // []) | length) == 0) | .metadata.namespace] as $closed
    | [$n.items[].metadata.name | select(test("^(default|openshift|openshift-.*|kube-.*)$") | not)] - $closed' <(printf '%s' "$spaces") <(printf '%s' "$policies"))
fi
check "Every namespace starts from a default deny" 1.3.1 "$open" 'length == 0'
[ "$open" != '"error"' ] && list "$(jq -r '.[]' <<<"$open")"
check "Traffic leaves the CDE only to named destinations" 1.3.2 "$(object egressfirewall.k8s.ovn.org default -n pci-cde)" \
  '(.spec.egress // []) | length > 1 and (last | .type == "Deny" and .to.cidrSelector == "0.0.0.0/0")'

echo
echo "The CDE"
check "The namespace accepts restricted pods only" 2.2.6 "$(object namespace pci-cde)" '.metadata.labels["pod-security.kubernetes.io/enforce"] == "restricted"'
check "It has nodes of its own" 2.2.3 "$(object nodes -l node-role.kubernetes.io/pci-cde)" \
  '(.items // []) | length > 0 and all(any(.spec.taints[]?; .key == "pci-cde" and .effect == "NoSchedule"))'
pods=$(object pods -n pci-cde)
check "Its pods run under the SCC pci-cde-restricted" 2.2.6 "$pods" '(.items // []) | length > 0 and all(.metadata.annotations["openshift.io/scc"] == "pci-cde-restricted")'
[ "$pods" != '"error"' ] && list "$(jq -r '.items[]? | select(.metadata.annotations["openshift.io/scc"] != "pci-cde-restricted") | "\(.metadata.name): \(.metadata.annotations["openshift.io/scc"] // "no SCC")"' <<<"$pods")"
admins=$(object clusterrolebindings)
shell=$(oc adm policy who-can create pods/exec -n pci-cde -o json 2>"$errors") || shell='"error"'
if [ "$admins" != '"error"' ] && [ "$shell" != '"error"' ]; then
  # everybody who can, less the platform and whoever holds cluster-admin
  shell=$(jq -s '
    [.[0].items[] | select(.roleRef.name == "cluster-admin") | .subjects[]?
      | if .kind == "ServiceAccount" then "system:serviceaccount:\(.namespace):\(.name)" else .name end] as $admins
    | ((.[1].users // []) + (.[1].groups // []) - $admins)
    | map(select(test("^system:(masters|admin|serviceaccount:(openshift|kube)-.*)") | not))' \
    <(printf '%s' "$admins") <(printf '%s' "$shell"))
else shell='"error"'
fi
check "Only administrators of the cluster can open a shell in it" 7.2.2 "$shell" 'length == 0'
[ "$shell" != '"error"' ] && list "$(jq -r '.[]' <<<"$shell")"

echo
echo "$pass pass, $fail fail, $unknown unknown"
[ $((fail + unknown)) -eq 0 ]
