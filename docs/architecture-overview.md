# How the cluster is laid out

![One payment through the cluster](flows.svg)

The example is a payment page. `web` takes the order and `payment-service` handles the
card. They live in two namespaces because they are not trusted alike, and everything else
follows from that.

## The connections

What is not in this table does not get through.

| | From and to | Port | Opened by |
| --- | --- | --- | --- |
| 1 | Browser to router | 443 | The route `web` in `network/ingress-config.yaml` |
| 2 | Router to `web` | 8443 | `web-from-router` |
| 3 | `web` to `payment-service` | 8443 | `web-to-payment` on one side and `payment-from-web` on the other |
| 4 | `payment-service` to the card processor | 443 | `payment-to-outside`, then the egress firewall by name |
| 5 | `payment-service` to Vault | 8200 | The same two |
| 6 | `payment-service` to the database | 5432 | The same two |
| 7 | Both to the DNS of the cluster | 5353 | `allow-dns` |

The policies are in `policies/network-policies.yaml` and the firewall in
`network/egress-firewall.yaml`. The build namespace, `ci-cd`, has rules of its own in the
same file and no connection to the other two.

## Every question is asked twice

Any of these can fail or be set wrong, so none of them is asked alone.

| Question | First answer | Second answer |
| --- | --- | --- |
| May this pod start? | The SCC, `hardening/scc-profiles.yaml` | Pod Security, the labels of the namespace |
| May this image start? | Its registry, `policies/opa-constraints.yaml` | Its signature, `ci-cd/image-signing.yaml` |
| May these two talk? | The network policy, by label | The mesh, by the account of the caller, `network/service-mesh.yaml` |
| May this leave the cluster? | The network policy, by port | The egress firewall, by name |
| May this person do that? | The identity provider and its second factor | The role, `rbac/cluster-roles.yaml` |
| Did somebody do it anyway? | The audit log of the API server | The audit rules on the node, and Falco |

## Who looks after what

| | Platform team | Security team | Developers |
| --- | --- | --- | --- |
| Nodes, upgrades, API server, etcd | does | is told | |
| Network and admission rules | is asked | does | are told |
| Roles and groups | does | approves | |
| Images and what is in them | | sets the rules | do |
| Alerts from the CDE | answers | answers | are asked |

## Not part of it

A firewall for web applications, protection against floods of traffic, a log platform, a
SIEM and the installation of the cluster itself. The examples also leave out storage for
card data: `payment-service` keeps none in the cluster.
