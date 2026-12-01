import copy
from random import Random

from gridworld.contracts import Action, JsonState, Renderer
from gridworld.controllers.controller import Controller
from gridworld.models.level import Level
from gridworld.models.player import Player
from gridworld.s4.enemies import ChaserEnemy, HorizontalEnemy, VerticalEnemy
from gridworld.s4.factory import load_actors
from gridworld.s4.star import Star
from gridworld.s4.turn_system import advance_phase, collect_at_player
from gridworld.s4.world import ActorWorld
from gridworld.web_support import new_interaction

# S4 : type JSON de l'acteur -> classe à construire (dictionnaire fourni par l'issue S4-05)
constructors = {
    "horizontal": HorizontalEnemy,
    "vertical": VerticalEnemy,
    "chaser": ChaserEnemy,
    "star": Star,
}


class Engine:
    """Game transitions without I/O, and game orchestration."""
    def __init__(self, level: Level, controller: Controller, renderer: Renderer) -> None:
        self.level = level
        self.controller = controller
        self.renderer = renderer

        x, y = level.get_start()
        self.player = Player(x, y)

        # S4 : acteurs vivants. ActorWorld garde une référence à CETTE liste :
        # on l'étend (extend) au lieu de la remplacer. Random(0) propre à chaque moteur.
        self.actors = []
        self.world = ActorWorld(self.level, self.player, self.actors)
        self.rng = Random(0)
        self.actors.extend(load_actors(self.level.get_actor_specs(), self.world, constructors))

        # False once the player quits; the web server refuses actions afterwards
        self.running = True
        self.status = "playing"
        self.turn = 0
        self.message = ""
        self.sphinx = None
        self.interaction = None
        self.extras = {}

    def get_action(self) -> Action | None:
        return self.controller.get_action()

    def apply_action(self, action: Action) -> None:
        move_map = {
            "north": (0, -1),
            "east": (1, 0),
            "south": (0, 1),
            "west": (-1, 0),
            "wait": (0, 0),
            "quit": (0, 0),
        }

        if action not in move_map:
            raise ValueError(f"Action inconnue: {action!r}")

        # Quitter ferme la session, même après une victoire
        if action == "quit":
            self.running = False
            self.interaction = None

        # Partie terminée (victoire ou abandon) : plus aucune action ne modifie l'état
        if self.status != "playing":
            return

        if action == "quit":
            self.status = "lost"
            self.message = "You quit the game."
            return

        # Pendant un dialogue avec le sphinx, les déplacements et l'attente sont ignorés sans consommer de tour
        if self.interaction is not None:
            return

        # S4 : position avant l'action, pour savoir si le joueur entre sur une nouvelle case
        before = self.player.get_position()

        if action == "wait":
            self.turn += 1
            self.message = "You wait."
        else:
            x, y = before
            dx, dy = move_map[action]
            next_x = x + dx
            next_y = y + dy

            # Chaque tentative de déplacement, y compris bloquée ou déclenchant le sphinx, consomme un tour
            self.turn += 1

            if not self.level.is_walkable(next_x, next_y):
                self.message = "Blocked."
            # Rencontre avec le sphinx qui garde la sortie : le dialogue termine l'action (pas de phase ennemie)
            elif self.level.is_exit(next_x, next_y) and self.sphinx is not None:
                self.start_sphinx_dialogue()
                return
            else:
                self.player.move_to(next_x, next_y)
                self.message = "You moved."

        # S4 : ramasser une étoile seulement en ENTRANT sur une nouvelle case (pas en attendant dessus)
        if self.player.get_position() != before:
            collect_at_player(self.actors, self.world, self.player.invincibility)

        # La victoire termine l'action avant la phase des acteurs
        if self.level.is_exit(*self.player.get_position()):
            self.status = "won"
            self.message = "Victory!"
            return

        # S4 : une seule phase des acteurs par action acceptée (déplacement, mur ou attente)
        result = advance_phase(self.actors, self.world, self.player.invincibility, self.rng)
        if result["status"] == "lost":
            self.status = "lost"
            self.message = "Game over!"

    def start_sphinx_dialogue(self) -> None:
        """Keep the player in place and publish the cached question."""
        self.interaction = new_interaction(self.sphinx)

    def apply_sphinx_verdict(self, verdict: dict) -> None:
        """Apply a validated result without consuming another turn."""
        if not verdict["correct"]:
            if self.interaction is not None:
                self.interaction["status"] = "rejected"
                self.interaction["message"] = verdict["message"]
        else:
            sphinx_entity = self.level.get_sphinx()
            self.player.move_to(sphinx_entity["x"], sphinx_entity["y"])
            self.interaction = None
            self.status = "won"
            self.message = "Victory!"

    def get_state(self) -> JsonState:
        # deepcopy : l'appelant ne doit pas pouvoir modifier l'état interne (extras imbriqués...)
        # S4 : acteurs visibles (une étoile invisible renvoie None), puis le joueur après eux.
        # Lecture seule : get_state ne fait jamais évoluer les acteurs.
        entities = [state for actor in self.actors if (state := actor.to_state()) is not None]
        entities.append(self.player.to_state())
        # le sphinx est une entité publique seulement si la carte en déclare un
        # (ordre S2 conservé : joueur puis sphinx, pour garder les instantanés des anciennes cartes)
        sphinx = self.level.get_sphinx()
        if sphinx is not None:
            entities.append(sphinx)

        # S4 : durée d'invincibilité publiée seulement si elle est positive (clé absente à zéro)
        extras = dict(self.extras)
        remaining = self.player.invincibility.remaining
        if remaining > 0:
            extras["invincible_turns"] = remaining
        else:
            extras.pop("invincible_turns", None)

        return copy.deepcopy({
            "level": self.level.to_state(),
            "entities": entities,
            "player_id": "player-1",
            "status": self.status,
            "turn": self.turn,
            "message": self.message,
            "interaction": self.interaction,
            "extras": extras,
        })

    def render(self, json_state: JsonState) -> None:
        self.renderer.update_render(json_state)

    def run(self) -> None:
        # Rendu initial puis boucle jusqu'à "quit" ; après la victoire les actions sont ignorées
        self.render(self.get_state())
        while True:
            action = self.get_action()
            if action is None:
                continue
            if action == "quit":
                self.running = False
                break
            self.apply_action(action)
            self.render(self.get_state())