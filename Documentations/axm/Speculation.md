# speculate.py

`SUPPOSE` and `ATTEMPT` run a block, then keep or undo its changes.

## SUPPOSE

```axm
VAR money = 100
SUPPOSE
  money -= 150
KEEP IF money >= 0
SAY money        // 100
```

The condition is checked after the block. If it is false, or the block raises an error, all changes are undone.

## ATTEMPT / OTHERWISE

```axm
VAR balance = 20
VAR points = 80

ATTEMPT
  balance -= 50
OTHERWISE
  points -= 50
PASS IF balance >= 0 AND points >= 0

SAYF "{balance} {points}"    // 20 30
```

- Branches are tried in order, each from the same starting state.
- The first branch that satisfies `PASS IF` is kept. `OTHERWISE` can be repeated.
- A branch that raises an error counts as failed.
- If no branch passes, nothing changes. If any branch raised an error, the last error is raised.

## What is undone

Variables, lists, dictionaries, byte buffers, object attributes and entity state.

Collision events are delivered only if the changes are kept.

## Not allowed inside a block

- `SLEEP`, `SPAWN`, `DESPAWN`, `START`, `STOP`, `ON`, `ATTACH`, `INPUT`
- File writes, `ALLOC`, `FREE`, and `MEM_*` operations that change memory
- `BREAK`, `CONTINUE` or `RETURN` that leaves the block

Printed text cannot be taken back. `IMPORT` is not blocked, but should not be used inside a block.