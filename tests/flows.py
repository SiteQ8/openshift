#!/usr/bin/env python3
"""Works out from the files which connections are open. No cluster is asked.

    python3 tests/flows.py                 every open connection, and the rule that opens it
    python3 tests/flows.py web database    may the first call the second, and what decides it

It reads policies/network-policies.yaml, network/egress-firewall.yaml, the route in
network/ingress-config.yaml and the labels of the namespaces, the way a cluster would: a
pod that a policy selects may do only what some policy names, both ends have to agree, and
what leaves the cluster has to pass the egress firewall as well. Answers to a call that was
allowed come back by themselves. It needs PyYAML.
"""
import ipaddress, pathlib, sys, yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = ("policies/network-policies.yaml", "network/egress-firewall.yaml", "network/ingress-config.yaml", "policies/pod-security.yaml", "pci-dss/cde-namespace.yaml")
objects = [d for f in FILES for d in yaml.safe_load_all((ROOT / f).read_text()) if d]
LABELS = {d["metadata"]["name"]: d["metadata"].get("labels", {}) for d in objects if d["kind"] == "Namespace"}
LABELS["openshift-ingress"] = {"policy-group.network.openshift.io/ingress": ""}  # set by the platform
for ns in ("openshift-dns", "openshift-image-registry"):
    LABELS[ns] = {}
for ns in LABELS:
    LABELS[ns] = {"kubernetes.io/metadata.name": ns, **LABELS[ns]}

# who is there: a pod in a namespace, or somebody outside, by address and perhaps by name
WHO = {
    "browser": {"ip": "198.51.100.20"},
    "router": {"space": "openshift-ingress", "labels": {}},
    "web": {"space": "app-production", "labels": {"app": "web"}},
    "neighbour": {"space": "app-production", "labels": {"app": "neighbour"}},  # a pod beside web that no policy names
    "payment-service": {"space": "pci-cde", "labels": {"app": "payment-service"}},
    "processor": {"ip": "198.51.100.7", "dns": "api.processor.example"},
    "vault": {"ip": "198.51.100.8", "dns": "vault.bank.example"},
    "database": {"ip": "192.0.2.10"},
    "elsewhere": {"ip": "203.0.113.9"},
    "dns": {"space": "openshift-dns", "labels": {}},
    "builds": {"space": "ci-cd", "labels": {}},
    "registry": {"space": "openshift-image-registry", "labels": {}},
}
RULED = {d["metadata"]["namespace"] for d in objects if d["kind"] == "NetworkPolicy"}


def fits(selector, labels):
    assert set(selector) <= {"matchLabels"}, "only matchLabels is read here"
    return all(labels.get(k) == v for k, v in selector.get("matchLabels", {}).items())


def is_peer(peer, who, home):
    """Is this the other end that an item of from: or to: means?"""
    if "ipBlock" in peer:
        if "ip" not in who:  # the address of a pod or a service, from the ranges of a default installation
            return not {"10.128.0.0/14", "172.30.0.0/16"} <= set(peer["ipBlock"].get("except", []))
        inside = lambda net: ipaddress.ip_address(who["ip"]) in ipaddress.ip_network(net)
        return inside(peer["ipBlock"]["cidr"]) and not any(inside(x) for x in peer["ipBlock"].get("except", []))
    if "ip" in who:
        return False
    there = fits(peer["namespaceSelector"], LABELS[who["space"]]) if "namespaceSelector" in peer else who["space"] == home
    return there and fits(peer.get("podSelector", {}), who["labels"])


def side(way, me, other, port):
    """What the policies of one end say: None when none rules it, else those that open it."""
    if "ip" in me or me["space"] not in RULED:
        return None
    mine = [d for d in objects if d["kind"] == "NetworkPolicy" and d["metadata"]["namespace"] == me["space"] and way in d["spec"]["policyTypes"] and fits(d["spec"]["podSelector"], me["labels"])]
    key, list_ = ("to", "egress") if way == "Egress" else ("from", "ingress")
    opened = [d["metadata"]["name"] for d in mine for rule in d["spec"].get(list_, [])
              if (not rule.get(key) or any(is_peer(p, other, me["space"]) for p in rule[key])) and (not rule.get("ports") or any(p["port"] == port and p.get("protocol", "TCP") == "TCP" for p in rule["ports"]))]
    return opened if mine else None


