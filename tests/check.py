#!/usr/bin/env python3
"""Checks the manifests without a cluster, and the scripts against a stand-in for oc.

    python3 tests/check.py        needs PyYAML, bash and jq

It finds what a cluster would refuse or, worse, accept: an object written twice, a role
with no verbs, DNS on the wrong port, a policy that opens what the default deny closed.
tests/flows.py works out from the policies who may talk to whom, and the table in the
documentation has to say the same.
It cannot tell whether a cluster runs well with these files. Only a test cluster can.
"""
import base64, html.parser, json, os, pathlib, re, subprocess, sys, tempfile, yaml
import flows

ROOT = pathlib.Path(__file__).resolve().parent.parent
VALUES = {"monitoring/falco-rules.yaml"}  # values for a chart, not objects
PLATFORM = {"openshift-config", "openshift-ingress-operator", "openshift-gitops", "openshift-adp"}
BUILT_IN = {"view", "edit", "admin", "cluster-admin", "self-provisioner"}
CLUSTER_WIDE = {"APIServer", "OAuth", "Project", "ClusterRole", "ClusterRoleBinding", "Namespace", "SecurityContextConstraints", "ConstraintTemplate", "ClusterPolicy", "ClusterImagePolicy",
                "AllowedRegistries", "PinnedImages", "RequiredResources", "RequiredLabels"}
bad = []
done = 0


def check(ok, text):
    global done
    done += 1
    if not ok:
        bad.append(text)


files = sorted(str(p.relative_to(ROOT)) for p in ROOT.rglob("*.yaml") if ".github" not in p.parts)
objects = [(f, d) for f in files if f not in VALUES for d in yaml.safe_load_all((ROOT / f).read_text()) if d]
of = lambda kind: [(f, d) for f, d in objects if d["kind"] == kind]
name = lambda d: d["metadata"]["name"]
space = lambda d: d["metadata"].get("namespace")

# ---- form
seen = {}
for f, d in objects:
    key = (d["apiVersion"].split("/")[0], d["kind"], space(d), name(d))
    check(key not in seen, f"{f}: {d['kind']}/{name(d)} is also in {seen.get(key)}, and applying one undoes the other")
    seen[key] = f
    check(bool(space(d)) != (d["kind"] in CLUSTER_WIDE), f"{f}: {d['kind']}/{name(d)} has a namespace where none belongs, or none where one is needed")
    check("latest" not in re.findall(r"image: .*:(\w+)$", yaml.safe_dump(d), re.M), f"{f}: an image with the tag latest")
spaces = {name(d) for _, d in of("Namespace")}
for f, d in objects:
    check(space(d) in spaces | PLATFORM | {None}, f"{f}: {d['kind']}/{name(d)} is in {space(d)}, which nothing creates")

# ---- roles
roles = {("ClusterRole", None, r) for r in BUILT_IN} | {(k, space(d), name(d)) for k in ("Role", "ClusterRole") for _, d in of(k)}
accounts = {(space(d), name(d)) for _, d in of("ServiceAccount")}
for f, d in of("Role") + of("ClusterRole"):
    for rule in d["rules"]:
        check(rule.get("verbs"), f"{f}: {name(d)} has a rule without verbs, which the API server refuses")
        check("*" not in rule.get("verbs", []), f"{f}: {name(d)} gives every verb")
        check("*" not in rule["resources"] or rule["apiGroups"] == ["constraints.gatekeeper.sh"], f"{f}: {name(d)} gives every resource, secrets among them")
        check(not {"pods/exec", "pods/attach", "pods/portforward", "nodes/proxy"} & set(rule["resources"]), f"{f}: {name(d)} opens a way into the pods")
        check("secrets" not in rule["resources"] or rule.get("resourceNames"), f"{f}: {name(d)} reads secrets without naming them")
for f, d in of("RoleBinding") + of("ClusterRoleBinding"):
    ref = d["roleRef"]
    check((ref["kind"], space(d) if ref["kind"] == "Role" else None, ref["name"]) in roles, f"{f}: {name(d)} names the role {ref['name']}, which does not exist")
    for s in d["subjects"]:
        check(s["kind"] != "ServiceAccount" or (s["namespace"], s["name"]) in accounts, f"{f}: {name(d)} names the account {s['name']}, which does not exist")

# ---- network
policies = of("NetworkPolicy") + [(f, {**o, "metadata": {**o["metadata"], "namespace": "every new project"}}) for f, d in of("Template") for o in d["objects"] if o["kind"] == "NetworkPolicy"]
for ns in spaces | {"every new project"}:
    mine = [d["spec"] for _, d in policies if space(d) == ns]
    check(any(p["podSelector"] == {} and sorted(p["policyTypes"]) == ["Egress", "Ingress"] and not p.get("ingress") and not p.get("egress") for p in mine), f"{ns} has no default deny")
