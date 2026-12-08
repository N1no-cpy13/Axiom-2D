
# Entity.py

Represents all objects in the game world.

---

## Properties

- `id` — Unique identifier (auto-increment via `_NEXT_ID`)
- `name`, `role` — Entity identity
- `health` — Hit points
- `max_health` — Maximum HP (heal cap)
- `tags` — List of tags (for filtering)
- `position` — `(x, y, z)` tuple (getter/setter, supports 2D or 3D)
- `x`, `y`, `z` — Position shortcuts (read-only properties, no setter)
- `vx`, `vy`, `vz` — Velocity (applied on next tick)
- `IsDead` / `IsAlive` — Status checks (read-only properties)
- `_last_move` — Last move info (`{"direction": str, "steps": int}`)
- `_cooldowns` — Dict `{name: remaining_seconds}`

## Key Methods

- `update(world)` — Called each tick, moves entity based on velocity (debug print if `world.debug`)
- `damage(amount)` — Reduce health (clamped to 0)
- `heal(amount)` — Increase health (capped at `max_health`), returns new health
- `_move_by(dx, dy, dz)` — Internal position change (no collision check)
- `distance_to(other)` — Distance to another entity
- `distance_to_pos(x, y, z)` — Distance to a position
- `direction_to(other)` — Normalized direction vector to another entity
- `teleport(x, y, z)` — Instantly move to position (reset velocity)
- `clone()` — Create a copy of the entity
- `to_dict()` — Serialize entity to dict

## Cooldowns

- `set_cooldown(name, duration)` — Set a cooldown timer (float seconds)
- `get_cooldown(name)` — Remaining seconds (`0.0` if not set)
- `is_on_cooldown(name)` — `True` if remaining > 0
- `tick_cooldown(dt)` — Called by `World.tick(dt)`, decays all cooldowns

Example:

```axm
@player.set_cooldown("attack", 0.6)
IF @player.is_on_cooldown("attack")
  SAY "Attack cooling down"
```

## update(world)

```python
def update(self, world):
    if self.IsDead:
        return
    if self.vx or self.vy or self.vz:
        # debug print if world.debug
        success, blocker = world.try_move(self, self.vx, self.vy, self.vz)
        # log based on success / blocker (handles BOUNDS_BLOCKER)
        if success or not getattr(world, "keep_velocity_on_block", False):
            self.vx = self.vy = self.vz = 0
```

- On success: position updated, velocity reset (unless `keep_velocity_on_block`)
- On block: velocity reset (default) or kept (if `keep_velocity_on_block=True`)
- `blocker` may be an `Entity`, `BOUNDS_BLOCKER`, or `None`

## Position

- `position` getter returns `(x, y, z)` tuple
- `position` setter accepts 2D `(x, y)` or 3D `(x, y, z)` tuple
- `x`, `y`, `z` are read-only shortcuts — cannot be assigned via `setattr`

Example (will raise `AXMRuntimeError`):

```axm
@player.x = 5      // ERROR: property has no setter
@player.position = [1, 2, 3]   // OK (setter exists)
```

## Health

- `health` — current HP (writable via `setattr`)
- `max_health` — max HP (set at init, writable)
- `damage(amount)` — `health = max(0, health - amount)`
- `heal(amount)` — `health = min(max_health, health + amount)` (returns new health)
- `IsDead` — `health <= 0`
- `IsAlive` — `health > 0`

## Example

```python
entity = Entity("player", "ENTITY", 100, 0, 0, 0)
entity.vx = 5
# next tick: entity.update(world) -> try_move -> position updated

entity.damage(10)  # health: 100 -> 90
entity.heal(20)    # health: 90 -> 100 (capped at max_health)

print(entity.to_dict())
# {'id': 1, 'name': 'player', 'role': 'ENTITY', 'health': 100,
#  'max_health': 100, 'position': [0, 0, 0], 'tags': []}
```