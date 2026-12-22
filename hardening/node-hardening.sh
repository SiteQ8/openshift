#!/usr/bin/env bash
# Writes the MachineConfigs that carry the files in hardening/node/ to the nodes.
# It writes files on this machine and touches no cluster.
#
#   hardening/node-hardening.sh [folder]        default: node-configs
#
# Applying them restarts the nodes of a pool one after another, so read them first and
# begin with a pool that can spare a node.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
out="${1:-node-configs}"
mkdir -p "$out"

# pool, name, path on the node, mode, file in hardening/node/
config() {
  cat > "$out/99-$1-$2.yaml" <<EOF
apiVersion: machineconfiguration.openshift.io/v1
kind: MachineConfig
metadata:
  name: 99-$1-$2
  labels:
    machineconfiguration.openshift.io/role: $1
spec:
  config:
    ignition:
      version: 3.2.0
    storage:
      files:
        - path: $3
          mode: $4
          overwrite: true
          contents:
            source: data:text/plain;charset=utf-8;base64,$(base64 < "$here/node/$5" | tr -d '\n')
EOF
}

for pool in master worker; do
  config "$pool" sysctl /etc/sysctl.d/99-hardening.conf 0644 sysctl.conf
  config "$pool" audit /etc/audit/rules.d/75-hardening.rules 0600 audit.rules
  config "$pool" chrony /etc/chrony.conf 0644 chrony.conf
done

echo "Written to $out:"
ls -1 "$out"
echo
echo "To apply them to the workers and follow the restart:"
echo "  oc apply -f $out/99-worker-sysctl.yaml -f $out/99-worker-audit.yaml -f $out/99-worker-chrony.yaml"
echo "  oc get machineconfigpool worker -w"
