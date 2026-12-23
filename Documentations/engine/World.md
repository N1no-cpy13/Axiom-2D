
# World.py

Manages all entities and physics in the game world.

---

## Properties

- `world_name` — World name (default: `"UnnamedWorld"`)
- `entities` — Dict `{id: Entity}`
- `entity_names` — Dict `{name: Entity}` (for fast lookup)
- `bounds` — Optional dict (`None` = infinite world)
- `debug` — Debug flag (print `[TICK]` logs if `True`)
- `keep_velocity_on_block` — If `True`, entity keeps velocity on collision (default `False`)
- `config` — Optional config dict (used for memory limits)
- `_event_emitter` — Optional event callback (set by `runtime`)

## Main Methods

- `add_entity(name, role, health, x, y, z=0)` — Create and add new entity (auto-remove old entity with same name)
- `remove_entity(entity_id)` — Remove entity by ID
- `get_entity(entity_id)` — Find entity by ID
- `get_entity_by_name(name)` — Find entity by name
- `get_entities()` — List all entities
- `get_entities_by_role(role)` — List entities with matching role (case-sensitive)
- `find_by_tag(tag)` — List entities with matching tag
- `get_entities_in_radius(x, y, r)` — List entities within radius `r`
- `get_nearest_entity(x, y)` — Find nearest entity to position (`None` if empty)
- `count_by_role(role)` — Count entities with matching role
- `clear_entities()` — Remove all entities
- `size()` — Number of entities
- `tick(dt=0.0)` — Update all entities, process movement, remove dead ones
- `try_move(entity, dx, dy, dz)` — Attempt movement with collision + bounds check
- `is_adjacent(e1, e2)` — Check if two entities are next to each other
- `_in_bounds(pos)` — Check if position is within bounds (`True` if no bounds)
- `cleanup_dead_entities()` — Remove dead entities, emit `entity_died`, return count
- `set_event_emitter(emitter)` — Register event callback (called by `runtime`)

## Tick

```python
def tick(self, dt=0.0):
    if dt > 0:
        for entity in list(self.entities.values()):
            entity.tick_cooldown(dt)
    for entity in list(self.entities.values()):
        entity.update(self)
    self.cleanup_dead_entities()
```

- `dt` is used for cooldown decay
- `dt=0.0` still runs `update` + `cleanup_dead_entities` (used for final flush)

## Collision

- **Entity collision**: `other.position == target` (exact match, per step)
- **Adjacency**: Manhattan distance `abs(x1-x2) + abs(y1-y2) == 1` and same Z level
- **Step-by-step**: `try_move` moves one step at a time, stops if blocked
- **Complexity**: O(n^2) — each entity checks all others (no spatial index yet)

## Bounds (Optional)

Set via `WORLD_BOUNDS` in config:

```json
"WORLD_BOUNDS": {
  "min_x": 0, "max_x": 10,
  "min_y": 0, "max_y": 10
}
```

- If `None` -> infinite world
- Axis without min/max -> infinite on that axis
- `min_z`/`max_z` default to `-inf`/`+inf` if not set
- Out-of-bounds -> `try_move` returns `(False, BOUNDS_BLOCKER)` (sentinel, not an entity)

## BOUNDS_BLOCKER Sentinel

When `try_move` is blocked by world bounds (not by another entity), the `blocker`
returned is `BOUNDS_BLOCKER` — a special sentinel object (not an `Entity`):

```python
class _BoundsBlocker:
    __slots__ = ()
    def __repr__(self): return "<bounds>"
    def __bool__(self): return False

BOUNDS_BLOCKER = _BoundsBlocker()
```

This lets callers distinguish "blocked by entity" (`blocker.name` works)
from "blocked by bounds" (`blocker is BOUNDS_BLOCKER`).

## keep_velocity_on_block

Default `False`. When an entity collides:

- `False` (default): velocity is reset to 0 — entity stops
- `True`: velocity is preserved — entity tries again next tick

Set via:

```python
world.keep_velocity_on_block = True
```

This affects `Entity.update()`:

```python
if success or not getattr(world, "keep_velocity_on_block", False):
    self.vx = self.vy = self.vz = 0
```

## Events

`world._emit(event_name, payload)` calls `self._event_emitter(event_name, payload)`.
Set by `runtime` via `world.set_event_emitter(runtime.events.emit)`.

Current events:

- `"entity_died"` — fired by `cleanup_dead_entities()`. Payload:
  ```python
  {
    "entity": entity,
    "id": entity.id,
    "name": entity.name,
    "role": entity.role,
    "x": entity.x, "y": entity.y, "z": entity.z
  }
  ```

## Example

```python
world = World("TestWorld")
world.debug = True
world.bounds = {"min_x": 0, "max_x": 10, "min_y": 0, "max_y": 10}

player = world.add_entity("player", "ENTITY", 100, 0, 0)
enemy = world.add_entity("enemy", "ENTITY", 100, 5, 0)

player.vx = 20  # try to move 20 right
world.tick(0.01)  # player stops at (4, 0) — blocked by enemy at (5, 0)

# Query
enemies = world.get_entities_by_role("ENEMY")
near = world.get_entities_in_radius(5, 5, 10)
tagged = world.find_by_tag("boss")
```

---

## Collision Event

`try_move` emits `collision` with `{"entity": mover, "other": blocker}` when another entity blocks the move. World bounds do not emit it.