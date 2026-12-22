# Bringing it back

Two backups, for two different losses. etcd holds every object of the cluster and none of
the data in its volumes. Velero holds the objects and the volumes of the namespaces you
name. Practise both, on another cluster, and write down how long it took: that number is
your recovery time, whatever the plan says.

## Saving etcd

On one node of the control plane, before every change of the cluster and every day:

```bash
oc debug --as-root node/<control-plane-node>
chroot /host
/usr/local/bin/cluster-backup.sh /home/core/assets/backup
```

It writes two files. Copy both off the node, to two different places:

| File | What it is |
| --- | --- |
| `snapshot_<time>.db` | etcd |
| `static_kuberesources_<time>.tar.gz` | The static pods, and with them **the keys that open the snapshot** when etcd is encrypted |

Do not take the first backup within a day of the installation. The certificates are renewed
in that time, and the backup would hold the old ones.

## Restoring etcd

This takes the whole cluster back in time. It is for a control plane that is lost, or for a
change that nothing else undoes. For one namespace use Velero.

- The backup has to come from the same version of OpenShift, down to the last number
- The pods keep running while etcd goes back, so what was created since is still there and
  unknown to the cluster
- Follow the chapter "Restoring to a previous cluster state" of the documentation for your
  version, step by step. The script is `/usr/local/bin/cluster-restore.sh`, and its steps
  have changed between versions

Then look at what came back:

```bash
oc get nodes
oc get clusteroperators
scripts/compliance-check.sh
```

## Restoring a namespace

The schedules are in `disaster-recovery/velero-config.yaml`: the CDE every four hours, kept
for 90 days, and the applications every night, kept for 30.

```bash
oc get backups.velero.io -n openshift-adp
```

```yaml
apiVersion: velero.io/v1
kind: Restore
metadata:
  name: cde-restore
  namespace: openshift-adp
spec:
  backupName: cde-20270101040000
  includedNamespaces: [pci-cde]
```

Velero does not overwrite an object that exists. Restore into a namespace that is gone, or
under another name with `namespaceMapping`, and compare before you move the traffic.

## When it was an attack

A backup may hold what the attacker left. Before you restore:

1. Keep the evidence: the audit log, a copy of the volumes, the nodes that were touched.
2. Find the first sign, and take a backup from before it.
3. Change every password and key that was in the cluster. They are in the backup as well.
4. Tell those who have to be told. The card brands, your acquirer and the regulator each
   have a time limit, so find out what they are before you need them.
