"""PR 3: constructors can be injected while the other PRs are unfinished."""
from collections.abc import Callable, Mapping

from gridworld.s4.contracts import TurnActor, WorldView

ActorConstructor = Callable[[str, int, int], TurnActor]

ALLOWED_TYPES: frozenset[str] = frozenset({"horizontal", "vertical", "chaser", "star"})
REQUIRED_KEYS: frozenset[str] = frozenset({"type", "id", "x", "y"})
RESERVED_IDS: frozenset[str] = frozenset({"player-1", "sphinx-1"})


def _validate_actor_data(
    data: object,
    constructors: Mapping[str, ActorConstructor],
) -> tuple[str, str, int, int]:
    if not isinstance(data, Mapping):
        raise ValueError("Actor specification must be a mapping")
    if set(data.keys()) != REQUIRED_KEYS:
        raise ValueError("Actor specification must have exact keys: type, id, x, y")

    actor_type = data["type"]
    if not isinstance(actor_type, str) or actor_type not in ALLOWED_TYPES:
        raise ValueError(f"Unknown actor type: {actor_type!r}")
    if not isinstance(constructors, Mapping) or actor_type not in constructors:
        raise ValueError(f"Missing constructor for actor type: {actor_type!r}")
    if not callable(constructors[actor_type]):
        raise ValueError(f"Constructor for {actor_type!r} is not callable")

    actor_id = data["id"]
    if not isinstance(actor_id, str) or not actor_id.strip():
        raise ValueError("Actor id must be a nonblank string")
    if actor_id in RESERVED_IDS or actor_id.strip() in RESERVED_IDS:
        raise ValueError(f"Reserved actor id: {actor_id!r}")

    x = data["x"]
    y = data["y"]
    if not isinstance(x, int) or isinstance(x, bool):
        raise ValueError("Actor coordinate x must be an int (not bool)")
    if not isinstance(y, int) or isinstance(y, bool):
        raise ValueError("Actor coordinate y must be an int (not bool)")

    return actor_type, actor_id, x, y


def create_actor(data: dict, constructors: Mapping[str, ActorConstructor]) -> TurnActor:
    actor_type, actor_id, x, y = _validate_actor_data(data, constructors)
    return constructors[actor_type](actor_id, x, y)


def load_actors(
    data: list[dict],
    world: WorldView,
    constructors: Mapping[str, ActorConstructor],
) -> list[TurnActor]:
    if not isinstance(data, list):
        raise ValueError("Actors data must be a list")

    seen_ids: set[str] = set()
    seen_positions: set[tuple[int, int]] = set()
    player_position = world.get_player_position()
    actors: list[TurnActor] = []

    for entry in data:
        _, actor_id, x, y = _validate_actor_data(entry, constructors)
        if actor_id in seen_ids:
            raise ValueError(f"Duplicate actor id: {actor_id!r}")

        position = (x, y)
        if position == player_position:
            raise ValueError(
                f"Actor {actor_id!r} cannot start on player position {position}"
            )
        if position in seen_positions:
            raise ValueError(f"Overlapping actor position: {position}")
        if not world.can_enter(actor_id, x, y):
            raise ValueError(
                f"Actor {actor_id!r} cannot enter initial position {position}"
            )

        actor = create_actor(entry, constructors)
        seen_ids.add(actor_id)
        seen_positions.add(position)
        actors.append(actor)

    return actors