def firewall(space, who, port):
    """The first rule of the egress firewall that fits. None where the namespace has none."""
    for d in objects:
        if d["kind"] == "EgressFirewall" and d["metadata"]["namespace"] == space:
            for rule in d["spec"]["egress"]:
                to = rule["to"]
                hit = to["dnsName"] == who.get("dns") if "dnsName" in to else ipaddress.ip_address(who["ip"]) in ipaddress.ip_network(to["cidrSelector"])
                if hit and (not rule.get("ports") or any(p["port"] == port for p in rule["ports"])):
                    return rule["type"] == "Allow", to.get("dnsName") or to["cidrSelector"]
            return True, "no rule"
    return None


def ask(a, b, port):
    """(open or stopped or None when these files do not decide it, what each door said)"""
    me, other = WHO[a], WHO[b]
    if (a, b) == ("browser", "router"):  # port 80 of the router only sends the browser on to 443
        route = [d for d in objects if d["kind"] == "Route"]
        return bool(route) and port == 443, [("the route", [d["metadata"]["name"] for d in route] if port == 443 else [])]
    out, into = side("Egress", me, other, port), side("Ingress", other, me, port)
    said = ([(f"leaving {me['space']}", out)] if out is not None else []) + ([(f"entering {other['space']}", into)] if into is not None else [])
    wall = firewall(me["space"], other, port) if "space" in me and "ip" in other else None
    if wall:
        said.append((f"the egress firewall of {me['space']}", [wall[1]] if wall[0] else []))
    return (all(names for _, names in said) if said else None), said


PORTS = sorted({p["port"] for d in objects if d["kind"] in ("NetworkPolicy", "EgressFirewall") for rule in d["spec"].get("egress", []) + d["spec"].get("ingress", []) for p in rule.get("ports", [])} | {22, 80})


def connections():
    """Every open connection: (from, to, port) and the rules that open it."""
    return {(a, b, port): said for a in WHO for b in WHO if a != b for port in PORTS for is_open, said in [ask(a, b, port)] if is_open}


def half_open():
    """Calls that one end allows and the other does not: half of a rule is missing, or one says too much."""
    ends = [n for n, w in WHO.items() if w.get("space") in RULED]
    return [(a, b, port) for a in ends for b in ends if a != b for port in PORTS if bool(side("Egress", WHO[a], WHO[b], port)) != bool(side("Ingress", WHO[b], WHO[a], port))]


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print("Read from the files, no cluster was asked. Open are:\n")
        found = connections()
        for (a, b, port), said in found.items():
            if "ip" in WHO[b] and (a, "elsewhere", port) in found:  # any address will do, so one line says it
                if b != "elsewhere":
                    continue
                b = "any address"
            print(f"  {a:<16} {b:<16} {port:<5} {', '.join(dict.fromkeys(n for _, names in said for n in names))}")
        print("\nEverything else is stopped. Give two names to see by what: python3 tests/flows.py web database")
        sys.exit()
    if len(sys.argv) != 3 or not set(sys.argv[1:]) <= set(WHO):
        sys.exit("Give two of these names: " + ", ".join(WHO))
    a, b = sys.argv[1:]
    ports = [p for x, y, p in connections() if (x, y) == (a, b)]
    is_open, said = ask(a, b, ports[0] if ports else 443)
    print(f"{a} to {b}: " + (f"open on {', '.join(map(str, ports))}" if is_open else "stopped on every port" if is_open is False else "these files do not decide it"))
    for door, names in said:
        print(f"  {door + ':':<44} {', '.join(names) if names else 'no rule opens it'}")
