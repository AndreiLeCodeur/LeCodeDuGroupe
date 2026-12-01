"""S4-05 : intégration des vrais acteurs (ennemis, étoile, invincibilité) dans Engine.

Tous les tests utilisent les vraies classes (Level, Player, Engine, ennemis, Star,
Invincibility, ActorWorld). Seuls l'aléa (FixedRandom) et le sphinx (FakeSphinx)
sont remplacés par des doubles. Aucune fenêtre, aucun appel au LLM.
"""
from pathlib import Path

from gridworld.controllers.controller import Controller
from gridworld.engine import Engine
from gridworld.models.level import Level
from gridworld.web_support import FakeSphinx
from testing.s4_fakes import FixedRandom
from tests.s3_support import play_scenario

KEEP_STAR = FixedRandom(0.9)    # >= 0.5 : l'étoile ne clignote jamais
TOGGLE_STAR = FixedRandom(0.1)  # < 0.5 : l'étoile change de visibilité à chaque phase


class NoInput:
    def read_key(self):
        raise AssertionError("The test calls apply_action directly")


class NoView:
    def start(self):
        pass

    def update_render(self, state):
        raise AssertionError("No rendering is needed in this test")

    def close(self):
        pass


def make_engine(grid, start, exit_, actors=(), sphinx=False, rng=None):
    """Petite carte construite à la main + vrai moteur."""
    level = Level({
        "id": "s4-test",
        "grid": grid,
        "start": {"x": start[0], "y": start[1]},
        "exit": {"x": exit_[0], "y": exit_[1]},
        "sphinx": sphinx,
        "actors": [{"type": t, "id": i, "x": x, "y": y} for t, i, x, y in actors],
    })
    engine = Engine(level, Controller(NoInput()), NoView())
    if rng is not None:
        engine.rng = rng
    return engine


def positions(engine):
    return {actor.id: actor.get_position() for actor in engine.actors}


def player_entity(state):
    """Le joueur est toujours le dernier des entités (cartes sans sphinx)."""
    assert state["entities"][-1]["id"] == "player-1"
    return state["entities"][-1]


# Couloir 5 cases (x = 1..5), sortie à droite.
CORRIDOR = ["#######",
            "#.....#",
            "#######"]
# Salle ouverte 5 x 3, sortie en bas à droite.
ROOM = ["#######",
        "#.....#",
        "#.....#",
        "#.....#",
        "#######"]


# --- Test de départ fourni par l'issue -------------------------------------------------

def test_s4_map_can_still_be_won():
    engine = Engine(Level.load("levels/s4-room.json"), Controller(NoInput()), NoView())
    assert len(engine.actors) == 4
    before = engine.get_state()
    assert engine.get_state() == before  # Reading never advances a turn.
    for _ in range(6):
        engine.apply_action("east")
    state = engine.get_state()
    assert state["status"] == "won"
    assert state["turn"] == 6
    assert state["entities"][-1]["id"] == "player-1"
    engine.apply_action("wait")
    assert engine.get_state() == state


# --- 1. Du JSON aux objets ---------------------------------------------------------------

def test_level_keeps_independent_actor_specs():
    data = {"id": "x", "grid": CORRIDOR, "start": {"x": 1, "y": 1}, "exit": {"x": 5, "y": 1},
            "actors": [{"type": "star", "id": "star-1", "x": 3, "y": 1}]}
    level = Level(data)
    data["actors"][0]["x"] = 99                       # le dict d'origine ne change pas le niveau
    specs = level.get_actor_specs()
    assert specs == [{"type": "star", "id": "star-1", "x": 3, "y": 1}]
    specs[0]["x"] = 42                                # la copie rendue ne change pas le niveau
    assert level.get_actor_specs()[0]["x"] == 3
    assert "actors" not in level.to_state()           # to_state expose le terrain seulement


def test_old_map_has_no_actors_and_same_state():
    engine = Engine(Level.load("levels/n0.json"), Controller(NoInput()), NoView())
    assert engine.actors == []
    state = engine.get_state()
    assert [e["id"] for e in state["entities"]] == ["player-1"]
    assert state["entities"][0]["appearance"] == "player"
    assert "invincible_turns" not in state["extras"]


def test_engines_share_neither_actors_nor_random():
    a = Engine(Level.load("levels/s4-room.json"), Controller(NoInput()), NoView())
    b = Engine(Level.load("levels/s4-room.json"), Controller(NoInput()), NoView())
    assert sorted(positions(a)) == ["enemy-c", "enemy-h", "enemy-v", "star-1"]
    assert a.actors is not b.actors
    assert all(x is not y for x in a.actors for y in b.actors)
    assert a.rng is not b.rng
    a.apply_action("wait")
    assert positions(b) == {"enemy-h": (2, 3), "enemy-v": (7, 3), "enemy-c": (5, 5), "star-1": (2, 1)}


# --- 2. Une action du joueur, puis une phase des acteurs ---------------------------------

def test_wait_advances_enemies_exactly_once():
    engine = make_engine(ROOM, (1, 3), (5, 3), [("horizontal", "enemy-h", 1, 1)])
    engine.apply_action("wait")
    assert positions(engine) == {"enemy-h": (2, 1)}
    assert engine.get_state()["turn"] == 1


