<!-- logo -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="about/logo-dark.svg">
    <img src="about/logo.svg" height="84" alt="OpenShift Secure Architecture">
  </picture>
</p>
<!-- /logo -->

# OpenShift Secure Architecture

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
  `scripts/cluster-bootstrap.sh`, which changes nothing, on a cluster you can afford to lose
- Use it only on clusters you own or have written permission to change
- It does not make a cluster compliant by itself. The mapping says for each requirement what
  is left to you, and names those it does not touch
- It is independent work and represents neither Red Hat nor the PCI Security Standards
  Council
- If you applied an earlier version, read [CHANGELOG.md](CHANGELOG.md) first. Some of its
  settings have to be taken back

<!-- about -->
## The author and the book

<a href="https://cyberingulf.3li.info/"><img src="about/books-en.webp" width="360" align="right" alt="The two books standing side by side, the English textbook in front and the Arabic reference behind it"></a>

OpenShift Secure Architecture is by [Ali AlEnezi](https://3li.info), a senior security architect in Kuwait who leads security architecture at one of the largest financial institutions in the country and chairs cybersecurity risk committees in the financial sector in Kuwait and the Arabian Gulf.

Its information is used to update his textbook, [Cybersecurity in the Gulf](https://cyberingulf.3li.info/). A mistake found in a setting is corrected in its file with the reason beside it, and the cloud chapter uses these same mistakes to explain misconfiguration. It adds:

- Seven settings that look like hardening and stop a cluster, each with what it really does (chapter 8, Network and Cloud Security, Residency and Sovereignty)
- A drawing of one payment through a cluster, with the rule that opens each connection (chapter 11, Security Architecture in Practice)
- A table that sets beside each requirement of PCI DSS the file that serves it and what the organisation still has to do (chapter 17, Financial Services Security)
- The etcd backup and the file beside it that holds its key, and why the two are kept apart (chapter 23, Cyber Resilience and National Strategy)

<br clear="both">

<div dir="rtl">

## عن الأداة والكتاب

<a href="https://gulfcyber.3li.info/"><img src="about/books-ar.webp" width="360" align="left" alt="الكتابان واقفان جنبا إلى جنب، المرجع العربي في الأمام والكتاب الإنجليزي خلفه"></a>

ملفات إعداد لعنقود OpenShift يستقبل مدفوعات البطاقات، وهي تتبع عملية دفع واحدة من المتصفح إلى معالج البطاقات، فتفتح الاتصالات التي تحتاج إليها وتغلق ما سواها.

الأداة من إعداد [علي العنزي](https://3li.info)، وهو مهندس وقيادي في أمن المعلومات يقود هندسة الأمن في إحدى كبرى المؤسسات المالية في الكويت، ويرأس لجانا لمخاطر الأمن السيبراني في القطاع المالي في الكويت والخليج العربي.

تستخدم معلومات الأداة في تحديث كتابه [«المرجع الخليجي الشامل في الأمن السيبراني»](https://gulfcyber.3li.info/).

كل خطأ يظهر في إعداد يصحح في ملفه ويكتب سببه بجانبه، وبهذه الأخطاء نفسها يشرح فصل الحوسبة السحابية الإعداد الخاطئ.

- جدول يضع أمام كل متطلب من PCI DSS الملف الذي يخدمه وما يبقى على الجهة أن تعمله (الفصل 4، الحوكمة والسياسات والأطر والامتثال)
- سبعة إعدادات تبدو تحصينا وهي توقف العنقود، ومع كل إعداد ما يفعله حقا (الفصل 10، أمن الحوسبة السحابية)
- رسم لعملية دفع واحدة داخل العنقود، ومع كل اتصال القاعدة التي تفتحه (الفصل 13، المعمارية الأمنية)
- نسخة etcd الاحتياطية والملف الذي يحمل مفتاحها، ولماذا يحفظ كل منهما في مكان (الفصل 16، استمرارية الأعمال والتعافي من الكوارث)

<br clear="both">

</div>
<!-- /about -->

## Licence

MIT, see [LICENSE](LICENSE).
