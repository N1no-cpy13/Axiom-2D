
# Axiom 2D Architecture

## System Overview

    GAME_CONFIG.json --> axiom.py --+--> engine/ (World + Entity)
                                    |
                                    +--> axm/ (Lexer -> Parser -> AST -> Runtime)
                                            |
                                            +--> module_loader (IMPORT .axc)
                                            +--> memory (ALLOC / MEM_*)
                                            +--> builtins (SAY, SPAWN, JSON, dll)

---

## Game Loop

    while runtime.running:
        now = time.perf_counter()
        dt = min(now - last_time, 0.1)
        last_time = now

        world.tick(dt)       # Update entities (movement, collision, cooldowns)
        runtime.tick(dt)     # Execute AXM script until yield/program end

        time.sleep(world_tick)

**Delta time**: tick rate consistent (~`WORLD_TICK`), independent of load.
`dt` is capped at 0.1s to prevent huge jumps.

**SLEEP** also advances world time incrementally:

    SLEEP 700 MS
    # Inside runtime: loop, world.tick(step_dt) each ~20ms until deadline

---

## Component Breakdown

`engine/`

* **World.py** — Manages entities, collisions, tick updates, optional bounds, event emitter
  * `tick(dt)` — update cooldowns + movement, cleanup dead entities
  * `try_move(entity, dx, dy, dz)` — step-by-step collision + bounds check
  * `BOUNDS_BLOCKER` — sentinel returned when blocked by bounds (not an entity)
  * `keep_velocity_on_block` — if True, entity keeps velocity on collision (default False)
* **Entity.py** — Game objects with position, health, velocity, tags, cooldowns
  * `update(world)` — apply velocity, reset on success or on block (unless `keep_velocity_on_block`)
  * `set_cooldown(name, duration)`, `is_on_cooldown(name)`, `tick_cooldown(dt)`

`axm/`

* **lexer.py** — Converts AXM source -> tokens
  * 2-space indent, tab forbidden
  * String escapes (`\n`, `\t`, `\"`, `\\`, `\xHH`, `\uHHHH`) resolved at lex time
  * Multi-line strings supported
  * Scientific notation (`1e308`)
  * `:` is a stop char for identifiers
* **parser.py** -- Converts tokens -> AST
  * Typed params use `COLON` (`TASK foo(x: INT)`)
  * Unary `~` uses `UnaryOp`
  * `@entity.attr = value` supported
  * `TRY`/`CATCH`/`FINALLY` parsed into `TryCatch` node
* **ast.py** — Defines AST node types
* **runtime.py** -- Executes AST, manages scope, calls builtins, handles modules + memory
  * Short-circuit `AND`/`OR`
  * `For` loop snapshot of list
  * `RETURN` at top-level raises error
  * Function calls use single scope (no double-push)
  * `TRY`/`CATCH`/`FINALLY` handled via `_execute_try_catch`
* **builtins.py** — Built-in functions (SAY, MOVE, DAMAGE, LEN, SPAWN, MEM_*, JSON_*, dll)
* **signals.py** — Control flow signals (Return, Break, Continue) — marker objects, not exceptions
* **module_loader.py** — Loads `.axc` modules, handles nested import, circular check, namespaces
* **deprecation.py** — Warns about deprecated syntax (`FUN` -> `TASK`)
* **memory.py** — Handle-based memory manager (ctypes-backed)

---

## Module System

**Files**: `.axc` (AXIOM Class) — modules for AXM scripts

**Import**:

    IMPORT "path/to/module.axc"

**Access**:

    module_name.variable        // global variable
    module_name.Function()      // function call
    NEW module_name.ClassName() // class instantiation

**Scope**: only global variables, functions, and classes are exported
**Nested import**: modules can import other modules (but path resolution may be wrong — see Known Limitations)
**Circular check**: prevents circular imports

---

## Tick & Yield

**Yield points** (`MOVE`, `DAMAGE`, `HEAL`) only work at **top-level**:
- Top-level -> yield (wait for next tick)
- Inside `IF`/`WHILE`/`FOR`/function -> execute immediately (no yield)

**Sleep**: blocking, but advances world time incrementally so cooldowns keep decaying.

---

## Scope

