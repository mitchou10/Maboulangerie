# Worker spreadsheet

Worker [Celery](https://docs.celeryq.dev) (Python/uv) qui travaille sur des **fichiers tabulaires** (csv, xlsx, xls,
ods) stockés sur S3, avec trois tâches : `profile`, `query` et `chart`. Service `Spreadsheet`, queue Celery
`spreadsheet`. Le code de lecture, de profil, de requête et de rendu vient de l'`analysis-worker` de
spreadsheet-analyser, sans base de données ni contrôle d'accès : le worker fait confiance aux clés S3 qu'il reçoit,
comme les autres workers.

## Les tâches

### `profile`

Lit un fichier et prépare ce que lisent les deux autres tâches.

- Entrée : `{"s3_key": "data/ventes.xlsx"}`.
- Sortie : `{"s3_key", "file", "truncated", "sheets", "warnings"}`. `s3_key` est le `profile.json`, rangé à côté du
  fichier : `data/tables/ventes.xlsx/profile.json`. Il contient, par feuille et par colonne, le type, les statistiques,
  les valeurs les plus fréquentes et un aperçu. À côté, une copie Parquet typée de chaque feuille
  (`data/tables/ventes.xlsx/0.parquet`, `1.parquet`…). `sheets` donne les feuilles et leurs colonnes telles que le SQL
  les voit (`name`, `sql_type`).
- Le fichier est lu en flux, dans une mémoire bornée. Les cellules en erreur (`#N/A`) deviennent `NULL`. Une colonne
  garde son type natif seulement si toutes ses valeurs l'ont, sinon elle est du texte : aucune valeur n'est perdue par
  une conversion.
- Le `profile.json` est écrit en dernier : un profil qui existe a toujours ses tables.

### `query`

Une requête SQL sur des fichiers déjà profilés.

- Entrée : `{"tables": [{"s3_key": "<profile.json>"}], "sql": "..."}`. Les fichiers sont nommés `f1`, `f2`… dans
  l'ordre donné : un schéma par fichier, une table par feuille.
  `SELECT * FROM f1."Ventes" v JOIN f2."Clients" c ON c.id = v.client_id`.
- Paramètre : `max_rows` (200 par défaut, 5000 au plus).
- Sortie : `{"columns": [{"name", "type"}], "rows", "truncated", "tables"}` (`tables` : ce qui peut être interrogé).
- **Le SQL n'est pas de confiance** : une seule instruction, qui doit être un `SELECT` (`WITH` possible) ; DuckDB est
  verrouillé avant d'exécuter (aucun accès fichier ni réseau en dehors des Parquet de la requête, réglages figés) ;
  mémoire, threads, durée, taille du résultat et nombre de fichiers sont bornés.
- Une requête qui échoue (syntaxe, table inconnue, trop lourde…) fait échouer la tâche avec un message qui dit quoi
  changer, suivi de la liste des tables et de leurs colonnes.

### `chart`

Exécute une requête et dessine son résultat en PNG.

- Entrée : `{"tables", "sql", "spec", "s3_key"?}`. `spec` décrit le graphique, jamais du code :
  `type` (`bar`, `barh`, `line`, `area`, `pie`, `scatter`, `histogram`), `x`, `y` (une ou plusieurs colonnes
  numériques, jusqu'à 6), `color` (une colonne qui fait une série par valeur, avec un seul `y`), `title`, `x_label`,
  `y_label`, `stacked`, `sort` (`none`, `x`, `y_desc`, `y_asc`). Un histogramme n'a ni `y` ni `color`, un camembert
  exactement un `y`.
- `s3_key` : où ranger le PNG. Par défaut, un dossier `charts` à côté du fichier
  (`data/charts/<empreinte>.png`), nommé d'après la question : la même question donne la même clé.
- Paramètre : `max_points` (5000 par défaut) : lignes de la requête qui sont dessinées.
- Sortie : `{"s3_key", "width", "height", "truncated"}`. L'image fait toujours 900 × 540 px, quelles que soient les
  données (une figure petite, à haute résolution, pour que le texte reste lisible), palette adaptée au daltonisme.
- Un graphique qui ne peut pas être dessiné tel que demandé (un camembert avec des valeurs négatives, un nuage de
  points sur un axe non numérique, trop de catégories…) échoue avec un message qui dit quoi changer, et les colonnes
  du résultat.

## Configuration

| Variable | Rôle |
|---|---|
| `S3_BUCKET` (obligatoire), `S3_ENDPOINT_URL` | Le S3 qui contient les fichiers (RustFS, MinIO…) |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION` | Identifiants S3 |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis |
| `MABOULANGERIE_URL`, `MABOULANGERIE_API_KEY` | Backend et clé de worker (`mbk_…`) ; sans eux le worker tourne seul |
| `ANALYSIS_MAX_FILE_BYTES` | Taille maximale d'un fichier (200 Mo) |
| `ANALYSIS_MAX_UNCOMPRESSED_BYTES` | Taille maximale d'un xlsx/ods décompressé (2 Go, contre les « zip bombs ») |
| `ANALYSIS_MAX_SHEETS`, `ANALYSIS_MAX_ROWS_PER_SHEET`, `ANALYSIS_MAX_COLUMNS` | 100 feuilles, 1 000 000 lignes, 500 colonnes (au-delà : ignorées et signalées `truncated`) |
| `QUERY_MAX_ROWS`, `QUERY_MAX_RESULT_CHARS` | Lignes (200) et taille (200 000 caractères) d'un résultat |
| `QUERY_TIMEOUT_SECONDS`, `QUERY_MEMORY_LIMIT`, `QUERY_THREADS` | 30 s, 512MB (DuckDB écrit sur disque au-delà), 2 |
| `QUERY_MAX_TABLE_BYTES`, `QUERY_MAX_FILES` | Parquet lus par une requête (500 Mo) et fichiers joints (10) |
| `CHART_MAX_POINTS`, `CHART_MAX_CATEGORIES` | Lignes dessinées (5000) et catégories d'un graphique en barres (40) |

## Développement

```bash
cd worker/spreadsheet
uv sync --group dev
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

Les tests utilisent un faux S3 (un dictionnaire). L'image se construit depuis la racine du dépôt, car le worker dépend
de `sdk/` :

```bash
docker build -f worker/spreadsheet/Dockerfile -t worker-spreadsheet .
```
