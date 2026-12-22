# Putting it in place

Begin with a cluster you can afford to lose. The order below matters, and so does the
column on what each step can break.

## Before

- OpenShift 4.14 or newer with OVN-Kubernetes, which is the default network
- `oc`, signed in as an administrator of the cluster, and `jq`
- An etcd backup, as in [dr-runbook.md](../disaster-recovery/dr-runbook.md)
- The names changed to yours: `bank.example`, `processor.example`, `192.0.2.10`, and the
  groups in `rbac/` and `pci-dss/access-controls.yaml`

## 1. What needs no operator

```bash
scripts/cluster-bootstrap.sh            # the cluster checks each file, nothing changes
oc apply -f policies/pod-security.yaml -f pci-dss/cde-namespace.yaml
scripts/cluster-bootstrap.sh            # now every file should be accepted
scripts/cluster-bootstrap.sh --apply
```

| Step | What it can break | How to see it | How to go back |
| --- | --- | --- | --- |
| Pod Security labels | Pods that run as root do not start any more | `oc get events -A` with `violates PodSecurity` | Set `enforce` to `baseline` |
| Default deny | A connection nobody wrote down | The pod times out, and works again without the policy | Add the missing policy |
| Egress firewall | A destination that changed its name | The same, for a name outside | Add the name above the last rule |
| Projects by request only | People who made their own projects | They tell you | `oc adm policy add-cluster-role-to-group self-provisioner system:authenticated:oauth` |
| Audit profile, TLS, etcd | Old clients without TLS 1.2. The API servers restart one after another | `oc get clusteroperators` | Set `encryption.type` to `identity` and wait |

## 2. Signing in

Do this with a second terminal that stays signed in as an administrator.

```bash
oc create secret generic oidc-client -n openshift-config --from-literal=clientSecret=...
oc apply -f rbac/oauth-config.yaml
oc get clusteroperator authentication -w
```

Sign in through the identity provider, give your administrators their role through a
group, and check that one of them really has it. Only then remove the first account:

```bash
oc adm policy add-cluster-role-to-group cluster-admin platform-team
oc auth can-i '*' '*' --all-namespaces      # as one of them, must say yes
oc delete secret kubeadmin -n kube-system   # this cannot be undone
```

## 3. The nodes

```bash
oc label node <node> node-role.kubernetes.io/pci-cde=""
oc adm taint node <node> pci-cde=true:NoSchedule

hardening/node-hardening.sh node-configs
oc apply -f node-configs/99-worker-sysctl.yaml     # one file first
oc get machineconfigpool worker -w                 # every node restarts, one at a time
```

If a node does not come back, `oc delete machineconfig 99-worker-sysctl` puts the pool on
its way to the old settings.

## 4. The parts with an operator

Install each operator first, then apply its file. None depends on another.

| File | Needs | Note |
| --- | --- | --- |
| `policies/gatekeeper-templates.yaml`, then `policies/opa-constraints.yaml` | Gatekeeper | Read `oc get constraints` for a week before you change `dryrun` to `deny` |
| `policies/kyverno-policies.yaml` | Kyverno 1.13 to 1.19 | In place of the project template, or beside it. Version 1.20 no longer acts on a `ClusterPolicy` |
| `network/service-mesh.yaml` | OpenShift Service Mesh | Only after both workloads have their sidecar |
| `monitoring/prometheus-rules.yaml` | Monitoring of user projects | Set `enableUserWorkload: true` in the config map `cluster-monitoring-config`. Edit the map and do not replace it, it holds your other settings |
| `monitoring/falco-rules.yaml` | Helm | These are values for the chart, the command is in the file |
| `ci-cd/tekton-pipeline.yaml` | OpenShift Pipelines | Run it with the account `release-checks` and an image of Cosign 2 |
| `ci-cd/image-signing.yaml` | Sigstore policy controller | Label the namespaces last. From then on, what is not signed does not start |
| `ci-cd/argocd-config.yaml` | OpenShift GitOps | Its controller needs rights on these kinds: `oc adm policy add-cluster-role-to-user cluster-security-admin -z openshift-gitops-argocd-application-controller -n openshift-gitops` |
| `disaster-recovery/velero-config.yaml` | OADP | The secret `cloud-credentials` first |

## 5. Looking at the result

```bash
scripts/compliance-check.sh                        # what is set and what is not
scripts/security-audit.sh > review.txt             # what a person has to judge
```

Then try what should fail. Keep the labels in the first line: without them the copy of the
pod falls under the default deny alone, and the test passes whatever your other rules say.

```bash
oc debug deployment/web -n app-production --keep-labels -- curl -m 5 https://example.com   # must time out
oc auth can-i create pods/exec -n pci-cde --as=somebody --as-group=cde-operators           # must say no
```

## Settings that look like hardening and stop a cluster

Each of these was in the first version of this blueprint, and each reads well in a list of
controls. They are kept here because they are easy to write again.

| It says | It does |
| --- | --- |
| `net.ipv4.ip_forward = 0` on the nodes | The node stops routing for its pods. The benchmark for a Linux server asks for it, and a node is a router |
| DNS allowed on port 53 | Names stop resolving. The DNS pods listen on 5353, and the policy sees the port after the service has translated it |
| A policy that allows everything except the metadata address | Everything is open again. Policies add up, so the exception forbids nothing |
| A default deny for `all()` in Calico, or a registry rule for every namespace | The pods of the platform are cut off or refused, and the next upgrade does not finish |
| A role with a second rule whose verbs are `[]`, to take a right away | The API server refuses the role. Without that rule, `resources: ["*"]` reads every secret |
| Encryption in one file and the audit profile in another, both for `APIServer/cluster` | Applying the second removes the first |
| Admission rules set to refuse from the first day | What was running keeps running, and does not start again after the next restart of its node |
