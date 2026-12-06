# Maboulangerie – Worker Classify

Worker Celery de Maboulangerie qui **classe un texte** parmi des classes que l'on donne **avec leur définition** : un
courrier (titre de séjour, permis, élections…), un signalement, un message. Il marche **en français** (et dans les 19
autres langues du modèle), sur des textes courts comme sur de longs textes. Le modèle est
[GLiClass `multilang-mini`](https://huggingface.co/knowledgator/gliclass-multilang-mini) (licence Apache-2.0, environ
288 M de paramètres, base mDeBERTa) exécuté avec PyTorch sur le CPU : le texte est lu dans le worker et ne sort pas de la
plateforme.

Une tâche, `classify` :

```json
{
  "input": {
    "text": "Mon titre de séjour expire dans deux mois et la préfecture ne me donne aucun rendez-vous.",
    "classes": [
      {"label": "titre_sejour", "description": "Demande, renouvellement ou problème de titre de séjour, de visa."},
      {"label": "permis_carte_grise", "description": "Permis de conduire, carte grise, immatriculation, amende."},
      {"label": "elections", "description": "Listes électorales, procuration de vote, scrutin."}
    ]
  },
  "params": {"multi_label": false, "threshold": 0.5}
}
```

```json
{
  "label": "titre_sejour",
  "labels": [{"label": "titre_sejour", "score": 0.9712}],
  "scores": [
    {"label": "titre_sejour", "score": 0.9712, "start": 0, "end": 88},
    {"label": "elections", "score": 0.0183, "start": 0, "end": 88},
    {"label": "permis_carte_grise", "score": 0.0105, "start": 0, "end": 88}
  ],
  "tokens": 20,
  "windows": 1
}
```

## L'entrée

- `text` : de 1 à 50 000 caractères.
- `classes` : de 1 à 25 classes. `label` est le nom (c'est ce que la tâche renvoie ; deux classes ne peuvent pas avoir le
  même nom, majuscules et espaces mis à part). `description` est la **définition** : ce qu'est la classe et ce qui la
  distingue des autres. Le modèle s'en sert pour décider. Sans elle, il ne dispose que du nom.

Le modèle n'a pas de champ « définition » : le worker écrit chaque classe `nom : définition` et la place devant le texte.
Une définition précise aide nettement (voir les mesures), mais **elle prend de la place** : le modèle lit 512 jetons à la
fois, classes comprises. Cinq classes avec une phrase de définition chacune en prennent environ 200 ; il faut qu'il reste
au moins 128 jetons pour le texte, sinon la tâche échoue en disant de raccourcir les définitions ou de donner moins de
classes.

## Les paramètres

| Paramètre | Défaut | |
| --- | --- | --- |
| `multi_label` | `false` | `false` : **une seule** classe, la meilleure, et les scores se partagent (leur somme fait 1). `true` : le texte peut avoir **plusieurs** classes, chacune notée pour elle-même (entre 0 et 1, indépendamment des autres). |
| `threshold` | `0.5` | Le score à partir duquel une classe est retenue (dans `labels`). Avec une seule classe possible, `label` est **nul** si la meilleure n'atteint pas ce score : le modèle ne sait pas, ce qui vaut mieux qu'une réponse fausse. Plus bas, on répond plus souvent et on se trompe plus souvent. |
| `top_k` | aucun | Garde au plus ce nombre de classes dans `labels`. |
| `prompt` | aucun | Une consigne qui dit au modèle ce qu'on classe (« Classe ce courrier reçu par une préfecture. »), jusqu'à 500 caractères. Elle prend de la place elle aussi. |

## La sortie

- `label` : la meilleure classe, ou `null` si aucune n'atteint le seuil.
- `labels` : les classes retenues (au seuil), la mieux notée d'abord. Une seule en mode `multi_label: false`.
- `scores` : **toutes** les classes, la mieux notée d'abord, chacune avec `start` et `end` : l'endroit du texte
  (`text[start:end]`) où elle convient le mieux, c'est-à-dire la fenêtre où elle a eu son meilleur score. Pour un long
  texte, c'est la **preuve** : le passage qui a fait choisir la classe. Pour un texte court, c'est tout le texte.
- `tokens` et `windows` : la taille du texte en jetons, et en combien de fenêtres il a été lu.

## Les longs textes

Le modèle lit 512 jetons à la fois. Un texte plus long est lu par **fenêtres** qui se recouvrent d'un quart, chacune avec
les classes devant elle, et la taille d'une fenêtre est 512 jetons
moins ce que prennent les classes. Pour chaque classe on garde la fenêtre où le modèle la trouve **le mieux**,
sur son jugement brut, avant de calculer les scores : dans une fenêtre où aucune classe ne convient, les parts d'un
softmax se partagent quand même 1 et une classe en prend beaucoup pour rien, ce qui l'emporterait sur une classe qui
convient bien ailleurs. La tâche rend compte de sa progression, fenêtre par fenêtre.