def test_blocked_move_still_advances_enemies_once():
    engine = make_engine(ROOM, (1, 3), (5, 3), [("horizontal", "enemy-h", 1, 1)])
    engine.apply_action("south")  # mur
    state = engine.get_state()
    assert state["message"] == "Blocked."
    assert state["turn"] == 1
    assert positions(engine) == {"enemy-h": (2, 1)}


def test_get_state_never_advances_actors():
    engine = make_engine(ROOM, (1, 3), (5, 3), [("horizontal", "enemy-h", 1, 1)])
    first = engine.get_state()
    for _ in range(3):
        assert engine.get_state() == first
    assert positions(engine) == {"enemy-h": (1, 1)}


def test_victory_ends_the_action_before_the_actor_phase():
    engine = Engine(Level.load("levels/s4-room.json"), Controller(NoInput()), NoView())
    for _ in range(5):
        engine.apply_action("east")
    before = positions(engine)
    engine.apply_action("east")
    assert engine.get_state()["status"] == "won"
    assert positions(engine) == before


def test_lost_game_no_longer_advances_actors():
    engine = make_engine(CORRIDOR, (2, 1), (5, 1), [("horizontal", "enemy-h", 1, 1)])
    engine.apply_action("wait")  # l'ennemi entre sur le joueur
    state = engine.get_state()
    assert state["status"] == "lost"
    engine.apply_action("wait")
    engine.apply_action("east")
    assert engine.get_state() == state


def test_closed_game_no_longer_advances_actors():
    engine = make_engine(ROOM, (1, 3), (5, 3), [("horizontal", "enemy-h", 1, 1)])
    engine.apply_action("quit")  # pas de sys.exit : le serveur HTTP reste vivant
    assert engine.running is False
    state = engine.get_state()
    engine.apply_action("wait")
    assert engine.get_state() == state
    assert positions(engine) == {"enemy-h": (1, 1)}


def test_sphinx_dialogue_consumes_no_enemy_phase_nor_protection():
    grid = ["#######",
            "#.....#",
            "#.....#",
            "#######"]
    engine = make_engine(grid, (1, 1), (5, 1), [("horizontal", "enemy-h", 1, 2)], sphinx=True)
    engine.sphinx = FakeSphinx("rejected")
    for _ in range(3):
        engine.apply_action("east")          # joueur (4, 1), ennemi (4, 2)
    engine.player.invincibility.activate(3)
    before = positions(engine)

    engine.apply_action("east")              # ouvre le dialogue
    engine.apply_action("wait")              # ignoré pendant le dialogue
    engine.apply_sphinx_verdict(engine.sphinx.answer("wrong"))
    state = engine.get_state()
    assert state["interaction"] is not None
    assert state["turn"] == 4
    assert positions(engine) == before
    assert engine.player.invincibility.remaining == 3

    engine.sphinx.outcome = "accepted"
    engine.apply_sphinx_verdict(engine.sphinx.answer("an echo"))
    assert engine.get_state()["status"] == "won"
    assert positions(engine) == before
    assert engine.player.invincibility.remaining == 3


# --- Collecte, cinq phases, contacts, élimination, défaite -------------------------------

def test_star_gives_exactly_five_phases():
    engine = make_engine(CORRIDOR, (1, 1), (5, 1), [("star", "star-1", 2, 1)], rng=KEEP_STAR)
    engine.apply_action("east")              # collecte puis 1re phase complète
    state = engine.get_state()
    assert state["extras"]["invincible_turns"] == 4
    assert player_entity(state)["appearance"] == "player.invincible"
    assert [e["kind"] for e in state["entities"]] == ["player"]  # étoile ramassée = invisible
    assert len(engine.actors) == 1                                # mais toujours dans la liste
    for expected in (3, 2, 1):
        engine.apply_action("wait")
        assert engine.get_state()["extras"]["invincible_turns"] == expected
    engine.apply_action("wait")              # 5e phase : la protection expire
    state = engine.get_state()
    assert "invincible_turns" not in state["extras"]
    assert player_entity(state)["appearance"] == "player"


def test_protection_of_one_covers_its_last_phase_then_expires():
    # L'ennemi entre sur le joueur pendant la dernière phase protégée : il est éliminé.
    engine = make_engine(CORRIDOR, (2, 1), (5, 1), [("horizontal", "enemy-h", 1, 1)])
    engine.player.invincibility.activate(1)
    engine.apply_action("wait")
    state = engine.get_state()
    assert state["status"] == "playing"
    assert engine.actors == []
    assert "invincible_turns" not in state["extras"]
    assert player_entity(state)["appearance"] == "player"


def test_enemy_entering_player_without_protection_loses():
    engine = make_engine(CORRIDOR, (2, 1), (5, 1), [("horizontal", "enemy-h", 1, 1)])
    engine.apply_action("wait")
    state = engine.get_state()
    assert state["status"] == "lost"
    assert state["message"] == "Game over!"
    assert state["turn"] == 1  # un seul tour, même en cas de défaite


