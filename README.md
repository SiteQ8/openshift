# <img src="about/mark.svg" width="36" height="36" alt="" align="center"> OpenShift Secure Architecture

<!-- film -->
![Ten seconds of drawing: the policies are read one after another, and each connection appears on the plan as its policy opens it. Nothing was applied to a live cluster](about/flow.gif)

An OpenShift setup for card payments that opens only the connections a payment needs.

**[How it works](https://github.3li.info/openshift/)** | [بالعربية](#بالعربية)
<!-- /film -->

Manifests for an OpenShift cluster that takes card payments. They follow one payment from
the browser to the card processor, open the connections it needs and keep the rest closed.
Each file says why it is there and which requirement of PCI DSS v4.0.1 it serves.

It is for platform and security engineers who build or review such a cluster. Copy what
you need, change the names, and try it on a test cluster first.

![One payment through the cluster](docs/flows.svg)

## Where to begin

| You want to | Go to |
| --- | --- |
| See how the parts fit together | [docs/architecture-overview.md](docs/architecture-overview.md) |
| Put it in place, and know what each step can break | [docs/deployment-guide.md](docs/deployment-guide.md) |
| Find the file for a requirement, and what is left to you | [pci-dss/requirement-mapping.md](pci-dss/requirement-mapping.md), or open `gui/index.html` in a browser |
| Discuss what an attacker would still try | [docs/threat-model.md](docs/threat-model.md) |
| Bring a cluster or a namespace back | [disaster-recovery/dr-runbook.md](disaster-recovery/dr-runbook.md) |

## Use it

```bash
git clone https://github.com/SiteQ8/openshift.git
cd openshift

scripts/cluster-bootstrap.sh            # the cluster checks each file, nothing changes
scripts/cluster-bootstrap.sh --apply    # applies, after you type the address of the cluster

scripts/compliance-check.sh             # what is set and what is not
scripts/security-audit.sh               # who holds what, for a person to judge
```

The scripts need `oc`, signed in to the cluster, and `jq`. The last two only read. What the
check prints on a cluster that has just been installed, here from the stand-in cluster of
the tests:

```
Sign in
  FAIL     The account kubeadmin is gone                                    2.2.2
  FAIL     People sign in through OpenID Connect and no other way           8.4.2
  FAIL     A session ends after fifteen idle minutes                        8.2.8
  FAIL     Nobody makes projects for themselves                             7.2.2

Network
  FAIL     Every namespace starts from a default deny                       1.3.1
             shop
  FAIL     Traffic leaves the CDE only to named destinations                1.3.2
```

Where your account may not read something the check says `UNKNOWN`, and never `PASS`.

## The files

| File | What it does |
| --- | --- |
| `hardening/cluster-hardening.yaml` | Audit profile, TLS, encryption of etcd, and what a new project starts with |
| `hardening/scc-profiles.yaml` | The SCC of the CDE, and who may use it |
| `hardening/node-hardening.sh` | Writes the MachineConfigs for the kernel settings, audit rules and time servers in `hardening/node/` |
| `policies/pod-security.yaml` | The namespaces of the application and of the builds |
| `policies/network-policies.yaml` | Every connection inside the cluster, one policy for each |
| `policies/gatekeeper-templates.yaml`, `policies/opa-constraints.yaml` | For Gatekeeper: registries, pinned images, requests and limits, labels. They begin by reporting only |
| `policies/kyverno-policies.yaml` | For Kyverno up to 1.19: writes the default deny into each new namespace |
| `network/egress-firewall.yaml` | The three destinations outside, by name |
| `network/ingress-config.yaml` | The router and the one public route |
| `network/service-mesh.yaml` | For Service Mesh: who may call the CDE, by account |
| `rbac/cluster-roles.yaml`, `rbac/namespace-roles.yaml` | Roles for the teams |
| `rbac/service-accounts.yaml` | An account for each workload |
| `rbac/oauth-config.yaml` | Signing in through OpenID Connect |
| `pci-dss/cde-namespace.yaml`, `pci-dss/access-controls.yaml` | The cardholder data environment and who gets into it |
| `pci-dss/payment-service.yaml` | A workload that meets all the rules, to copy from |
| `monitoring/prometheus-rules.yaml` | Alerts for the CDE |
| `monitoring/falco-rules.yaml` | Values for the Falco chart, with four rules |
| `ci-cd/tekton-pipeline.yaml` | Scan an image, list what is in it, sign it |
| `ci-cd/image-signing.yaml` | Only signed images start |
| `ci-cd/argocd-config.yaml` | Keeps the rules as they are in Git |
| `disaster-recovery/velero-config.yaml` | Backups of the namespaces, with OADP |

## Checking the manifests

```bash
python3 tests/check.py
```

It needs no cluster, only Python with PyYAML, `bash` and `jq`. It looks for what a cluster
would refuse and for what it would accept to its harm: an object written twice, a role
without verbs, DNS on the wrong port, a policy that opens what the default deny closed. It
also runs the scripts against a stand-in for `oc`.

```bash
python3 tests/flows.py                 # every open connection, and the rule that opens it
python3 tests/flows.py web database    # may the first call the second, and what decides it
```

This one works the answers out from the policies, the route and the egress firewall. Ask it
again after you change a policy. The check holds the table in `docs/architecture-overview.md`
to its answers, and finds a door that is open on one side only.

## Before you use it

- This version has been through that check and not through a running cluster. Begin with
  `scripts/cluster-bootstrap.sh`, which changes nothing, on a cluster you can afford to lose.
- Use it only on clusters you own or have written permission to change.
- It does not make a cluster compliant by itself. The mapping says for each requirement what
  is left to you, and names those it does not touch.
- It is independent work and represents neither Red Hat nor the PCI Security Standards
  Council.
- If you applied an earlier version, read [CHANGELOG.md](CHANGELOG.md) first. Some of its
  settings have to be taken back.

<!-- about -->
## In my textbook

<a href="https://cyberingulf.3li.info/"><img src="about/books-en.webp" width="280" align="right" alt="The two books standing side by side, the English textbook in front and the Arabic reference behind it"></a>

Chapter 8 of my textbook, [Cybersecurity in the Gulf](https://cyberingulf.3li.info/), asks that workloads be kept apart, so that a web server in the wrong hands cannot reach the database of another application. In the drawing on its page, the web front and the database have no arrow between them.

OpenShift Secure Architecture is the work of [Ali AlEnezi](https://3li.info), a senior security architect in Kuwait. [My other tools](https://github.3li.info/)

<br clear="both">

<div dir="rtl">

## بالعربية

<!-- film-ar -->
إعداد OpenShift لاستقبال بطاقات الدفع، لا يفتح من الاتصالات إلا ما تحتاجه العملية.

**[شرحها](https://github.3li.info/openshift/ar/)**
<!-- /film-ar -->

<a href="https://gulfcyber.3li.info/"><img src="about/books-ar.webp" width="280" align="left" alt="الكتابان واقفان جنبا إلى جنب، المرجع العربي في الأمام والكتاب الإنجليزي خلفه"></a>

يطلب فصل المعمارية الأمنية في كتابي [«المرجع الخليجي الشامل في الأمن السيبراني»](https://gulfcyber.3li.info/) تجزئة الشبكة حتى لا يصل أي مكون إلا إلى ما يحتاج إليه، والرسم في أعلى الصفحة يبين ذلك لعملية دفع واحدة.

&rlm;OpenShift Secure Architecture من عمل [علي العنزي](https://3li.info)، وهو مهندس وقيادي في أمن المعلومات في الكويت، و[هذه بقية أدواتي](https://github.3li.info/ar/).

<br clear="both">

</div>
<!-- /about -->

## Licence

MIT, see [LICENSE](LICENSE).
