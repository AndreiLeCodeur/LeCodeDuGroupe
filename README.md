


# Gridworld starter

A small Python grid-world project built during class. The code contains skeletons
to complete and a supplied Pygame preview that works from the start.

## Get started

Fork this repository for your group, then clone your fork:

```sh
git clone https://github.com/YOUR-GROUP/YOUR-REPO.git
cd YOUR-REPO
```

Use Python 3.12 and [uv](https://docs.astral.sh/uv/getting-started/installation/).
Install the dependencies and open the preview:

```sh
uv sync --locked
uv run python -m gridworld.views.pygame_render
```

The preview displays a fixed map. Close it with Escape or the window close
button. The playable game is not implemented yet; unfinished methods raise
`NotImplementedError`.

When opening a pull request, select your group's fork as the base repository.

## Run the tests

`uv sync --locked` also installs pytest (development dependency). Run the
whole suite from the repository root:

```sh
uv run python -m pytest -q
```

The command exits with status 0 when every test passes and non-zero otherwise.
Tests need no window, keyboard or network.

Ruff performs static analysis before pytest. From the repository root, run:

```sh
uv run ruff check gridworld tests
```

Ruff reads Python source and can report undefined names, unused imports and
unused local variables even when the affected code is never executed. Tests
verify the game's behavior by running the code and its scenarios.

Shared fixtures live in [`tests/conftest.py`](tests/conftest.py) and are
created fresh for each test:

| Fixture | Provides |
| --- | --- |
| `level_data` | A small 5×3 level as a dict (same format as `levels/n0.json`). |
| `level` | A `Level` built from `level_data`. |
| `renderer` | A `RecordingRenderer` that stores every received state in `renderer.states`. |
| `make_game` | A function: `make_game(["d", "d"])` returns an `Engine` fed with those keys. |
| `game` | An `Engine` with no scripted keys, for calling `apply_action` directly. |

The test doubles are in [`tests/helpers.py`](tests/helpers.py).
`ScriptedInput` raises an `AssertionError` if the engine asks for more keys
than scripted, so a test fails instead of looping forever.

## Play in the browser

The supplied web renderer talks to the engine through a small HTTP API.
It needs Node.js 22 or later (check with `node --version`).

In a first terminal, from the repository root, start the Python API (port 8000):

```sh
uv run python -m gridworld.api_render --level levels/n0.json
```

In a second terminal, from the `web-renderer/` folder, start the renderer (port 8080):

```sh
npm start -- --api http://127.0.0.1:8000
```

Open http://127.0.0.1:8080/ and leave "API connection" empty: the renderer
forwards `/api` requests to Python.

`GET /api/state` only observes the game and never changes it, while
`POST /api/actions` asks the engine to play one action and returns the new state.

## Repository tour

| Path | What you will find |
| --- | --- |
| [`gridworld/models/`](gridworld/models/) | Skeletons for tiles, the level and the player. |
| [`gridworld/engine.py`](gridworld/engine.py) | Skeleton for game rules and the game loop. |
| [`gridworld/controllers/`](gridworld/controllers/) | Keyboard input sources and the controller that translates keys into actions. |
| [`gridworld/views/`](gridworld/views/) | Terminal rendering skeleton and supplied Pygame view. |
| [`gridworld/contracts.py`](gridworld/contracts.py) | Shared data formats and interfaces between components. |
| [`gridworld/__main__.py`](gridworld/__main__.py) | Command-line entry point, with rendering and level arguments already declared. |
| [`levels/n0.json`](levels/n0.json) | The starting map: terrain, player start and exit coordinates. |
| [`tests/`](tests/) | Pytest suite, shared fixtures and test doubles. |
| [`initial_state.json`](initial_state.json) | Example of the game state passed to a view. |
| [`pyproject.toml`](pyproject.toml), [`uv.lock`](uv.lock), [`.python-version`](.python-version) | Dependencies and Python version used by the project. |

The engine applies game rules, the controller translates input, and the views
show the resulting state.

`PygameRender`, `PygameInput` and `BashRender.refresh` are supplied. The Pygame
sprites are embedded, so no separate asset download is needed.

## (S3-01) Préparer une vérification locale commune :

### Ce qu'il faut
- Python 3.12 et `uv` installés.
- On verouille les dépendances avec `pyproject.toml` et `uv.lock` (qui incluent `pytest` et `flask`).

### Commande de vérification
Depuis la racine du dépôt :

```bash
uv sync --locked
uv run python -m pytest -q
```
Cette commande exécute la suite de tests sans saisie clavier interactive, sans ouverture de fenêtre graphique, sans serveur réseau démarré ni appel à un vrai LLM / Ollama (les tests réutilisent les doubles existants, `fake_llm_json` de `gridworld/llm_support.py` et un client Flask en mémoire).

### Règle de réception
- Vérification exécutée sur push et pull request (branche finale actuelle : `dev`).
- Revue effectuée et résultat de test vert sur le **dernier état** avant fusion.
- Archivage uniquement après succès d'un push sur la branche finale (`dev`).

## Récupération et vérification de la livraison (S3-06)

À chaque `push` vert sur la branche `dev` (Ruff et pytest réussis), GitHub Actions génère une archive ZIP du commit vérifié.

1. Sur GitHub, ouvrir l'onglet **Actions**, cliquer sur le run vert correspondant au `push` sur `dev`, puis descendre dans la section **Artifacts**.
2. Télécharger l'artefact `gridworld-<SHA>` (conservé 7 jours).
3. Extraire le ZIP téléchargé depuis GitHub, puis extraire le fichier `gridworld-<SHA>.zip` qui se trouve à l'intérieur dans un **nouveau dossier vide**.
4. Ouvrir `REVISION.txt` et vérifier que le SHA indiqué correspond exactement au commit du run GitHub.
5. Depuis le dossier extrait (celui contenant `pyproject.toml`), lancer les commandes suivantes dans un terminal :

```bash
uv sync --locked
uv run ruff check gridworld tests
uv run python -m pytest -q
uv run python -m gridworld --render terminal --level levels/n0.json
```

## Jouer dans le navigateur avec Docker Compose (S5-04)

Le jeu tourne dans trois conteneurs décrits par un seul fichier, [`compose.yaml`](compose.yaml) :

```text
navigateur ──► front (Node, port 8080) ──► engine (Python, port 8000) ──► ollama (port 11434)
http://127.0.0.1:18080/   http://engine:8000         http://ollama:11434
```

Seul le front publie un port sur le poste (`127.0.0.1:18080`). Les autres services se
joignent entre eux par leur nom de service.

### Prérequis

- Docker Desktop (Windows/macOS) ou Docker Engine avec le plugin Compose (Linux).
- Git, pour cloner le dépôt.
- **Une connexion internet au premier lancement** : il faut télécharger les images
  (Node, Python, Ollama) et les poids du modèle (environ 1 Go). Les lancements suivants
  réutilisent ce qui a été téléchargé.

### Premier lancement (vrai modèle)

Depuis la racine d'un clone du dépôt :

```bash
docker volume create gridworld-s5-models
docker compose up -d ollama
docker compose exec ollama ollama list
```

Si `ollama list` ne répond pas encore, attendre quelques secondes et recommencer.
Si le modèle n'apparaît pas dans la liste, le télécharger **avant** de démarrer le moteur
(le moteur prépare une énigme avant d'ouvrir son port) :

```bash
docker compose exec ollama ollama pull qwen2.5:1.5b-instruct-q4_K_M
```

Puis lancer tout le jeu :

```bash
docker compose up -d --build
docker compose ps
```

### Jouer

1. Ouvrir <http://127.0.0.1:18080/>.
2. Laisser le champ de connexion API **vide** (le front relaie déjà `/api/` vers le moteur).
3. La carte `levels/sphinx.json` est un couloir : se déplacer **4 fois vers l'est**
   (`east east east east`) pour atteindre le sphinx sur la sortie.
4. Lire la question, envoyer une réponse : le sphinx renvoie un indice ou la victoire.

Pour vérifier que le vrai modèle a répondu :

```bash
docker compose logs --tail 20 engine ollama
```

Les logs d'Ollama doivent montrer une requête `/api/chat`.

### Contrôle automatique avec un sphinx simulé

Ce contrôle n'utilise pas le modèle (il tourne aussi en CI) :

```bash
docker volume create gridworld-s5-models
docker compose --env-file docker/smoke.env up -d --build engine front
uv run python tools/check_s5.py east east east east
docker compose --env-file docker/smoke.env down
```

Il doit afficher `Victory!`. Arrêter la pile après chaque essai pour repartir d'une
partie neuve.

### Arrêt et reprise

```bash
docker compose down
```

Le volume externe `gridworld-s5-models` n'est **pas** supprimé : il garde les poids du
modèle. Pour reprendre plus tard, sans retélécharger le modèle :

```bash
docker compose up -d --build
```

### Retrait définitif du modèle

À faire séparément, seulement pour libérer l'espace disque (les poids devront être
retéléchargés ensuite) :

```bash
docker volume rm gridworld-s5-models
```

## Contributors

Andrei Glavan
Henry Chollet
Robin Blondeau
Maël Cunin
Guillem JIMENEZ
Ferdinand Pitré
Thomas Vilatte

## Credits

Sprites: [Kenney Tiny Dungeon](https://kenney.nl/assets/tiny-dungeon), CC0.