def test_player_entering_enemy_without_protection_loses():
    engine = make_engine(ROOM, (1, 1), (5, 3), [("vertical", "enemy-v", 2, 1)])
    engine.apply_action("east")
    state = engine.get_state()
    assert state["status"] == "lost"
    assert state["message"] == "Game over!"
    assert state["turn"] == 1


def test_player_entering_enemy_while_protected_eliminates_it():
    engine = make_engine(ROOM, (1, 1), (5, 3), [("vertical", "enemy-v", 2, 1)])
    engine.player.invincibility.activate(5)
    engine.apply_action("east")
    state = engine.get_state()
    assert state["status"] == "playing"
    assert engine.actors == []
    assert all(e["kind"] != "enemy" for e in state["entities"])


def test_collection_precedes_contact_on_a_star_occupied_by_an_enemy():
    # Tour 1 : le chasseur avance sur l'étoile. Tour 2 : le joueur y entre -> protégé.
    engine = make_engine(CORRIDOR, (1, 1), (5, 1),
                         [("chaser", "enemy-c", 3, 1), ("star", "star-1", 2, 1)], rng=KEEP_STAR)
    engine.apply_action("wait")
    assert positions(engine)["enemy-c"] == (2, 1)
    engine.apply_action("east")
    state = engine.get_state()
    assert state["status"] == "playing"
    assert state["extras"]["invincible_turns"] == 4
    assert [a.id for a in engine.actors] == ["star-1"]


def test_waiting_on_a_star_that_appears_does_not_collect_it():
    engine = make_engine(CORRIDOR, (1, 1), (5, 1), [("star", "star-1", 2, 1)], rng=TOGGLE_STAR)
    engine.apply_action("wait")              # l'étoile disparaît
    engine.apply_action("east")              # entrée sur l'étoile invisible ; elle réapparaît
    state = engine.get_state()
    assert any(e["id"] == "star-1" for e in state["entities"])
    engine.apply_action("wait")              # attendre dessus ne la ramasse pas
    assert engine.player.invincibility.remaining == 0
    engine.apply_action("west")              # quitter la case (l'étoile réapparaît)...
    engine.apply_action("east")              # ...puis y entrer : collecte
    assert engine.get_state()["extras"]["invincible_turns"] == 4


def test_eliminated_enemy_never_acts_again():
    engine = make_engine(CORRIDOR, (2, 1), (5, 1), [("horizontal", "enemy-h", 1, 1)])
    enemy = engine.actors[0]
    engine.player.invincibility.activate(5)
    engine.apply_action("wait")              # contact -> élimination
    assert engine.actors == []
    frozen = enemy.get_position()
    for _ in range(3):
        engine.apply_action("wait")
    assert enemy.get_position() == frozen


# --- Positions à jour, pas de chevauchement ----------------------------------------------

def test_actors_see_the_updated_player_position():
    # Le joueur descend en (1, 2) ; le chasseur (3, 2) doit aller vers lui à l'ouest.
    # S'il voyait l'ancienne position (1, 1), il monterait au nord.
    engine = make_engine(ROOM, (1, 1), (5, 3), [("chaser", "enemy-c", 3, 2)])
    engine.apply_action("south")
    assert positions(engine) == {"enemy-c": (2, 2)}


def test_enemies_never_overlap_and_never_enter_exit():
    engine = make_engine(ROOM, (1, 3), (5, 1),
                         [("horizontal", "enemy-a", 2, 1), ("horizontal", "enemy-b", 3, 1),
                          ("vertical", "enemy-v", 4, 1)])
    for _ in range(8):
        engine.apply_action("wait")
        enemy_cells = [a.get_position() for a in engine.actors]
        assert len(set(enemy_cells)) == len(enemy_cells)
        assert (5, 1) not in enemy_cells


# --- 3. État public ----------------------------------------------------------------------

def test_state_lists_visible_actors_then_player_and_is_independent():
    engine = Engine(Level.load("levels/s4-room.json"), Controller(NoInput()), NoView())
    state = engine.get_state()
    assert [e["id"] for e in state["entities"]] == ["enemy-h", "enemy-v", "enemy-c", "star-1", "player-1"]
    assert {e["appearance"] for e in state["entities"]} == {
        "enemy.horizontal", "enemy.vertical", "enemy.chaser", "star", "player"}
    state["entities"][0]["x"] = 99
    state["extras"]["invincible_turns"] = 7
    fresh = engine.get_state()
    assert fresh["entities"][0]["x"] == 2
    assert "invincible_turns" not in fresh["extras"]


def test_other_extras_keys_are_preserved():
    engine = make_engine(CORRIDOR, (1, 1), (5, 1), [("star", "star-1", 2, 1)], rng=KEEP_STAR)
    engine.extras = {"note": "kept"}
    engine.apply_action("east")
    assert engine.get_state()["extras"] == {"note": "kept", "invincible_turns": 4}
    assert engine.extras == {"note": "kept"}  # get_state n'écrit pas dans le modèle


def test_s4_room_scenario_file_wins():
    state = play_scenario(Level.load("levels/s4-room.json"), Path("scenarios/s4-room.json"))
    assert state["status"] == "won"