for f, d in policies:
    for rule in d["spec"].get("egress", []):
        ports = {p["port"] for p in rule.get("ports", [])}
        check(ports, f"{f}: {name(d)} opens every port")
        for to in rule["to"]:
            if "openshift-dns" in json.dumps(to):
                check(ports == {5353}, f"{f}: {name(d)} allows DNS on {ports}, and the DNS pods listen on 5353")
            if "ipBlock" in to:
                check({"10.128.0.0/14", "172.30.0.0/16"} <= set(to["ipBlock"].get("except", [])), f"{f}: {name(d)} opens the inside of the cluster")
for f, d in of("EgressFirewall"):
    last = d["spec"]["egress"][-1]
    check(name(d) == "default", f"{f}: OVN-Kubernetes takes an egress firewall only under the name default")
    check(last == {"type": "Deny", "to": {"cidrSelector": "0.0.0.0/0"}}, f"{f}: the firewall of {space(d)} does not end with a deny")

# ---- admission
kinds = {d["spec"]["crd"]["spec"]["names"]["kind"]: d for _, d in of("ConstraintTemplate")}
for kind, d in kinds.items():
    check(name(d) == kind.lower(), f"the template {name(d)} has to be named {kind.lower()}")
    check(f"package {kind.lower()}\n" in d["spec"]["targets"][0]["rego"], f"the package of {name(d)} has another name")
for f, d in objects:
    if d["apiVersion"].startswith("constraints."):
        check(d["kind"] in kinds, f"{f}: no template defines {d['kind']}")
        check({"openshift-*", "kube-*"} <= set(d["spec"]["match"]["excludedNamespaces"]), f"{f}: {name(d)} also judges the platform")
        check(d["spec"]["enforcementAction"] == "dryrun", f"{f}: {name(d)} refuses from the first day")
        used = set(re.findall(r"input\.parameters\.(\w+)", kinds[d["kind"]]["spec"]["targets"][0]["rego"])) if d["kind"] in kinds else set()
        check(used == set(d["spec"].get("parameters", {})), f"{f}: the parameters of {name(d)} are not those its template reads")

# ---- the example meets the rules it is an example of
deployment = next(d for _, d in of("Deployment"))["spec"]["template"]
pod, box = deployment["spec"], deployment["spec"]["containers"][0]
check(pod["securityContext"]["runAsNonRoot"] and pod["securityContext"]["seccompProfile"]["type"] == "RuntimeDefault" and not box["securityContext"]["allowPrivilegeEscalation"]
      and box["securityContext"]["capabilities"] == {"drop": ["ALL"]} and box["securityContext"]["readOnlyRootFilesystem"], "the payment service is not restricted")
check(deployment["metadata"]["annotations"]["openshift.io/required-scc"] in {name(d) for _, d in of("SecurityContextConstraints")}, "the payment service asks for an SCC that is not here")
check({m["name"] for m in box["volumeMounts"]} <= {v["name"] for v in pod["volumes"]}, "the payment service mounts a volume it does not have")
check("@sha256:" in box["image"], "the image of the payment service has no digest")

# ---- pipeline
tasks = {name(d): d["spec"] for _, d in of("Task")}
for _, p in of("Pipeline"):
    for t in p["spec"]["tasks"]:
        task = tasks.get(t["taskRef"]["name"], {})
        check({x["name"] for x in task.get("params", [])} == {x["name"] for x in t["params"]}, f"the step {t['name']} does not give its task the parameters it takes")
        check({x["name"] for x in task.get("workspaces", [])} == {x["name"] for x in t["workspaces"]}, f"the step {t['name']} does not give its task the workspaces it takes")

# ---- nodes
with tempfile.TemporaryDirectory() as tmp:
    subprocess.run(["bash", ROOT / "hardening/node-hardening.sh", tmp], check=True, stdout=subprocess.DEVNULL)
    built = sorted(pathlib.Path(tmp).glob("*.yaml"))
    check(len(built) == 6, f"{len(built)} node configs were written and not six")
    for b in built:
        d = yaml.safe_load(b.read_text())
        source = {"sysctl": "sysctl.conf", "audit": "audit.rules", "chrony": "chrony.conf"}[name(d).split("-")[-1]]
        text = base64.b64decode(d["spec"]["config"]["storage"]["files"][0]["contents"]["source"].split("base64,")[1]).decode()
        check(text == (ROOT / "hardening/node" / source).read_text(), f"{b.name} does not carry {source}")
sysctl = [l.split("=")[0].strip() for l in (ROOT / "hardening/node/sysctl.conf").read_text().splitlines() if l and l[0] != "#"]
check(not {"net.ipv4.ip_forward", "net.ipv6.conf.all.forwarding"} & set(sysctl), "forwarding is touched, and pods need it")
for s in sysctl:  # a misspelt setting is dropped in silence, so ask the kernel of this machine, where it knows the family
    here = pathlib.Path("/proc/sys", *s.split("."))
    check(here.exists() or not here.parent.is_dir(), f"the kernel has no setting {s}")

