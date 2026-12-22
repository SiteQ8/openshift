# What it defends against

For the payment example in [architecture-overview.md](architecture-overview.md): what an
attacker would try, what stands in the way, and what is still open. The last column is the
one to discuss.

| What an attacker tries | What stands in the way | What is still open |
| --- | --- | --- |
| Breaks into `web` through a fault in it, then turns to the card data | One port to `payment-service`, no token for the API, no way out of the cluster | What `payment-service` answers to a request that looks right |
| Starts a shell or a tool in `payment-service` | A filesystem that cannot be written, no root, Falco reports the program | A payload that stays inside the running process |
| Sends card data out | Three destinations by name, an alert on the volume | The three destinations themselves, and names that share an address with others |
| Escapes to the node | The SCC, seccomp, SELinux, and nodes that carry nothing but the CDE | A fault in the kernel. Upgrade the cluster |
| Plants something in an image | The scan, the list of contents, the signature, one registry | A fault put in by somebody who may sign |
| Changes a rule in the cluster | Argo CD puts it back, the audit log has the name | Whoever can write to the Git repository |
| Uses a stolen session | A second factor, fifteen idle minutes, eight hours at most | The fifteen minutes |
| An administrator who means harm | The audit log leaves the cluster while it is written | Much. An administrator can read every secret and every pod, so keep the group small and review it |
| Reads the backup in place of the cluster | The bucket has readers of its own | Velero writes secrets as they are. The encryption of etcd does not cover them |
| Takes the etcd backup | etcd is encrypted | The file with the static pods holds the key. Keep it apart from the snapshot |

## Not looked at

Floods of traffic, the cloud or the hardware below the cluster, the identity provider, and
the payment application itself.
