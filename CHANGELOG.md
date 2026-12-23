# Changelog

## Unreleased

- `tests/flows.py` works out from the policies, the route and the egress firewall which
  connections are open and by which rule, and what stops a call. No cluster is asked
- `tests/check.py` holds the table of connections in `docs/architecture-overview.md` to it,
  and finds a door that one end opens and the other does not
- `gui/index.html` has a new face and begins with its table. On a phone the rows use the
  whole width
- A page explains the connections as a crossword: https://github.3li.info/openshift/

## 3.0.0, December 2026

The manifests were read again line by line. Several did not do what they said, and a few
could harm a cluster. They are corrected, the set is smaller, and `tests/check.py` holds
what was learned.

### If you applied an earlier version

| Look for | Why | What to do |
| --- | --- | --- |
| MachineConfig `99-worker-sysctl-hardening` | It turns off IP forwarding on the nodes, which their pods need | `oc delete machineconfig 99-worker-sysctl-hardening` |
| ClusterRole `namespace-viewer` | The API server refuses it as it was written. Without its last rule it is accepted, and reads every secret of its namespace | Bind the role `view` and delete it |
| MachineConfig `99-master-etcd-encryption-config` | It has no effect and leaves a file with a key on the control plane | Delete it. The encryption is set in `APIServer/cluster` |
| NetworkPolicy `deny-metadata-service` | It opens all other traffic to the outside | Delete it |
| Calico policy `default-deny-all` | It cuts off the pods of the platform | Delete it |
| Constraints `allowed-registries` and `deny-privileged-containers` | They refuse pods of the platform | Delete them and use the new ones |
| APIServer `cluster` | Two files wrote to it, and the second removed the audit and TLS profiles of the first | Apply `hardening/cluster-hardening.yaml` |

### Corrected

- DNS is allowed on 5353, the port of the DNS pods
- The egress firewall is named `default`, the only name OVN-Kubernetes takes
- A new project starts from a real project template and has an administrator
- Roles have no empty lists of verbs, which the API server refuses
- The scripts no longer stop at the first check, and the bootstrap creates the namespaces
  before what lives in them. With no option it changes nothing
- `compliance-check.sh` says `UNKNOWN` for what it cannot read. It used to say that all was
  well
- The steps of the pipeline run in images that have no shell
- People sign in through one provider. The second one took a password without a second
  factor
- The numbers of PCI DSS are those of v4.0.1, and each comes with what is left to you
- The alerts serve 12.10.5 and not 10.7.2, which is about security controls that stop
- The limit on requests to the route is counted over ten seconds
- The Kyverno policies name the versions that act on them, and the pipeline the version of
  Cosign it is written for
- `security-audit.sh` takes `restricted-v3`, the SCC of new clusters, for what it is

### Removed

- The dashboard with its sign in page and sample scores. `gui/index.html` now shows the
  files and the requirements they serve
- The Calico, Grafana and audit policy files, which OpenShift does not use in that form
- The claims about SOC 2, ISO 27001, NIST SP 800-53 and MITRE ATT&CK, for which there was no
  mapping behind them

## 2.0.0, March 2026

- Community files and a check of the YAML in GitHub Actions
- Charts in the dashboard

## 1.0.0, 2025

- First version
