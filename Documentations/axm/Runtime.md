# Runtime.py

Executes the AST and manages program state.

---

## Key Components

- **Scope stack** — Local variables for functions/IF/WHILE/FOR (push/pop)
- **Globals** — Global variables (top-level `VAR`)
- **Functions** — User-defined functions
- **Classes** — User-defined classes (`self.classes`)
- **Program counter** — Current execution position (`pc`)
- **Module loader** — Load `.axc` modules (`self.module_loader`)
- **Memory manager** — Handle-based memory (`self.memory`)
- **Event bus** — Event system (`self.events`)
- **Delta time** — `self.dt` (updated each tick)
- **Instance** — Object instance with `attrs` and `class_def`
- **SuperProxy** — Proxy for `SUPER()` access to parent class
- **BoundMethod** — Bound method object for `instance.method`
- **FuncPtrValue** — Function pointer value
- **TryCatch** — TRY/CATCH/FINALLY node (executed by `_execute_try_catch`)

## Execution Flow

1. `load(ast)` — Load program
2. `tick(dt)` called from main loop:
   - Loop: execute node until yield point (`MOVE`, `DAMAGE`, `HEAL`) or program end
   - Yield points only at **top-level** (nested blocks execute immediately)
3. Statements evaluated, builtins called, entities modified
4. Control flow via `ReturnSignal`, `BreakSignal`, `ContinueSignal` (marker objects, not exceptions)
5. `shutdown()` — Called at end to free memory (`memory.free_all()`)

## Expression Evaluation

Handles:

- Numbers, strings, booleans, null
- Variables (scope lookup with Levenshtein suggestion)
- Entity refs (`@player`)
- Attributes (`@player.health`, `a.b.c`)
- Binary ops (`+`, `-`, `*`, `/`, `%`, `**`, `==`, `!=`, `>`, `<`, `>=`, `<=`)
- Bitwise ops (`.&`, `.|`, `.^`, `<<`, `>>`)
- Unary ops (`-`, `~`)
- Logical ops (`AND`, `OR`, `NOT`) — **short-circuit** for `AND`/`OR`
- Function calls (user + builtins)
- Function pointer calls (`(&func)(args)`)
- Method calls (`@player.damage(10)`, `obj.method(args)`)
- Lists, indexing, slicing
- Dicts — `DictLiteral`, `DictAccess`, `Attribute` dict
- Module attribute (`utils.version`, `math.PI`)
- Module function (`utils.Add(1, 2)`, `math.Square(5)`)
- Class instantiation (`NEW`)
- `SELF` reference
- `SUPER()` reference
- Pipe (`value |> func`)
- Instance attribute access (`instance.attr`)
- TRY/CATCH/FINALLY (via `execute_node(TryCatch)` -> `_execute_try_catch`)

## Scope Rules

- **Top-level** -> global (`self.globals`)
- **Function** -> local scope (push/pop)
- **`IF`/`WHILE`/`FOR`** -> local scope per block/iteration (push/pop)
- **`VAR`** -> local if inside block, global if top-level
- **`Assignment`** (`x = 5`) -> search scope first (inner -> outer), then `SELF` attrs, then global
- **Module** -> isolated scope (`Module.globals`, `Module.functions`, `Module.classes`)

### SELF Attribute Lookup

When resolving a bare identifier inside a method:

1. Local scope (innermost -> outermost)
2. `SELF.attrs` (first scope with `SELF` in it)
3. Global

Example:

    CLASS Player
      VAR hp = 100
      TASK show()
        SAY hp           // resolves to SELF.hp = 100

## Loop Control

- **`BREAK`** -> `BreakSignal` -> exit loop
- **`CONTINUE`** -> `ContinueSignal` -> skip iteration, continue to next
- **`RETURN`** inside `FOR`/`WHILE` bubbles up to enclosing function
- **`RETURN` at top-level** raises `AXMRuntimeError`

### FOR Loop

`FOR` loop handles multiple iterable types:

- **Integer**: `FOR i IN 5` -> loop `0, 1, 2, 3, 4`
- **List**: `FOR item IN [1, 2, 3]` -> **snapshot** at start (safe against mutation during iteration)
- **String**: `FOR char IN "abc"` -> loop `'a', 'b', 'c'`
- **Bool**: `FOR i IN TRUE` -> **error** (bool not iterable)

## While Guard

