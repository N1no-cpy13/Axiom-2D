# Builtins.py

Built-in functions available in AXM scripts.

---

## Entity Actions

- `MOVE(entity, steps, direction)` — Set entity velocity (applied next tick)
- `DAMAGE(entity, amount)` — Reduce health (clamped to 0)
- `HEAL(entity, amount)` — Increase health, clamped to `max_health` (uses `Entity.heal()`)

---

## Entity Runtime API

Thin wrappers around `World` methods.

- `SPAWN(name, role, health, x, y, z=0)` — Create and add entity, return Entity
  - Name collision: replaces existing entity with same name
  - Validates: name/role non-empty strings, health/x/y/z numeric, health > 0
- `DESPAWN(entity)` — Remove entity by handle, return `TRUE`
- `GET_ENTITY(name)` — Find by name, return Entity or `NULL`
- `ENTITIES()` — List all entities
- `ENTITIES_BY_ROLE(role)` — List entities with matching role (case-sensitive)
- `ENTITIES_IN_RADIUS(x, y, r)` — List entities within radius `r`
- `NEAREST_ENTITY(x, y)` — Nearest entity (Euclidean), `NULL` if none
- `COUNT_ROLE(role)` — Count entities with matching role
- `WORLD_SIZE()` — Total number of entities

---

## Memory Management

Handle-based, ctypes-backed. All operations go through `runtime.memory`
(`MemoryManager`). Raw pointers are never exposed.

### Allocation

- `ALLOC(size)` — Allocate `size` bytes, return integer handle
  - Size: `1..MAX_ALLOC_SIZE` (default 64 MB)
  - Total limit: `MAX_TOTAL_ALLOC` (default 256 MB)
- `FREE(handle)` — Mark block as freed
  - Double-free: error
- `MEM_ALLOC_STR(text)` — Allocate `len(text)+1` bytes, write text, null-terminate, return handle
  - Convenience for C-string workflows

### Byte Access

- `MEM_READ(handle, offset)` — Read 1 byte (0-255)
- `MEM_WRITE(handle, offset, value)` — Write 1 byte (must be 0-255)
- `MEM_READ_CSTR(handle, offset=0)` — Read until NUL or end of block, return STR

### Multi-byte (Little-Endian default, `_BE` for Big-Endian)

- `MEM_READ_U16(handle, offset)` / `MEM_READ_U16_BE(handle, offset)` — 2-byte unsigned
- `MEM_WRITE_U16(handle, offset, value)` / `MEM_WRITE_U16_BE(...)` — 2-byte unsigned
- `MEM_READ_U32(handle, offset)` / `MEM_READ_U32_BE(...)` — 4-byte unsigned
- `MEM_WRITE_U32(handle, offset, value)` / `MEM_WRITE_U32_BE(...)` — 4-byte unsigned
- `MEM_READ_I32(handle, offset)` / `MEM_READ_I32_BE(...)` — 4-byte signed
- `MEM_WRITE_I32(handle, offset, value)` / `MEM_WRITE_I32_BE(...)` — 4-byte signed
- `MEM_READ_F32(handle, offset)` / `MEM_READ_F32_BE(...)` — 4-byte float32
- `MEM_WRITE_F32(handle, offset, value)` / `MEM_WRITE_F32_BE(...)` — 4-byte float32

### String

- `MEM_READ_STR(handle, offset, length)` — Read `length` bytes as UTF-8, stop at first NUL
- `MEM_WRITE_STR(handle, offset, text)` — Write UTF-8 + NUL terminator, return bytes written

### Bulk

- `MEM_FILL(handle, offset, length, value)` — Fill `length` bytes with `value` (0-255)
- `MEM_ZERO(handle)` — Zero entire block
- `MEM_COPY(src, src_off, dst, dst_off, length)` — Copy between blocks

### Info

- `MEM_SIZE(handle)` — Block size in bytes
- `MEM_ADDR(handle)` — Native address (integer, info only — do not use for direct access)
- `MEM_IS_FREED(handle)` — `TRUE` if freed
- `MEM_DUMP(handle, offset, length)` — Print hex dump, return length
- `MEM_STATS()` — Print stats (handles, alive/freed, total allocated), return dict

### Safety

- Unknown handle: error
- Use-after-free: error
- Double-free: error
- Out-of-bounds: error
- Value out of range (e.g. `MEM_WRITE` > 255): error
- `runtime.shutdown()` calls `memory.free_all()` — auto-cleanup

---

## INPUT & JSON

- `INPUT()` — Read line from stdin, return STR (empty on EOF)
- `INPUT(prompt)` — Print prompt, then read line
- `JSON_PARSE(text)` — Parse JSON string, return value (dict/list/number/string/bool/null)
  - Error on invalid JSON, with line/col info
- `JSON_STRINGIFY(value, indent=None)` — Serialize to JSON string
  - `indent=None`: compact
  - `indent=N`: pretty-print with N spaces
  - `ensure_ascii=False` — Unicode preserved as UTF-8

---

## List Operations

- `LEN(list)` — Get length (also strings, dicts)
- `APPEND(list, item)` — Add item (returns list)
- `POP(list, index=-1)` — Remove and return item
- `REMOVE(list, item)` — Remove first occurrence (returns True/False)
- `INSERT(list, index, item)` — Insert at index (returns list)
- `SORT(list, reverse=False)` — Sort list in place (returns list)
  - Note: only sorts comparable values; `Instance` is not comparable
- `CONTAINS(list, item)` — Check membership (returns bool)
- `INDEX_OF(list, item)` — Find index (-1 if not found)

