
# Axiom-2D
# Tick-Based Game Engine

![Version](https://img.shields.io/badge/version-1.3.0-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Python](https://img.shields.io/badge/python-3.8%2B-yellow)

**Axiom 2D** is a lightweight tick-based game engine written in Python, featuring a custom scripting language called **AXM**. The engine separates game logic (Python core) from gameplay scripting (AXM) for maximum flexibility, with support for `dt`-driven timing.

> **Core Concept**: World ticks → Entities move & cool down → AXM scripts react

---

## Quick Features

- **3D World Space** (x, y, z coordinates) with 2D gameplay
- **Tick-based Loop** - Configurable interval (default 0.01s), with `dt`-based entity cooldown decay and `World.tick` advancement during `SLEEP`
- **Entity System** - Health, position, velocity, collision, tags, teleport, heal, and `dt`-based cooldowns
- **World Queries** - Find by role, tag, radius, nearest
- **Entity Runtime API** - `SPAWN`, `DESPAWN`, `GET_ENTITY`, `ENTITIES`, `ENTITIES_BY_ROLE`, `ENTITIES_IN_RADIUS`, `NEAREST_ENTITY`, `COUNT_ROLE`, `WORLD_SIZE`
- **AXM Scripting Language** - Custom syntax with lexer, parser, runtime
- **Memory Management** - Real memory allocation via `ALLOC`/`FREE` and 18 `MEM_*` builtins (handle-based, safety-checked)
- **INPUT & JSON** - `INPUT()` for user input, `JSON_PARSE`/`JSON_STRINGIFY` for JSON
- **Object-Oriented** - `CLASS`, `NEW`, `SELF`, `SUPER`, inheritance, method override
- **Control Flow** - `IF/ELIF/ELSE`, `WHILE ... DO`, `FOR`, `SWITCH/CASE/DEFAULT`, `TRY/CATCH/FINALLY`
- **Flexible Loops** - `FOR i IN RANGE(start, stop, step)` (positive/negative step)
- **Game Loop & Coroutines** - `START`/`STOP`, non-blocking `SLEEP` inside started tasks
- **Entity Behaviors** - `ATTACH` a class with `on_tick`, `on_collide`, `on_death`
- **SUPPOSE / ATTEMPT** - Run a block, then keep or undo its changes
- **Handy Syntax** - One-line blocks, type methods (`x.LEN()`), errors with line numbers
- **AXC Module System** - Import `.axc` modules, namespaces, nested imports
- **Dict, List, NULL** - `{"key": value}`, `[1, 2, 3]`, `NULL` keyword

---

## 🚀 Quick Start

```bash
# Clone the repository
git clone https://github.com/N1no-cpy13/Axiom-2D.git
cd Axiom-2D

# Run with default configuration
python axiom.py

# Or run a specific script
python axiom.py hello.axm
```

---

## Hello World in AXM

Create a file `hello.axm`:

```axm
SAY "Hello, Axiom 2D!"
```

Edit `GAME_CONFIG.json`:

```json
{
  "WORLD_NAME": "MyWorld",
  "WORLD_TICK": 0.01,
  "AXM_FILE_TO_RUN": "hello.axm",
  "DEBUG": false,
  "WORLD_ENTITY": {}
}
```

Run:

```bash
python axiom.py
# Output: [AXIOM] Hello, Axiom 2D!
```

---

## Cooldowns & Timed `SLEEP`

Entities support `dt`-driven cooldown timers updated in `World.tick(dt)`, and `SLEEP` advances world time incrementally so cooldowns decay accurately during script pauses.

```axm
@player.set_cooldown("attack", 0.6)
IF @player.is_on_cooldown("attack")
  SAY "Attack cooling down"

SLEEP 700 MS

IF NOT @player.is_on_cooldown("attack")
  SAY "Ready to strike"
```

---

## Object-Oriented Programming

AXM supports classes, inheritance, and method overriding.

```axm
CLASS Animal
  VAR name = "Animal"
  VAR sound = "..."

  TASK __init__(name)
    SELF.name = name

  TASK speak()
    RETURN name + " says " + sound

CLASS Dog EXTENDS Animal
  TASK __init__(name)
    SUPER().__init__(name)
    SELF.sound = "Woof"

  TASK speak()
    RETURN "Dog: " + SUPER().speak()

VAR d = NEW Dog("Rex")
SAYF "d.speak(): {d.speak()}"
# Output: Dog: Rex says Woof
```

**Features:**

* `CLASS` declaration with `VAR` (attributes) and `TASK` (methods)
* `NEW` to instantiate
* `SELF` for instance reference
* `SUPER()` for parent method/constructor access
* Single inheritance with `EXTENDS`
* Method overriding
* Deep copy of default attributes
* Dynamic attribute access (`instance[key]`)
* `to_string()` automatically called on `SAY instance`

---

## Module System (AXC)

**AXC** (AXIOM Class) — module system for AXM.

**File**: `utils.axc`

```axm
VAR version = "1.0"
TASK Add(a, b)
  RETURN a + b
```

**File**: `main.axm`

```axm
IMPORT "utils.axc"
SAYF "version: {utils.version}"
SAYF "1 + 2 = {utils.Add(1, 2)}"
```

**Output**:

```
[AXIOM] version: 1.0
[AXIOM] 1 + 2 = 3
```

**Features:**

* Access: `module_name.variable`, `module_name.Function()`, `module_name.ClassName`
* Circular check: prevents circular imports
* Class in module: `NEW module.ClassName(...)`
* Inheritance from module: `CLASS Child EXTENDS module.Parent`

**Note**: Nested imports resolve relative to the module directory (fixed in v1.2.1).

---

## Entity Runtime API

Spawn and query entities at runtime:

```axm
VAR goblin = SPAWN("goblin", "ENEMY", 30, 5, 5)
SAY WORLD_SIZE()
SAY goblin.name

VAR found = GET_ENTITY("goblin")
SAY found.health

VAR enemies = ENTITIES_BY_ROLE("ENEMY")
SAY LEN(enemies)

DESPAWN(goblin)
```

---

## Memory Management

Real memory allocation via `ctypes`, exposed as integer handles (no raw pointers).

```axm
VAR buf = ALLOC(64)
MEM_WRITE(buf, 0, 65)
SAY MEM_READ(buf, 0)              // 65

MEM_WRITE_U32(buf, 0, 16909060)
SAY MEM_READ_U32(buf, 0)          // 16909060

MEM_WRITE_STR(buf, 0, "hello")
SAY MEM_READ_STR(buf, 0, 5)       // hello

VAR s = MEM_ALLOC_STR("world")
SAY MEM_READ_CSTR(s)              // world

FREE(buf)
```

**Safety:**

* Handle-based access (no raw pointers)
* Bounds check on every read/write
* Use-after-free and double-free detected
* Unknown handle raises error
* Per-alloc limit 64 MB, total 256 MB (configurable)
* Auto-cleanup at shutdown

---

## INPUT & JSON

```axm
// User input
VAR name = INPUT("Name: ")
SAY "Hello, " + name

// JSON
VAR data = JSON_PARSE("{\"hp\": 100, \"name\": \"hero\"}")
SAY data["hp"]
SAY data["name"]

SAY JSON_STRINGIFY(data)
SAY JSON_STRINGIFY(data, 2)    // pretty-print
```

---

## Dict & List

**Dict** — key-value storage:

```axm
VAR d1 = {"a": 1}
VAR d2 = {"b": 2}
SAY HAS_KEY(d1, "a")               // TRUE
SAY GET_KEY(d1, "z", 0)            // 0
SAY SET_KEY(d1, "c", 3)
SAY DELETE_KEY(d1, "a")
SAY KEYS(d1)                       // ['c']
SAY VALUES(d1)                     // [3]
VAR merged = MERGE(d1, d2)
SAY CLEAR(d1)
```

---

## Switch / Case

```axm
VAR x = 2

SWITCH x
  CASE 1
    SAY "one"
  CASE 2
    SAY "two"
  CASE 3
    SAY "three"
  DEFAULT
    SAY "other"

// Output: two
```

**Notes:**

* Each `CASE` auto-break (no fall-through).
* `DEFAULT` optional.
* `CASE` can use expressions: `CASE score >= 90`.
* Nested `SWITCH` supported.

---

## TRY / CATCH / FINALLY

Error handling with `TRY`, `CATCH`, and `FINALLY`.

```axm
TRY
  VAR data = READ_TEXT("save.json")
  SAY data
CATCH err
  SAY "load failed: " + err
FINALLY
  SAY "done"
```

**Notes:**

* `CATCH` variable = error message (string)

* `FINALLY` always runs (success or error)

* Catches `AXMRuntimeError`, `RuntimeError`, `ImportError`

* `RETURN` / BREAK / CONTINUE bubble up normally (not caught)

* Nested `TRY` supported

* `TRY` requires at least one `CATCH` or `FINALLY` block

* Error in `CATCH` propagates (can be caught by outer TRY)

* Error in `FINALLY` overrides original error (Python `finally` semantics)

**Example — nested:**

```axm
TRY
  TRY
    SAY 10 / 0
  CATCH inner_err
    SAY "inner: " + inner_err
CATCH outer_err
  SAY "outer: " + outer_err
FINALLY
  SAY "cleanup"
```

**Example — with function return:**

```axm
TASK find()
  TRY
    FOR i IN 10
      IF i == 5
        RETURN i
  CATCH err
    SAY "error: " + err
  RETURN -1

SAY find()   // 5
```

---


## SUPPOSE and ATTEMPT

```axm
VAR money = 100
SUPPOSE
  money -= 150
KEEP IF money >= 0
SAY money    // 100, the change was undone
```

`ATTEMPT` / `OTHERWISE` / `PASS IF` tries several ways and keeps the first that passes. See `Documentations/axm/Speculation.md`.

---

## Entity Behaviors

```axm
CLASS Walker
  TASK on_tick(dt)
    me MOVE 1 RIGHT
    IF me.x >= 3
      STOP()

ATTACH(@player, NEW Walker())
```

See `Documentations/axm/Behaviors.md`.

---

## Deprecation System

Deprecated syntax still works, but warns user.

**Config** (`GAME_CONFIG.json`):

```json
"DEPRECATION_MODE": "warn"
```

| Mode | Behavior |
| --- | --- |
| `"warn"` | Print warning, continue (default) |
| `"error"` | Raise `SyntaxError`, stop script |
| `"ignore"` | No warning, continue |

**Deprecated**:

* `FUN` → **use `TASK`** (still works, warns user)

---

## Example Modules

```
axm/modules/
├── math.axc          — Math (basic + advanced, ~180 functions, v2.1)
├── string.axc        — String utilities (Upper, Lower, Join, Replace, dll)
├── array.axc         — Array utilities (Sum, Average, Max, Min, Reverse, dll)
├── random.axc        — Random utilities (Bool, Choice, Shuffle, Dice, dll)
├── vector.axc        — Vector math (Vec2, Vec3, Add, Dot, Distance, dll)
├── color.axc         — Color utilities (RGB, Mix, Lighten, Invert, ToHex, dll)
├── validation.axc    — Validation (IsEmpty, IsNumeric, IsEmail, dll)
├── colorama.axc      — ANSI color for terminal
├── inventory.axc     — Inventory & item management (v1.0.1)
├── timer.axc         — Timer, Cooldown, Stopwatch
└── utils.axc         — General utilities (v1.0.1)
```

**Usage**:

```axm
IMPORT "axm/modules/math.axc"
SAYF "PI = {math.PI}"
SAYF "Square(5) = {math.Square(5)}"
SAYF "add(2, 3) = {math.add(2, 3)}"
```

---

## Documentation

For detailed documentation, see the `Documentations` folder:

```text
Documentations/
├── ARCHITECTURE.md
├── engine/
│   ├── Entity.md
│   └── World.md
├── axm/
│   ├── Builtins.md
│   ├── Parser.md
│   ├── Runtime.md
│   ├── Lexer.md
│   ├── Signals.md
│   ├── ModuleLoader.md
│   ├── Deprecation.md
│   ├── Memory.md
│   ├── Scheduler.md
│   ├── Behaviors.md
│   └── Speculation.md
├── axc/
│   ├── README.md
│   ├── syntax.md
│   ├── IMPORT.md
│   └── examples.md
├── Usage Guide/
│   ├── getting_started.md
│   ├── axm_syntax.md
└── testsuite/
    ├── basic.axm
    ├── entities.axm
    ├── functions.axm
    ├── if_else.axm
    ├── lists.axm
    ├── while.axm
    ├── class.axm
    ├── dictionary.axm
    └── switch_case.axm
```

---

## Configuration

Edit `GAME_CONFIG.json`:

```json
{
  "WORLD_NAME": "TestWorld",
  "WORLD_TICK": 0.01,
  "AXM_FILE_TO_RUN": "test1.axm",
  "DEBUG": true,
  "MAX_WHILE_ITERATIONS": 10000,
  "DEPRECATION_MODE": "warn",
  "MAX_ALLOC_SIZE": 67108864,
  "MAX_TOTAL_ALLOC": 268435456,
  "WORLD_BOUNDS": {
    "min_x": 0,
    "max_x": 10,
    "min_y": 0,
    "max_y": 10
  },
  "WORLD_ENTITY": {
    "player": {
      "ROLE": "ENTITY",
      "HEALTH": 100,
      "X": 0,
      "Y": 0
    },
    "enemy": {
      "ROLE": "ENTITY",
      "HEALTH": 100,
      "X": 5,
      "Y": 0
    }
  }
}
```

**Notes**:

* `WORLD_BOUNDS` **optional** — if not set, world is infinite
* `MIN_Z`/`MAX_Z` **optional** — if not set, z-axis is infinite
* `MAX_WHILE_ITERATIONS` **optional** — default 10000 (prevent infinite loop)
* `DEBUG` **optional** — default false (print `[TICK]` logs if true)
* `DEPRECATION_MODE` **optional** — default `"warn"` (`"warn"`, `"error"`, `"ignore"`)
* `MAX_ALLOC_SIZE` **optional** — default 64 MB (memory per allocation)
* `MAX_TOTAL_ALLOC` **optional** — default 256 MB (total memory)

---

## Unreleased

* Command-line script argument, line numbers in errors, one-line blocks, type methods
* Game loop, coroutines, per-entity behaviors, `SUPPOSE` / `ATTEMPT`
* New keywords: `SUPPOSE`, `KEEP`, `ATTEMPT`, `OTHERWISE`, `PASS`
* Fixed crash when a move hits the world bounds

## Recent Changes (v1.3.0)

### New Features

* **TRY/CATCH/FINALLY** — error handling with optional catch variable and finally block. Catches `AXMRuntimeError`, `RuntimeError`, `ImportError`. `RETURN`/`BREAK`/`CONTINUE` bubble up normally. Nested TRY supported.

### Module Versions

* `math.axc` — v2.1 (basic + advanced, ~180 functions)
* `utils.axc` — v1.0.1 (fixed duplicate `TASK Clamp`)
* `inventory.axc` — v1.0.1 (fixed `sort_by_name`)

### Known Limitations

* Class name collisions raise `ImportError` by default (set `ALLOW_CLASS_COLLISION=true` to skip with warning)
* `SAY` accepts only 1 expression (use `SAYF` for multiple values)
* `WHILE` requires `DO` keyword
* `FN` / `DEF` / `END` are not keywords (use `TASK` + indent)

---

**License**

This project is licensed under the `MIT License` - see the `LICENSE` file.
