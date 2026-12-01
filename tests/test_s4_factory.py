import copy
import json
from pathlib import Path

import pytest

from gridworld.s4.factory import create_actor, load_actors
from testing.s4_fakes import FakeActor, FakeWorld, recording_constructor


def _all_constructors(calls: list[tuple[str, int, int]]):
    ctor = recording_constructor(calls)
    return {
        "horizontal": ctor,
        "vertical": ctor,
        "chaser": ctor,
        "star": ctor,
    }


@pytest.mark.parametrize("actor_type", ["horizontal", "vertical", "chaser", "star"])
def test_create_actor_dispatches_expected_arguments(actor_type: str) -> None:
    calls: list[tuple[str, int, int]] = []
    constructors = {actor_type: recording_constructor(calls)}
    spec = {"type": actor_type, "id": "actor-1", "x": 2, "y": 3}

    actor = create_actor(spec, constructors)

    assert isinstance(actor, FakeActor)
    assert calls == [("actor-1", 2, 3)]
    assert actor.id == "actor-1"
    assert actor.get_position() == (2, 3)


@pytest.mark.parametrize(
    "bad_spec",
    [
        None,
        [],
        "horizontal",
        {},
        {"type": "horizontal", "id": "h-1", "x": 2},
        {"type": "horizontal", "id": "h-1", "x": 2, "y": 3, "extra": True},
        {"type": "unknown", "id": "h-1", "x": 2, "y": 3},
        {"type": "", "id": "h-1", "x": 2, "y": 3},
        {"type": 123, "id": "h-1", "x": 2, "y": 3},
        {"type": "horizontal", "id": "", "x": 2, "y": 3},
        {"type": "horizontal", "id": "   ", "x": 2, "y": 3},
        {"type": "horizontal", "id": None, "x": 2, "y": 3},
        {"type": "horizontal", "id": 42, "x": 2, "y": 3},
        {"type": "horizontal", "id": "player-1", "x": 2, "y": 3},
        {"type": "horizontal", "id": "sphinx-1", "x": 2, "y": 3},
        {"type": "horizontal", "id": "h-1", "x": True, "y": 3},
        {"type": "horizontal", "id": "h-1", "x": 2, "y": False},
        {"type": "horizontal", "id": "h-1", "x": 2.5, "y": 3},
        {"type": "horizontal", "id": "h-1", "x": "2", "y": 3},
        {"type": "horizontal", "id": "h-1", "x": 2, "y": None},
    ],
)
def test_create_actor_rejects_invalid_specs(bad_spec: object) -> None:
    calls: list[tuple[str, int, int]] = []
    constructors = _all_constructors(calls)
    constructors["unknown"] = recording_constructor(calls)

    with pytest.raises(ValueError):
        create_actor(bad_spec, constructors)  # type: ignore[arg-type]

    assert calls == []


def test_create_actor_rejects_missing_constructor() -> None:
    calls: list[tuple[str, int, int]] = []
    constructors = {"horizontal": recording_constructor(calls)}

    with pytest.raises(ValueError):
        create_actor({"type": "star", "id": "s-1", "x": 2, "y": 2}, constructors)

    assert calls == []


def test_load_actors_empty_list_returns_empty_list() -> None:
    calls: list[tuple[str, int, int]] = []
    world = FakeWorld()

    result = load_actors([], world, _all_constructors(calls))

    assert result == []
    assert calls == []


def test_load_actors_creates_fresh_instances_without_mutating_inputs() -> None:
    calls: list[tuple[str, int, int]] = []
    constructors = _all_constructors(calls)
    world = FakeWorld(blocked={(7, 1)}, player=(1, 1))
    specs = [
        {"type": "horizontal", "id": "enemy-h", "x": 2, "y": 3},
        {"type": "star", "id": "star-1", "x": 2, "y": 1},
    ]
    snapshot = copy.deepcopy(specs)

    first = load_actors(specs, world, constructors)
    second = load_actors(specs, world, constructors)

    assert len(first) == 2
    assert len(second) == 2
    assert first[0] is not second[0]
    assert first[1] is not second[1]
    assert [a.id for a in first] == ["enemy-h", "star-1"]
    assert calls == [
        ("enemy-h", 2, 3),
        ("star-1", 2, 1),
        ("enemy-h", 2, 3),
        ("star-1", 2, 1),
    ]
    assert specs == snapshot
    assert world.player == (1, 1)
    assert world.blocked == {(7, 1)}


@pytest.mark.parametrize(
    "bad_collection",
    [
        None,
        {},
        ({"type": "horizontal", "id": "h-1", "x": 2, "y": 3},),
        "[]",
    ],
)
def test_load_actors_requires_list(bad_collection: object) -> None:
    calls: list[tuple[str, int, int]] = []
    world = FakeWorld()

    with pytest.raises(ValueError):
        load_actors(bad_collection, world, _all_constructors(calls))  # type: ignore[arg-type]

    assert calls == []


@pytest.mark.parametrize(
    "specs",
    [
        [
            {"type": "horizontal", "id": "dup", "x": 2, "y": 2},
            {"type": "vertical", "id": "dup", "x": 3, "y": 3},
        ],
        [
            {"type": "horizontal", "id": "a-1", "x": 2, "y": 2},
            {"type": "star", "id": "a-2", "x": 2, "y": 2},
        ],
        [{"type": "horizontal", "id": "on-player", "x": 1, "y": 1}],
        [{"type": "horizontal", "id": "on-exit", "x": 7, "y": 1}],
        [{"type": "horizontal", "id": "in-wall", "x": 4, "y": 3}],
        [{"type": "horizontal", "id": "border-left", "x": 0, "y": 2}],
        [{"type": "horizontal", "id": "border-top", "x": 2, "y": 0}],
        [{"type": "horizontal", "id": "out-bounds", "x": 9, "y": 2}],
        [{"type": "horizontal", "id": "neg-coord", "x": -1, "y": 2}],
    ],
)
def test_load_actors_rejects_duplicates_and_blocked_positions(
    specs: list[dict],
) -> None:
    calls: list[tuple[str, int, int]] = []
    world = FakeWorld(width=9, height=7, blocked={(7, 1), (4, 3)}, player=(1, 1))

    with pytest.raises(ValueError):
        load_actors(specs, world, _all_constructors(calls))


def test_load_actors_accepts_sample_room_actors() -> None:
    room_path = Path(__file__).resolve().parent.parent / "testing" / "s4-room.json"
    room = json.loads(room_path.read_text(encoding="utf-8"))
    grid = room["grid"]
    blocked = {
        (x, y)
        for y, row in enumerate(grid)
        for x, cell in enumerate(row)
        if cell == "#"
    }
    blocked.add((room["exit"]["x"], room["exit"]["y"]))
    world = FakeWorld(
        width=len(grid[0]),
        height=len(grid),
        blocked=blocked,
        player=(room["start"]["x"], room["start"]["y"]),
    )
    calls: list[tuple[str, int, int]] = []

    actors = load_actors(room["actors"], world, _all_constructors(calls))

    assert [actor.id for actor in actors] == ["enemy-h", "enemy-v", "enemy-c", "star-1"]
    assert calls == [
        ("enemy-h", 2, 3),
        ("enemy-v", 7, 3),
        ("enemy-c", 5, 5),
        ("star-1", 2, 1),
    ]