---

## Dict Operations

- `LEN(dict)` — Number of keys
- `HAS_KEY(dict, key)` — Key exists? (returns bool)
- `GET_KEY(dict, key, default=None)` — Get value (default if not found)
- `SET_KEY(dict, key, value)` — Set key to value (returns dict)
- `DELETE_KEY(dict, key)` — Delete key (returns True/False)
- `KEYS(dict)` — List of keys
- `VALUES(dict)` — List of values
- `MERGE(dict1, dict2)` — Merge two dicts (returns new dict)
- `CLEAR(dict)` — Remove all keys (returns dict)

---

## String Operations

- `SPLIT(string, delimiter=None)` — Split string into list
- `UPPER(string)` — Convert to uppercase
- `LOWER(string)` — Convert to lowercase
- `TRIM(string)` — Remove leading/trailing whitespace
- `REPLACE(string, old, new)` — Replace all occurrences

---

## Type Conversion

- `INT(value)` / `CINT(value)` — Convert to integer
- `STR(value)` / `CSTR(value)` — Convert to string
- `BOOL(value)` — Convert to boolean
- `LIST(*args)` — Create list from args
- `NUM(value)` — Convert to float
- `RANGE(stop)` / `RANGE(start, stop)` / `RANGE(start, stop, step)` — Generate list of integers (for `FOR` loops). Supports positive and negative step. Max size 1M.

---

## Math Operations

### Rounding & Absolute

- `FLOOR(x)` — Round down
- `CEIL(x)` — Round up
- `ROUND(x, decimals=0)` — Round to decimals
- `ABS(x)` — Absolute value

### Min/Max/Mid

- `MIN(*args)` — Smallest (1+ args)
- `MAX(*args)` — Largest (1+ args)
- `MID(x)` — floor(x/2)

### Power & Root

- `POW(base, exponent)` — Raise to power
- `SQRT(x)` — Square root (error if x < 0)
- `EXP(x)` — e^x

### Trigonometry

- `SIN(x)` / `COS(x)` / `TAN(x)` — Radians
- `ASIN(x)` / `ACOS(x)` — Inverse (error if out of [-1, 1])
- `ATAN2(y, x)` — atan2

### Logarithm

- `LOG(x, base=10)` — Logarithm (error if x <= 0)
- `LN(x)` — Natural log (error if x <= 0)

### Arithmetic

- `MOD(a, b)` — Modulo (error if b == 0)
- `CLAMP(x, min, max)` — Clamp value
- `SIGN(x)` — -1, 0, or 1

### Random

- `RAND(min=0, max=100)` / `RANDOM(min=0, max=100)` — Random integer (inclusive)
- `RAND_FLOAT(min=0.0, max=1.0)` / `RANDOM_FLOAT(min=0.0, max=1.0)` — Random float

---

## Bitwise & Byte Buffer

### Integer bitwise

- `BIT_AND(a, b)` / `BIT_OR(a, b)` / `BIT_XOR(a, b)` — Integer bitwise
- `BIT_NOT(a, width=None)` — Bitwise NOT (mask to `width` bits if given)
- `SHL(a, n, width=None)` / `SHR(a, n)` — Shift left/right

### Byte buffer (simple `bytearray`)

- `BYTES(size)` — Create new byte buffer of `size` bytes
- `READ_U8(buf, addr)` / `WRITE_U8(buf, addr, val)` — 1-byte access
- `READ_U16(buf, addr)` / `WRITE_U16(buf, addr, val)` — 2-byte LE
- `READ_U32(buf, addr)` / `WRITE_U32(buf, addr, val)` — 4-byte LE
- All bounds-checked

---

## File I/O

- `READ_BYTES(path)` — Read file as `bytearray`
- `WRITE_BYTES(path, buf)` — Write `bytearray` to file, return bytes written
- `READ_TEXT(path, encoding="utf-8")` — Read text file
- `WRITE_TEXT(path, text, encoding="utf-8")` — Write text file

---

## Type Checking

- `IS_INT(x)` — Is int
- `IS_STR(x)` — Is str
- `IS_LIST(x)` — Is list
- `IS_BOOL(x)` — Is bool

---

## Output

- `SAY(text)` — Print with `[AXIOM]` prefix
- `SAYF(text)` — Print formatted (used by SAYF statement)

---

## Events

- `ON(event_name, handler)` — Register event callback
  - `handler` can be function name (STR) or callable
  - Callback receives payload (or `NULL`)

---

## Others

- `TIME()` — Current time in milliseconds (float)
- `ENABLE_ANSI()` — Enable ANSI escape on Windows terminal

---

## Game Loop & Coroutines

- `ON("tick", handler)` — Call `handler(dt)` every tick after the script ends
- `START(name, *args)` — Run a `TASK` as a coroutine
- `STOP()` — End the game loop and all tasks

## Method Syntax

`x.NAME(args)` equals `NAME(x, args)`.

- List: `LEN`, `APPEND`, `POP`, `REMOVE`, `INSERT`, `SORT`, `CONTAINS`, `INDEX_OF`
- Dict: `LEN`, `HAS_KEY`, `GET_KEY`, `SET_KEY`, `DELETE_KEY`, `KEYS`, `VALUES`, `MERGE`, `CLEAR`
- String: `LEN`, `UPPER`, `LOWER`, `TRIM`, `REPLACE`, `SPLIT`

## Behaviors

- `ATTACH(entity, instance)`: attach a behavior object to an entity (see `Behaviors.md`)