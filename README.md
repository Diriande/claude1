# jira_report

Outil en ligne de commande qui se connecte à Jira Cloud pour générer un
Gantt (dépendances entre tâches) et un burnup (points cumulés) de suivi de
sprint/PI, exportés en PNG haute résolution (import direct dans PowerPoint).

## Installation

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Pour lancer les tests : `pip install -r requirements-dev.txt && pytest`.

## Configuration

Copier `.env.example` en `.env` et renseigner :

```
JIRA_BASE_URL=https://your-domain.atlassian.net
JIRA_EMAIL=you@example.com
JIRA_API_TOKEN=your-api-token
```

Le token API se crée sur
https://id.atlassian.com/manage-profile/security/api-tokens.
Ces variables peuvent aussi être de vraies variables d'environnement (qui
priment sur le `.env`).

## Test manuel minimal recommandé (à faire en premier)

**Ne lance pas tout de suite le pipeline complet.** Commence par ceci, qui
n'appelle que 3 endpoints en lecture et ne modifie rien :

```bash
python jira_report.py --check-auth
```

Cette commande valide, dans l'ordre :
1. l'authentification (`GET /rest/api/3/myself`) ;
2. la découverte du champ points - elle doit afficher le nom et l'id du
   champ trouvé (ex. `Points field: 'Estimation' (customfield_10016)`) ;
3. la découverte du type de lien "Blocks".

Si le champ trouvé n'est pas le bon, relance avec
`--points-field-name "Nom exact du champ"` (le message d'erreur, le cas
échéant, liste tous les noms de champs disponibles sur ton instance pour
t'aider à trouver le bon).

Une fois `--check-auth` OK, tu peux lancer un rapport réel sur un seul
sprint avant de viser plusieurs sprints/PI :

```bash
python jira_report.py --sprints 42 --output ./out/
```

Puis le cas d'usage complet :

```bash
python jira_report.py --board-id 42 --sprints 3,4 --output ./out/
```

## Mode sans réseau (`--mock`)

Pour vérifier l'installation et voir un exemple de Gantt/burnup sans
credentials ni accès réseau :

```bash
python jira_report.py --mock --output ./out/
```

## Options CLI

| Option | Description |
|---|---|
| `--board-id` | Id du board Agile |
| `--sprints` | Ids de sprints séparés par des virgules (défaut : sprints actifs+futurs du board) |
| `--jql` | Filtre JQL additionnel, appliqué au sein du/des sprint(s) sélectionné(s) |
| `--output` | Dossier de sortie des PNG (défaut `./out/`) |
| `--dpi` | Résolution d'export (minimum et défaut 200) |
| `--points-field-name` | Force le nom exact du champ points (sinon découverte auto : "Estimation" puis repli sur *story point*) |
| `--block-link-type-name` | Force le nom exact du type de lien de dépendance (sinon découverte auto : "Blocks") |
| `--status-map` | JSON `{"Statut": 0.5, ...}` qui remplace la table de progression par défaut |
| `--check-auth` | Valide uniquement la connexion et la découverte de champs |
| `--mock` | Utilise un jeu de données synthétique, aucun appel réseau |

## Architecture

- `jira_report/api_client.py` - appels HTTP purs (un par endpoint), renvoie
  le JSON désérialisé tel quel. Aucune logique métier.
- `jira_report/parsing.py`, `fields.py`, `links.py` - fonctions pures qui
  prennent en entrée du JSON déjà désérialisé et renvoient les objets du
  modèle de données ; testables sans réseau (voir `tests/fixtures/*.json`).
- `jira_report/scheduling.py` - tri topologique (`graphlib.TopologicalSorter`)
  + regroupement par sprint pour l'ordre du Gantt.
- `jira_report/charts.py` - rendu matplotlib (Gantt + burnup), export PNG.
- `jira_report/mock.py` - jeu de données synthétique pour `--mock`.
- `jira_report/cli.py` - orchestration et argparse.

## Hypothèses à valider sur ta vraie instance (aucun accès réseau pendant le dev)

Ce code a été écrit strictement à partir de la documentation officielle
Jira Cloud REST API v3 / Agile API 1.0 (structures connues et stables),
sans jamais appeler une vraie instance. Les points suivants sont les plus
susceptibles de varier et sont conçus pour échouer avec un message explicite
plutôt qu'un `KeyError` brut si l'hypothèse est fausse :

- **Champ points** : découverte dynamique via `GET /rest/api/3/field`,
  jamais de `customfield_XXXXX` en dur. Si le nom "Estimation" ou
  "*story point*" ne correspond pas, utilise `--points-field-name`.
- **Type de lien "Blocks"** : découvert via `GET /rest/api/3/issueLinkType`,
  jamais en dur. Si aucun type ne s'appelle "Blocks" ni ne contient "block"
  dans ses libellés inward/outward, utilise `--block-link-type-name`.
- **Forme de `issuelinks`** : ce code suppose la forme documentée
  (`type.name`, `inwardIssue.key`, `outwardIssue.key`). Si ton instance
  renvoie autre chose, `extract_depends_on` ne lèvera pas d'erreur bruyante
  mais renverra silencieusement une liste vide pour les clés absentes - à
  vérifier en pratique avec `--check-auth` puis un petit `--sprints` isolé.
- **Statuts** : la table par défaut (`jira_report/models.py:DEFAULT_STATUS_PROGRESS`)
  couvre des noms de statut anglais courants ("To Do", "In Progress", "Done",
  etc.). Un statut inconnu lève une erreur explicite listant les statuts
  connus - complète-la via `--status-map` plutôt que de modifier le code.
- **Gantt** : chaque tâche est positionnée sur les dates de *son sprint*
  (Jira Cloud n'expose pas nativement de date de début/fin par ticket). Les
  tâches d'un même sprint peuvent donc se chevaucher dans le temps - c'est
  voulu (voir la limite rencontrée avec Excel/openpyxl).
- **Burnup "prévu"** : Jira ne distinguant pas nativement le périmètre
  "initialement engagé" du périmètre actuel via les endpoints basiques
  utilisés ici, la ligne "prévu" est une droite idéale (0 → périmètre total
  final) calculée seulement à partir de 2 sprints ou plus ; sinon elle est
  omise plutôt que dessinée de façon trompeuse.

## Tests

```bash
pytest -q
```

Les tests utilisent des fixtures JSON statiques dans `tests/fixtures/`,
construites à partir des formes de réponse documentées par Atlassian
(`field_list.json`, `issue_link_types.json`, `sprint.json`,
`board_sprints.json`, `sprint_issues.json`, `issue_full.json`). Aucun test
n'effectue d'appel réseau réel.
