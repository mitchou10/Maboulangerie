# Values du chart

`common-values.yaml` porte les valeurs **communes à tous les environnements** déployés. Il se **superpose** aux values du chart
(`../values.yaml`) et est lui-même surchargé par les values **propres à chaque environnement** (hôtes, domaines, URL publiques,
ressources), qui ne sont pas dans ce dépôt : elles vivent côté Argo CD.

```bash
helm template maboulangerie ./maboulangerie \
  -f maboulangerie/values/common-values.yaml \
  -f <values de l'environnement>.yaml
```

Les noms de Services supposent une release nommée `maboulangerie`.

## Secrets

Aucun secret n'est écrit ici. `common-values.yaml` charge deux Secrets Kubernetes **que la plateforme crée** (Vault Secrets
Operator, External Secrets, scellés…) et qui doivent exister avant l'install, y compris pour le job de migration :

| Secret | Contenu | Chargé par |
|---|---|---|
| `maboulangerie-backend-secrets` | `DATABASE_URL`, `ENCRYPTION_KEYS`, `EMAIL_INDEX_KEY`, `KEYCLOAK_CLIENT_SECRET` | backend, job de migration |
| `maboulangerie-worker-secrets` | `MABOULANGERIE_API_KEY` (clé de worker `mbk_…`) | worker OCR |

## Les surcharges

À ajouter **après** `common-values.yaml`, dans cet ordre :

| Fichier | Sert à |
|---|---|
| `openshift-values.yaml` | SCC `restricted-v2` : la plateforme attribue l'UID/GID, le chart retire les valeurs fixes (`global.openshift.enabled`, et Redis) |
| `openshift-light-values.yaml` | Petit namespace : un réplica partout, ressources au plus juste |
| `openshift-ingress-values.yaml` | Un Ingress par composant (OpenShift le convertit en Route) ; **hôtes fictifs**, à surcharger |

```bash
helm template maboulangerie ./maboulangerie \
  -f maboulangerie/values/common-values.yaml \
  -f maboulangerie/values/openshift-values.yaml \
  -f maboulangerie/values/openshift-light-values.yaml \
  -f maboulangerie/values/openshift-ingress-values.yaml
```

Avant un déploiement OpenShift, vérifier que les images tournent sous un UID arbitraire (chemins inscriptibles appartenant au
groupe 0) : le chart ne peut pas le garantir.