- Max iterations: `MAX_WHILE_ITERATIONS` (default 10000)
- Raises `AXMRuntimeError` if exceeded (prevent infinite loop)

## Short-Circuit Logic

`AND` and `OR` are **short-circuit**:

    IF x != 0 AND 10 / x > 1
      // safe: 10/x not evaluated if x == 0

    IF y == 5 OR 10 / 0 > 1
      // safe: 10/0 not evaluated if y == 5

Both return **boolean** (`TRUE`/`FALSE`), not the operand value.

`NOT` is unary, always evaluates its operand.

## Dict Handling

- **`eval(DictLiteral)`** -> Python `dict`
- **`eval(IndexAccess)`** — if target is dict -> `target[key]`
- **`eval(Attribute)`** — if obj is dict -> `obj[attr_name]`
- **`execute_node(Assignment)`** — if target is dict -> `target[key] = value`

## Class System

- **`CLASS`** — register class in `self.classes`
- **`NEW`** — create `Instance`, deep copy default attrs from class + parents, call `__init__` if exists
- **`SELF`** — resolve to instance from scope
- **`SUPER()`** — resolve to `SuperProxy(instance, owner_class.parent)`
- **Method resolution** — child -> parent -> ... (via `_find_method`)
- **Attribute access** — `Instance.attrs` -> method -> error
- **Attribute assignment** — `Instance.attrs[attr] = value`
- **Method call** — `_call_method(instance, method_def, args)`
- **Inheritance** — single inheritance via `EXTENDS`
- **Override** — child method overrides parent
- **Deep copy** — default attributes from class + parents are deep copied at `NEW`
- **`to_string()`** — auto-called by `SAY instance`

## Switch

- `SWITCH expr` evaluates `expr` once
- Each `CASE value` is compared with `==`
- If match, execute body and **stop** (auto-break)
- `DEFAULT` executes if no case matches
- `CASE` body has its own scope

## TRY / CATCH / FINALLY

- `TRY` — execute `try_body`
- On error (`AXMRuntimeError`, `RuntimeError`, `ImportError`):
  - If `CATCH` exists: bind error message (string) to `catch_var`, execute `catch_body`
  - If no `CATCH`: error propagates (after `FINALLY`)
- `FINALLY` — always runs (success or error)
  - If `finally_body` produces a `Signal` (Return/Break/Continue), it overrides
  - If `try_body`/`catch_body` produced a `Signal` and `finally` didn't, the signal is preserved
  - If `finally` raises, it overrides original error (Python semantics)
- `ReturnSignal` / `BreakSignal` / `ContinueSignal` are **not** caught (bubble up normally)
- Nested `TRY` supported
- Error in `CATCH` propagates (can be caught by outer `TRY`)

**Implementation**: `_execute_try_catch(node)` uses Python `try/except/finally`. The `finally` block preserves any `Signal` from `try`/`catch` unless `finally` itself produces one.

## Sleep

- `SLEEP duration unit` -> loop `world.tick(step_dt)` until deadline (incremental)
- Cooldowns keep decaying during sleep
- Not a simple `time.sleep` — world is updated

## Memory

- `runtime.memory` — `MemoryManager` instance
- All `MEM_*` builtins go through it
- `runtime.shutdown()` calls `memory.free_all()`

## Errors

- `AXMRuntimeError`:
  - Unknown variable/function
  - Type mismatch
  - Division by zero
  - Invalid entity
  - Read-only attribute assignment
  - `RETURN` at top-level
  - `SELF`/`SUPER` outside method
  - Memory errors (out-of-bounds, use-after-free, double-free, unknown handle)
  - `FOR` on bool
  - **Caught by `TRY/CATCH`** (not propagated to top-level if caught)
- `ImportError`:
  - Circular import
  - Module not found
- Suggestion via Levenshtein distance (`Did you mean 'x'?`)

---

## Error Line Numbers

Runtime errors end with `(line N)`. Inside modules, N is the line in the `.axc` file.

## Game Loop

After the script ends, the loop keeps running while a `tick` handler or a coroutine exists, until `STOP()`.

## Coroutines

See `Scheduler.md`.

---

## Behaviors and Speculation

- `runtime.behaviors` updates attached behaviors every tick (see `Behaviors.md`)
- `runtime.speculator` runs `SUPPOSE` / `ATTEMPT` (see `Speculation.md`)