# ---- papers
text = {p: (ROOT / p).read_text() for p in ("README.md", "docs/deployment-guide.md", "docs/architecture-overview.md", "docs/threat-model.md", "pci-dss/requirement-mapping.md", "disaster-recovery/dr-runbook.md", "gui/index.html", "scripts/cluster-bootstrap.sh")}
for p, t in text.items():
    for path in set(re.findall(r"\b(?:policies|pci-dss|rbac|hardening|network|monitoring|ci-cd|disaster-recovery|docs|scripts)/[\w./-]+\.(?:yaml|md|sh|svg|conf|rules)\b", t)):
        check((ROOT / path).exists(), f"{p} names {path}, which is not here")
for f in files:
    check(f in text["README.md"], f"the README does not mention {f}")
rows = [[c.strip() for c in l.strip("|\n").split("|")] for l in text["pci-dss/requirement-mapping.md"].splitlines() if re.match(r"\| \d", l)]
page = json.loads(re.search(r'<script type="application/json" id="rows">(.*?)</script>', text["gui/index.html"], re.S).group(1))
plain = lambda s: s.replace("`", "")
check([[plain(c) for c in r] for r in rows] == [[plain(c) for c in r] for r in page], "the page and pci-dss/requirement-mapping.md do not say the same")
html.parser.HTMLParser().feed(text["gui/index.html"])

# ---- the table of connections says what the policies say
who = {"Browser": ["browser"], "Router": ["router"], "router": ["router"], "web": ["web"], "payment-service": ["payment-service"], "Both": ["web", "payment-service"],
       "the card processor": ["processor"], "Vault": ["vault"], "the database": ["database"], "the DNS of the cluster": ["dns"]}
told = {(a, b, int(port)) for pair, port in re.findall(r"^\| \d \| (.+?) \| (\d+) \|", text["docs/architecture-overview.md"], re.M) for left, right in [plain(pair).split(" to ")] for a in who[left] for b in who[right]}
real = set(flows.connections())
paid = {c for c in real if c[0] not in ("builds", "neighbour")}
check(told == paid, f"docs/architecture-overview.md and the policies differ on {told ^ paid}")
check({c for c in real if c[0] == "neighbour"} == {("neighbour", "dns", 5353)}, "a pod beside web may do more than ask for a name")
check(not flows.half_open(), f"one end allows what the other does not: {flows.half_open()}")
check(not {(a, b) for a, b, _ in real if "builds" in (a, b)} & {(a, b) for a in ("builds", "web", "payment-service") for b in ("builds", "web", "payment-service")}, "the builds are connected with the application or the CDE")
check(flows.ask("payment-service", "elsewhere", 443)[1] == [("leaving pci-cde", ["payment-to-outside"]), ("the egress firewall of pci-cde", [])], "the CDE reaches an address that nobody named")

# ---- scripts, against the stand-in
for s in sorted((ROOT / "scripts").glob("*.sh")) + [ROOT / "hardening/node-hardening.sh"]:
    check(subprocess.run(["bash", "-n", s]).returncode == 0, f"{s.name} does not parse")


def run(script, state, *more, answer=""):
    env = {**os.environ, "CLUSTER": state, "PATH": f"{ROOT / 'tests'}:{os.environ['PATH']}"}
    r = subprocess.run([ROOT / "scripts" / script, *more], env=env, input=answer, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


code, out = run("compliance-check.sh", "applied")
check(code == 0 and "FAIL" not in out.replace("0 fail", "") and "0 unknown" in out, "the check does not pass on a cluster that has the blueprint:\n" + out)
code, out = run("compliance-check.sh", "new")
check(code == 1 and "13 fail" in out, "the check does not see what a new cluster lacks:\n" + out)
code, out = run("compliance-check.sh", "denied")
check(code == 1 and "0 pass, 0 fail" in out, "the check says something about a cluster it cannot read:\n" + out)
code, out = run("security-audit.sh", "new")
check("shop/web-1  anyuid" in out and "for builder" in out and "shop.bank.example" in out, "the audit misses something:\n" + out)
code, out = run("cluster-bootstrap.sh", "applied")
check(code == 0 and out.count("(server dry run)") > 30, "without an option the bootstrap does more than ask:\n" + out)
code, out = run("cluster-bootstrap.sh", "applied", "--apply", answer="another cluster\n")
check(code == 1 and "nothing was changed" in out and "configured" not in out, "the bootstrap applies without the right answer:\n" + out)

print(f"{done} checks, {len(bad)} wrong")
for b in bad:
    print("  " + b)
sys.exit(bool(bad))