Les mesures qui ont mené à ce choix (mêmes 9 textes noyés dans environ 1 500 jetons de texte sans rapport) : tronquer à
1024 jetons ne retrouve la classe que si elle est au début (5 sur 5 au début, 1 sur 5 au milieu, 1 sur 5 à la fin sur un
premier essai) ; lire tout d'un seul tenant, jusqu'à 4096 jetons, la retrouve partout mais en mesure plus lent (environ
57 secondes par document contre 33 avec les fenêtres, sur la même machine occupée : des mesures peu précises) et de plus
en plus lent avec la longueur. Le temps est proportionnel au nombre de fenêtres, et une fenêtre de 500 jetons coûte
**environ 4 secondes** sur un CPU ordinaire (mesuré sur une machine déjà chargée). Un texte de 50 000 caractères (environ
12 000 jetons) fait **environ 50 fenêtres, donc 3 à 4 minutes** ; la tâche rend compte de sa progression pendant ce temps.

Il existe des GLiClass à long contexte (la série « modern », sur ModernBERT, jusqu'à 8k jetons), mais ils sont entraînés
pour l'anglais : sur le jeu français ci-dessous, `modern-base-v3.0` trouve 6 textes sur 15 avec les définitions et
`modern-large-v3.0` 9 sur 15, contre 14 à 15 pour `multilang-mini`.

## Ce que ça vaut

Mesuré sur un jeu **écrit à la main, en français** : 15 textes (courriers à une préfecture) et 5 classes avec leur
définition (titre de séjour, permis et carte grise, plainte, élections, secours et risques), sans entraînement :

| | Bonne classe |
| --- | --- |
| nom et définition de chaque classe | **15 sur 15** |
| nom seul | 13 sur 15 |
| mêmes textes noyés dans 1 500 jetons de texte sans rapport (début, milieu ou fin), avec définitions | 8 sur 9, et la preuve au bon endroit 8 fois sur 8 |

À titre de comparaison sur les 15 textes courts : GLiNER2 (déjà dans le dépôt) en trouve 11 avec les définitions,
`gliclass-x-base` 9. C'est un **petit jeu** : un ordre de grandeur, pas une mesure de la qualité. La fiche du modèle donne
0,37 de F1 pour le français sur massive et sib200, des jeux à beaucoup de classes proches : les vraies performances
dépendent de la finesse des classes et de la qualité des définitions.

Avec les définitions, les erreurs des textes longs avaient un score de 0,36 à 0,47 : sous le seuil, `label` est alors nul
plutôt qu'une réponse fausse. Sans définitions, deux erreurs sur les textes courts avaient 0,84 et 0,86 : les définitions
comptent aussi pour que le score veuille dire quelque chose.

## Ce que ça ne garantit pas

C'est un classifieur « zéro exemple » : il ne connaît pas vos classes, il les comprend d'après leur nom et leur définition.
Des classes qui se ressemblent (deux types de plainte proches), un vocabulaire très spécialisé ou un texte qui parle de
plusieurs sujets le trompent. Il lit du texte seul, sans le contexte. À ne pas utiliser pour une décision qui touche une
personne sans qu'un agent relise : c'est une aide au tri.

## Le modèle

Le modèle (`knowledgator/gliclass-multilang-mini`, environ 1 Go avec son tokenizer) vient du cache Hugging Face, à une
**révision figée** (`REVISION` dans `app/classify.py`) : le `Dockerfile` le télécharge **pendant le build** et l'essaie sur
une phrase, donc le conteneur n'a besoin d'aucun accès réseau pour démarrer (`HF_HUB_OFFLINE=1`). En développement, le
premier lancement (ou le premier test avec `RUN_MODEL_TESTS=1`) le télécharge dans `~/.cache/huggingface`.

Il n'existe pas d'export ONNX de ce modèle : il tourne avec PyTorch (la build CPU, sans les bibliothèques CUDA) et
l'image fait donc environ 3 Go. Pour changer de modèle : modifier `MODEL` et `REVISION`, et refaire le jeu de mesures
ci-dessus.

## Configuration

| Variable | |
| --- | --- |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis (broker et résultats) |
| `MABOULANGERIE_URL`, `MABOULANGERIE_API_KEY` | SDK (clé de worker) |

Pas de S3 : le texte est dans l'entrée de la tâche. L'image utilise Python 3.12 (la version testée en CI).

## Développement

```bash
uv sync
uv run pytest                      # tests unitaires (faux classifieur, sans le modèle)
RUN_MODEL_TESTS=1 uv run pytest    # + le vrai modèle (environ 1 Go, téléchargé la première fois)
uv run ruff check . && uv run ruff format --check .
docker compose --profile classify up -d --build   # depuis la racine du dépôt
```
