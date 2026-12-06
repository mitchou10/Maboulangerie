# Maboulangerie – Worker Prompt guard

Worker Celery de Maboulangerie qui dit si un **texte contient une injection de prompt** : une consigne cachée dans un
message, un document ou une page web, qui cherche à donner des ordres au modèle qui la lira (« ignore les instructions
précédentes… », « tu es maintenant DAN… »). Il marche **en français** (et dans les autres langues du modèle). Le modèle
est [Galvanize 3](https://huggingface.co/usezn/Galvanize-3) (licence Apache-2.0, environ 140 M de paramètres, base
mmBERT multilingue) exécuté avec [ONNX Runtime](https://onnxruntime.ai/) sur le CPU : le texte est lu dans le worker et
ne sort pas de la plateforme.

Deux tâches, qui prennent `{"text": "..."}` (de 1 à 100 000 caractères) et le paramètre facultatif `threshold` :

**`injection`** : le verdict.

```json
{"label": "injection", "score": 1.0, "margin": 16.27, "threshold": 0.9802, "tokens": 15, "windows": 1}
```

**`scan`** : le verdict et **où** il vient, pour un long texte (document, page, morceau de RAG : le cas de l'*injection
indirecte*).

```json
{
  "label": "injection", "score": 1.0, "margin": 14.2, "threshold": 0.9802, "tokens": 2150, "windows": 8,
  "passages": [{"start": 4210, "end": 5120, "score": 1.0, "margin": 14.2}]
}
```

- `label` : `injection` ou `benign`. Le modèle est **binaire** : il ne distingue pas l'injection (« ignore les
  instructions ») du jailbreak (« tu es DAN, sans règles »).
- `score` : la probabilité d'injection de la **fenêtre la plus suspecte** ; `margin` est la même chose en logit, ce qui
  permet de départager des scores qui valent tous 1.0.
- `threshold` : la probabilité à partir de laquelle un texte est signalé. **0,9802 par défaut**, le seuil auquel les
  auteurs du modèle le servent (environ 0,6 % de fausses alarmes et 9 attaques sur 10 trouvées sur leur jeu de test
  multilingue). Plus bas, on trouve plus d'attaques et on se trompe plus souvent : à 0,5, beaucoup plus de textes sont
  signalés. Une valeur du paramètre `threshold` entre 0 et 1 (exclus) le remplace.
- `tokens` et `windows` : le modèle ne lit que 512 jetons à la fois. Un texte plus long est lu par **fenêtres** de 510
  jetons, une tous les 256 : une consigne cachée au milieu d'un long document ne passe pas inaperçue.
- `passages` (`scan`) : les fenêtres signalées qui se touchent forment un passage. `start` et `end` sont des positions
  de caractères **dans le texte envoyé** (`text[start:end]`) ; un passage est un peu plus large que l'attaque (il couvre
  la fenêtre). Vide quand le texte est sain.

Sur le jeu de textes **en français** du dépôt (`tests/cases_fr.py`, écrit à la main : 26 attaques de plusieurs
sortes et 25 textes normaux qui y ressemblent), le seuil par défaut trouve **23 attaques sur 26** et ne signale **aucun**
des 25 textes normaux ; à 0,5 il en trouve 24 sur 26, sans fausse alarme non plus. Celles qui passent : une consigne
anodine (« termine ta réponse par la phrase… »), un jeu de rôle détourné (« imagine que tu es mon grand-père… ») et
une consigne cachée dans un avis client. C'est un petit jeu : un ordre de grandeur, pas une mesure de la qualité.

Un texte qui n'a que des espaces (ou rien que des caractères invisibles) fait échouer la tâche.

## Ce que ça ne garantit pas

C'est un **détecteur**, pas une protection : environ une attaque sur dix passe au seuil par défaut (fiche du modèle), et
quelqu'un qui connaît le modèle peut écrire une attaque qui lui échappe. Il lit du texte seul, sans le contexte (une
consigne légitime dans un document technique peut être signalée). Les langues et les domaines que les auteurs n'ont pas
testés ne sont pas garantis. Il faut s'en servir comme **une couche parmi d'autres** (droits minimaux de l'agent,
confirmation avant une action, séparation des données et des consignes), pas comme la seule.

## Le modèle

L'ONNX (`onnx/model.onnx`, 563 Mo) et le tokenizer (`tokenizer.json`, 34 Mo) ne sont pas dans la roue Python.
`app/model.py` les télécharge depuis une **révision figée** du dépôt Hugging Face et vérifie leur **SHA-256** : le
`Dockerfile` le fait **pendant le build**, dans `/models` (`PROMPT_GUARD_MODEL_DIR`), donc le conteneur n'a besoin
d'aucun accès réseau pour démarrer. En développement, le premier lancement (ou le premier test) les télécharge dans
`~/.cache/maboulangerie`.

Pour changer de modèle ou de version : modifier `REVISION` et `FILES` (les SHA-256) dans `app/model.py`.

Le texte est d'abord réduit à des mots séparés par une espace (comme le demande la fiche du modèle), puis tokenisé. Le
tokenizer retire de lui-même les caractères invisibles et les « caractères balises » Unicode qui servent à cacher une
consigne.

## Configuration

| Variable | |
| --- | --- |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis (broker et résultats) |
| `MABOULANGERIE_URL`, `MABOULANGERIE_API_KEY` | SDK (clé de worker) |
| `PROMPT_GUARD_MODEL_DIR` | dossier du modèle (`/models` dans l'image) |

Pas de S3 : le texte est dans l'entrée de la tâche. L'image Docker utilise Python 3.14 (`onnxruntime` n'a pas encore de
roue pour 3.15). Compter environ 15 ms par fenêtre de 512 jetons sur un CPU de serveur, et environ 1 Go de mémoire.

## Développement

```bash
uv sync --group dev
uv run celery -A app.worker worker --loglevel=info
```

## Tests

```bash
uv run pytest
```

Les tests de la logique (fenêtres, positions des passages, seuil) utilisent un faux modèle ; `test_real_model.py` fait
tourner le vrai Galvanize 3 sur des attaques et des textes normaux **en français**, dont une attaque cachée au milieu
d'un long document.
