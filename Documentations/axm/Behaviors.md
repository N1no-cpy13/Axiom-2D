# behaviors.py

Per-entity behaviors: attach a `CLASS` instance to an entity and the engine calls its methods.

## Usage

```axm
CLASS Slime
  TASK on_tick(dt)
    me MOVE 1 LEFT

  TASK on_collide(other)
    other DAMAGE 5
    SAY "hit!"
    STOP()

  TASK on_death()
    SAY "slime died"

VAR slime = SPAWN("slime", "ENEMY", 10, 2, 0)
ATTACH(slime, NEW Slime())
```

## Callbacks

All callbacks are optional.

| Method | Called when |
| --- | --- |
| `on_tick(dt)` | every tick |
| `on_collide(other)` | a move is blocked by another entity (called on both sides) |
| `on_death()` | the entity dies (HP reaches 0) |

## Rules

- `me` is set automatically to the owning entity.
- While any behavior has `on_tick`, the program keeps running until `STOP()`.

## Limitations

- `DESPAWN` does not call `on_death`.
- `on_collide` is not called when hitting the world bounds.
- Define behavior classes in the main script (classes from `.axc` modules are not supported yet).