- **Top-level** -> global (`self.globals`)
- **Function** -> local scope (push/pop)
- **`IF`/`WHILE`/`FOR`** -> local scope per block/iteration (push/pop)
- **`VAR`** -> local if inside block, global if top-level
- **`Assignment`** (`x = 5`) -> search scope first (inner -> outer), then `SELF` attrs, then global
- **Module** -> isolated scope (`Module.globals`, `Module.functions`, `Module.classes`)

---

## World Bounds

Optional via `WORLD_BOUNDS` in `GAME_CONFIG.json`:

    "WORLD_BOUNDS": {
      "min_x": 0, "max_x": 10,
      "min_y": 0, "max_y": 10
    }

- If not set -> infinite world
- `MIN_Z`/`MAX_Z` optional -> if not set, z-axis infinite
- Out-of-bounds entity blocked by `try_move` -> returns `(False, BOUNDS_BLOCKER)`

---

## Memory System

Handle-based, ctypes-backed memory manager. User code never touches raw pointers.

- `runtime.memory` — `MemoryManager` instance
- `ALLOC(size)` -> handle (integer)
- `FREE(handle)` -> mark freed, detect double-free / use-after-free
- `MEM_READ/WRITE` and variants -> bounds-checked
- `memory.free_all()` — called at `runtime.shutdown()`

**Limits**: per-alloc 64 MB, total 256 MB (configurable via `MAX_ALLOC_SIZE` / `MAX_TOTAL_ALLOC`)

---

## Event System

`runtime.events` — `EventBus`

- `ON(event, handler)` registers a callback (function name or callable)
- `world._emit(event, payload)` fires event
- Example: `entity_died` emitted by `world.cleanup_dead_entities()`

---

## Example Modules

    axm/modules/
    |-- math.axc          - Math (basic + advanced, ~180 functions, v2.1)
    |-- string.axc        - String utilities
    |-- array.axc         - Array utilities
    |-- random.axc        - Random utilities
    |-- vector.axc        - Vector math (Vec2, Vec3)
    |-- color.axc         - Color utilities
    |-- validation.axc    - Validation
    |-- colorama.axc      - ANSI color for terminal
    |-- inventory.axc     - Inventory & item management (v1.0.1)
    |-- timer.axc         - Timer, Cooldown, Stopwatch
    +-- utils.axc         - General utilities (v1.0.1)

---

## Language Features

- **Variables**: `VAR x = 5`, assignment `x = 5`, compound `x += 1`
- **Control**: `IF`/`ELIF`/`ELSE`, `WHILE ... DO`, `FOR ... IN`, `BREAK`, `CONTINUE`, `TRY`/`CATCH`/`FINALLY`
- **Functions**: `TASK name(params)`, `RETURN`, default params, type annotation (`INT`/`STR`/`LIST`/`BOOL`/`NUM`)
- **Entity**: `@player`, attribute `@player.x`, method `@player.damage(10)`, action `@player MOVE 5 UP`
- **List**: `[1, 2, 3]`, index `list[0]`, slice `list[1..3]`, nested `[[1,2], [3,4]]`
- **Dict**: `{"key": value}`, dot access `d.key`, bracket `d["key"]`
- **String**: interpolation `SAYF "{x}"`, `'...'` or `"..."` quote, escape sequences, multi-line
- **NULL**: `NULL` keyword (falsy)
- **Module**: `IMPORT "module.axc"`
- **Class**: `CLASS Name`, `EXTENDS`, `NEW`, `SELF`, `SUPER()`, inheritance, override
- **Memory**: `ALLOC`, `FREE`, `MEM_*` (18 functions)
- **Entity API**: `SPAWN`, `DESPAWN`, `GET_ENTITY`, `ENTITIES`, dll
- **I/O**: `INPUT`, `JSON_PARSE`, `JSON_STRINGIFY`, `READ_TEXT`, `WRITE_TEXT`

---

## Known Limitations

- Nested `IMPORT` inside modules doesn't resolve paths relative to the module directory
- Class name collisions across modules (first loaded wins)
- `SAY` accepts only 1 expression (use `SAYF` for multiple values)
- `WHILE` requires `DO` keyword
- `FN` / `DEF` / `END` are not keywords (use `TASK` + indent)
- No `range(a, b, step)` (only `FOR i IN N`)
- No `TRY`/`CATCH` (errors stop the script)
- No `MATCH` (use `SWITCH`/`CASE`)

---