# PCI DSS and the files

Which requirement each file serves, and what is still yours to do. The numbers are those
of PCI DSS v4.0.1. A setting in a cluster is evidence for a requirement and never the
whole of it, so the last column is not optional.

| Requirement | What is set | File | What is left to you |
| --- | --- | --- | --- |
| 1.2.5 | Every open port stands in a file with the reason beside it | `policies/network-policies.yaml` | The approval of each one |
| 1.3.1 | What may reach the CDE is one workload on one port | `policies/network-policies.yaml` | The review of the rules every six months, 1.2.7 |
| 1.3.2 | The CDE reaches three named destinations and nothing else outside | `network/egress-firewall.yaml` | Your own destinations in place of the samples |
| 1.4.2 | One route is published, and the CDE cannot publish a service | `network/ingress-config.yaml` | What stands in front of the cluster |
| 2.2.2 | The first account, kubeadmin, is removed | `docs/deployment-guide.md` | The accounts of everything beside the cluster |
| 2.2.3 | The CDE has nodes of its own | `pci-dss/cde-namespace.yaml` | Enough of these nodes to lose one |
| 2.2.6 | Pods have no root, no way to rise and a filesystem they cannot write | `hardening/scc-profiles.yaml` | The settings inside your images |
| 2.2.6 | Kernel settings of the nodes | `hardening/node-hardening.sh` | A restart of every node, one after another |
| 3.6.1 | Passwords and keys come from Vault, and etcd is encrypted | `pci-dss/payment-service.yaml` | The keys themselves: who holds them and when they change |
| 4.2.1 | TLS 1.2 or newer from the browser to the pod | `network/ingress-config.yaml` | The list of your certificates, 4.2.1.1 |
| 6.3.1 | An image with a serious fault that has a fix is not signed | `ci-cd/tekton-pipeline.yaml` | The faults without a fix, and those found after the release |
| 6.3.2 | A list of what is in each image is attached to it | `ci-cd/tekton-pipeline.yaml` | A place to search all the lists at once |
| 6.5.1 | A rule changed by hand goes back to what is in Git | `ci-cd/argocd-config.yaml` | A second person who approves each change |
| 6.5.4 | Developers read production and do not change it | `rbac/namespace-roles.yaml` | The same line in the systems around the cluster |
| 7.2.2 | Roles for four teams, none of them with a shell in a pod | `rbac/cluster-roles.yaml` | Who is in which group |
| 7.2.4 | A list of who holds what, ready for the review | `scripts/security-audit.sh` | The review itself, every six months |
| 7.2.5 | An account for each workload, with no token where none is needed | `rbac/service-accounts.yaml` | The accounts that your operators bring with them |
| 8.2.8 | A session ends after fifteen idle minutes | `rbac/oauth-config.yaml` | The same in every console beside the cluster |
| 8.4.2 | There is one way to sign in, through the identity provider | `rbac/oauth-config.yaml` | The second factor, which is asked for there |
| 10.2.1 | The API server records changes, and what people read | `hardening/cluster-hardening.yaml` | The logs of the payment application |
| 10.3.3 | The check looks whether the audit log leaves the cluster | `scripts/compliance-check.sh` | The place it goes to, and twelve months of it, 10.5.1 |
| 10.6.2 | The nodes take their time from your servers | `hardening/node/chrony.conf` | The names of those servers |
| 11.5.1 | Falco reports a program that does not belong in the CDE | `monitoring/falco-rules.yaml` | Your own list of the programs that do, and something that watches the network traffic, which Falco does not |
| 12.10.1 | How to bring back etcd and a namespace | `disaster-recovery/dr-runbook.md` | The rest of the response plan, and practice |
| 12.10.5 | Alerts for the CDE | `monitoring/prometheus-rules.yaml` | Somebody who answers them |

## Not here

- **Requirement 3.5.1, card numbers that cannot be read where they are stored.** Encrypted
  disks and an encrypted etcd do not meet it: the application has to encrypt, shorten or
  replace the number itself.
- **Requirement 5, malicious software.** Falco notices behaviour. It is not an
  anti-malware solution.
- **A security control that stops, 10.7.2.** Nothing here tells you that Falco, the log
  forwarder or the admission rules no longer run. Watch them yourself.
- **Requirement 9**, the building, and most of **requirement 12**, the organisation.
- **Scans and penetration tests, 11.3 and 11.4.** Nothing here replaces them.
- **The scope.** With these files in place the whole cluster is still in scope, because its
  administrators can reach the CDE. Agree on the scope with your assessor before you build.
