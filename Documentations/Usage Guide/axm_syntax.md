# AXM Syntax Reference

Quick reference for AXM language syntax.

## Little Notes
- The AXM Language indent uses **2** spaces per level. Required for all blocks.
- The `DO` keyword is used in `WHILE` but **not** in `IF`, `ELIF`, `FOR`.
- `VAR` inside `IF`/`WHILE`/`FOR`/function is **local** (does not leak to global).
- **Yield points** (`MOVE`, `DAMAGE`, `HEAL`) only work at **top-level** (not inside nested blocks).
- `SAY` accepts only **1 expression**. Use `SAYF` for multiple values.
- `FN` / `DEF` / `END` are **not** AXM keywords. Use `TASK` + indent.
- `WHILE` requires `DO` keyword.
- `ELIF` is one word (`ELSE IF` is **not** valid).
- `RETURN` at top-level raises an error.

## Comments

    // Single line comment
    VAR x = 10  // Inline comment

---

## Data Types

| Type | Example |
|------|---------|
| Integer | `42` |
| Float | `3.14` |
| Scientific | `1e308`, `1.5e-10`, `2E+5` |
| String | `"Hello"` or `'Hello'` |
| Multi-line String | `"line1`<br>`line2"` |
| Boolean | `TRUE`, `FALSE` |
| Null | `NULL` |
| List | `[1, 2, 3]` |
| Dict | `{"key": value}` |

### String Escapes

| Escape | Result |
|--------|--------|
| `\n` | Newline |
| `\t` | Tab |
| `\r` | Carriage return |
| `\\` | Backslash |
| `\"` | Double quote |
| `\'` | Single quote |
| `\xHH` | Hex char (e.g. `\x41` = `A`) |
| `\uHHHH` | Unicode char (e.g. `\u00e9` = `é`) |

Escapes are resolved at **lex time**, so `SAY "a\"b"` prints `a"b`.
Use `\\n` for a literal `\n` (backslash + n).

---

## Variable

    VAR name = "Player"        // Declaration (needs value)
    health = 75                // Assignment
    items[0] = 10              // Index assignment

    // Compound assignment
    health += 10               // health = health + 10
    health -= 5
    health *= 2
    health /= 2

## Dict

    VAR player = {"name": "Bro", "health": 100, "level": 5}

    // Dot access
    SAYF "{player.name}"           // Bro
    player.health = 90

    // Bracket access
    SAYF "{player['name']}"        // Bro
    player['health'] = 80

    // New key
    player.gold = 50

    // Nested
    VAR config = {"player": {"name": "Bro"}}
    SAYF "{config.player.name}"

    // Dict functions
    SAYF "{HAS_KEY(player, 'gold')}"
    SAYF "{GET_KEY(player, 'exp', 0)}"
    SET_KEY(player, "atk", 15)
    DELETE_KEY(player, "level")
    SAYF "{KEYS(player)}"
    SAYF "{VALUES(player)}"

---

## Class

### Declaration

    CLASS Player
      VAR name = "Bro"
      VAR health = 100

      TASK __init__(name, health)
        SELF.name = name
        SELF.health = health

      TASK damage(amount)
        SELF.health = SELF.health - amount
        RETURN SELF.health

### Instantiation

    VAR p = NEW Player("Bro", 100)

### Inheritance

    CLASS Entity
      VAR name = "Entity"
      TASK __init__(name)
        SELF.name = name

    CLASS Player EXTENDS Entity
      VAR level = 1
      TASK __init__(name, level)
        SUPER().__init__(name)
        SELF.level = level

### SUPER / SELF

- `SUPER().__init__(...)` — call parent constructor
- `SUPER().method()` — call parent method
- `SELF.attr` — instance attribute
- `SELF.method()` — instance method
- `attr` (without SELF) — resolve local -> SELF -> global

---

## Operators

| Arithmetic | Comparison | Logical | Bitwise |
|------------|------------|---------|---------|
| `+` `-` `*` `/` `**` `%` | `==` `!=` `>` `<` `>=` `<=` | `AND` `OR` `NOT` | `.&` `.\|` `.^` `<<` `>>` `~` |

**Note**: `AND`/`OR` short-circuit. `AND`/`OR` return boolean (`TRUE`/`FALSE`).

---

## Control Flow

### IF / ELIF / ELSE

    IF condition
      // code
    ELIF condition
      // code
    ELSE
      // code

**Note**: `ELIF` is one word. `ELSE IF` is **not** valid.

### SWITCH / CASE / DEFAULT

    SWITCH expr
      CASE value1
        // code
      CASE value2
        // code
      DEFAULT
        // code

### WHILE

    WHILE condition DO
      // code

**Note**: `DO` is required.

### FOR

    FOR var IN times
      // code

`times` can be:
- **Integer**: loop `0` to `times-1`
- **List**: iterate each item (snapshot — safe against mutation)
- **String**: iterate each character
- **RANGE(...)**: loop over generated integers

    FOR i IN 5
      SAYF "i = {i}"           // 0, 1, 2, 3, 4

    FOR item IN ["a", "b", "c"]
      SAYF "item = {item}"

    FOR char IN "abc"
      SAYF "char = {char}"

    FOR i IN RANGE(0, 10, 2)
      SAYF "i = {i}"           // 0, 2, 4, 6, 8

    FOR i IN RANGE(10, 0, -2)
      SAYF "i = {i}"           // 10, 8, 6, 4, 2

**Notes**:
- `BREAK` and `CONTINUE` work inside `FOR` loop
- `FOR i IN TRUE` -> error (bool not iterable)
- `FOR i IN 5.5` -> error (float not iterable)
- `FOR i IN RANGE(...)` works (RANGE returns a list)

### BREAK / CONTINUE

    BREAK                       // Exit loop
    CONTINUE                    // Skip to next iteration

Both only valid inside `FOR`/`WHILE`.

### Functions

    TASK name(param1, param2)
      RETURN value

**Default params**: `TASK add(a, b = 0)`
**Type annotation**: `TASK greet(name: STR)`
**Types**: `INT`, `STR`, `LIST`, `BOOL`, `NUM`

**Note**: `FUN` is deprecated — use `TASK`. `FUN` still works, warns.

**Note**: `RETURN` at top-level raises error.

### Entity Reference

    @entity_name.property

**Properties**: `x`, `y`, `z`, `health`, `IsAlive`, `IsDead`, `tags`, dll

    @player.x
    @enemy.health
    @npc.IsAlive

**Method Call** (Entity method):

    @player.damage(10)
    @player.set_cooldown("attack", 0.6)

**Entity Action** (statement):

    @player MOVE 5 RIGHT
    @enemy DAMAGE 25
    @player HEAL 50

**Attribute Assignment**:

    @player.health = 100
    @player.x = 5              // ERROR: read-only property

**Note**: `x`, `y`, `z`, `IsDead`, `IsAlive` are **read-only** (property without setter).

---

## TRY / CATCH / FINALLY

    TRY
      // code that might fail
    CATCH err
      // handle error (err = error message string)
    FINALLY
      // always runs (optional)

**Notes:**
- Catches `AXMRuntimeError`, `RuntimeError`, `ImportError`
- `RETURN` / `BREAK` / `CONTINUE` bubble up normally (not caught)
- Nested `TRY` supported
- `TRY` requires at least one `CATCH` or `FINALLY` block
- Error in `CATCH` propagates (can be caught by outer `TRY`)
- Error in `FINALLY` overrides original error (Python `finally` semantics)

**Example:**

    TRY
      VAR data = READ_TEXT("save.json")
      SAY data
    CATCH err
      SAY "Failed: " + err
    FINALLY
      SAY "cleanup"

---

## Statements

| Statement | Syntax |
|-----------|--------|
| SAY | `SAY expr` (1 expression only) |
| SAYF | `SAYF "text {expr}"` |
| MOVE | `@entity MOVE steps DIRECTION` |
| DAMAGE | `@entity DAMAGE amount` |
| HEAL | `@entity HEAL amount` |
| SLEEP | `SLEEP duration UNIT` |

**Directions**: `W` `A` `S` `D` / `UP` `DOWN` `LEFT` `RIGHT` / `NORTH` `SOUTH` `EAST` `WEST` / `TOP` `BOTTOM` / `UP_Z` `DOWN_Z` / `ARROW_UP` `ARROW_DOWN` `ARROW_LEFT` `ARROW_RIGHT`

**Time Units**: `MS`, `SEC`, `MINUTE`

**Note**: `SAY a, b, c` is **NOT** valid. Use `SAYF "{a} {b} {c}"` or `SAY STR(a) + " " + STR(b)`.

---

## Built-in Functions

### List Operations

| Function | Description |
|----------|-------------|
| `LEN(list)` | Length (also strings, dicts) |
| `APPEND(list, item)` | Add item |
| `POP(list, idx)` | Remove by index |
| `REMOVE(list, item)` | Remove by value |
| `INSERT(list, idx, item)` | Insert at index |
| `SORT(list, reverse)` | Sort list (only comparable values) |
| `CONTAINS(list, item)` | Check membership |
| `INDEX_OF(list, item)` | Find index (-1 if not found) |
| `SPLIT(str, delim)` | Split string |

### Dict Operations

| Function | Description |
|----------|-------------|
| `HAS_KEY(dict, key)` | Key exists? |
| `GET_KEY(dict, key, default)` | Get value with default |
| `SET_KEY(dict, key, value)` | Set key |
| `DELETE_KEY(dict, key)` | Delete key |
| `KEYS(dict)` / `VALUES(dict)` | List of keys/values |
| `MERGE(dict1, dict2)` | Merge two dicts |
| `CLEAR(dict)` | Remove all keys |

### Math Operations

| Function | Description |
|----------|-------------|
| `FLOOR(x)` / `CEIL(x)` / `ROUND(x, d)` | Rounding |
| `ABS(x)` | Absolute value |
| `MIN(*args)` / `MAX(*args)` | Min/Max (1+ args) |
| `MID(x)` | floor(x/2) |
| `POW(base, exp)` / `SQRT(x)` | Power & root |
| `MOD(a, b)` | Modulo |
| `RANDOM(min, max)` / `RAND(min, max)` | Random integer |
| `RAND_FLOAT(min, max)` / `RANDOM_FLOAT(min, max)` | Random float |
| `SIN(x)` / `COS(x)` / `TAN(x)` / `ATAN2(y, x)` | Trig |
| `ASIN(x)` / `ACOS(x)` | Inverse trig |
| `LOG(x, base)` / `LN(x)` / `EXP(x)` | Logarithm |
| `CLAMP(x, min, max)` / `SIGN(x)` | Clamp / sign |

### Bitwise & Byte Buffer

| Function | Description |
|----------|-------------|
| `BIT_AND(a, b)` / `BIT_OR(a, b)` / `BIT_XOR(a, b)` | Bitwise ops |
| `BIT_NOT(a, width=None)` | Bitwise NOT (optional mask) |
| `SHL(a, n)` / `SHR(a, n)` | Shift |
| `BYTES(size)` | New byte buffer |
| `READ_U8(buf, addr)` / `WRITE_U8(buf, addr, val)` | 1-byte |
| `READ_U16(buf, addr)` / `WRITE_U16(buf, addr, val)` | 2-byte LE |
| `READ_U32(buf, addr)` / `WRITE_U32(buf, addr, val)` | 4-byte LE |

### File I/O

| Function | Description |
|----------|-------------|
| `READ_BYTES(path)` | Read file as byte buffer |
| `WRITE_BYTES(path, buf)` | Write byte buffer to file |
| `READ_TEXT(path, encoding)` | Read text file |
| `WRITE_TEXT(path, text, encoding)` | Write text file |

### Type Conversion

| Function | Description |
|----------|-------------|
| `INT(v)` / `CINT(v)` | To integer |
| `STR(v)` / `CSTR(v)` | To string |
| `BOOL(v)` | To boolean |
| `LIST(...)` | Create list from args |
| `NUM(v)` | To float |
| `RANGE(stop)` / `RANGE(start, stop)` / `RANGE(start, stop, step)` | Generate list of integers |

### Type Checking

- `IS_INT(v)`, `IS_STR(v)`, `IS_LIST(v)`, `IS_BOOL(v)`

### Entity Runtime API

| Function | Description |
|----------|-------------|
| `SPAWN(name, role, health, x, y, z=0)` | Create entity, return Entity |
| `DESPAWN(entity)` | Remove entity |
| `GET_ENTITY(name)` | Find by name (NULL if not found) |
| `ENTITIES()` | List all entities |
| `ENTITIES_BY_ROLE(role)` | List by role |
| `ENTITIES_IN_RADIUS(x, y, r)` | List within radius |
| `NEAREST_ENTITY(x, y)` | Closest entity (NULL if none) |
| `COUNT_ROLE(role)` | Count by role |
| `WORLD_SIZE()` | Total entities |

### Memory Management

| Function | Description |
|----------|-------------|
| `ALLOC(size)` | Allocate `size` bytes, return handle |
| `FREE(handle)` | Free block |
| `MEM_READ(handle, offset)` | Read 1 byte |
| `MEM_WRITE(handle, offset, value)` | Write 1 byte (0-255) |
| `MEM_READ_U16 / _U16_BE` | Read 2-byte LE/BE |
| `MEM_WRITE_U16 / _U16_BE` | Write 2-byte LE/BE |
| `MEM_READ_U32 / _U32_BE` | Read 4-byte LE/BE |
| `MEM_WRITE_U32 / _U32_BE` | Write 4-byte LE/BE |
| `MEM_READ_I32 / _I32_BE` | Read signed 4-byte |
| `MEM_WRITE_I32 / _I32_BE` | Write signed 4-byte |
| `MEM_READ_F32 / _F32_BE` | Read 4-byte float |
| `MEM_WRITE_F32 / _F32_BE` | Write 4-byte float |
| `MEM_READ_STR(handle, off, len)` | Read string |
| `MEM_WRITE_STR(handle, off, s)` | Write string (null-terminated) |
| `MEM_ALLOC_STR(text)` | Alloc + write string, return handle |
| `MEM_READ_CSTR(handle, off=0)` | Read until NUL |
| `MEM_FILL(handle, off, len, v)` | Fill bytes |
| `MEM_ZERO(handle)` | Zero all bytes |
| `MEM_COPY(src, so, dst, do, len)` | Copy between blocks |
| `MEM_SIZE(handle)` | Size of block |
| `MEM_ADDR(handle)` | Native address (info only) |
| `MEM_IS_FREED(handle)` | Freed? |
| `MEM_DUMP(handle, off, len)` | Hex dump (print) |
| `MEM_STATS()` | Stats (print) |

### INPUT / JSON

| Function | Description |
|----------|-------------|
| `INPUT()` | Read line from stdin |
| `INPUT(prompt)` | Print prompt, read line |
| `JSON_PARSE(text)` | Parse JSON string |
| `JSON_STRINGIFY(value, indent=None)` | Serialize to JSON |

### Other

| Function | Description |
|----------|-------------|
| `TIME()` | Current time in ms (float) |
| `SAY(text)` | Print with `[AXIOM]` prefix |
| `SAYF(text)` | Print formatted |
| `ON(event, handler)` | Register event callback |
| `ENABLE_ANSI()` | Enable ANSI on Windows |

---

## String Interpolation

    SAYF "Name: {name}, HP: {@player.health}"
    SAYF "Value: {math.PI}"
    SAYF "List: {lst[0]}"

---

## Import (Module System)

    IMPORT "path/to/module.axc"

    module_name.variable        // global variable
    module_name.Function()      // function call
    NEW module_name.ClassName() // class instantiation

**Example**:

    IMPORT "axm/modules/math.axc"
    SAYF "PI = {math.PI}"
    SAYF "Square(5) = {math.Square(5)}"
    SAYF "add(2, 3) = {math.add(2, 3)}"

**Notes:**
- Nested imports resolve relative to the module directory (fixed in v1.2.1)
- Class name collisions raise `ImportError` by default (`ALLOW_CLASS_COLLISION=true` to skip)

---

## One-Line Blocks

    TASK bagi(a, b) RETURN a / b
    IF x > 3 SAY "big"
    ELSE SAY "small"
    FOR i IN 3 SAY i
    WHILE n < 3 DO n += 1

Works for `TASK`, `IF`/`ELIF`/`ELSE`, `FOR`, `WHILE`, `CASE`/`DEFAULT`, `TRY`/`CATCH`/`FINALLY`.
Only **one simple statement** is allowed (no nested block, no `VAR`).

## Type Methods

    items.APPEND("key")     // same as APPEND(items, "key")
    SAY items.LEN()
    SAY name.UPPER()

## Game Loop

    TASK update(dt)
      STOP()

    ON("tick", "update")

## Coroutines

    TASK blink(ms)
      WHILE TRUE DO
        SAY "blink"
        SLEEP ms MS

    START("blink", 500)

Call `STOP()` to end a program that has tick handlers or endless tasks.

---

## SUPPOSE / ATTEMPT

```axm
SUPPOSE
  score -= 10
KEEP IF score >= 0

ATTEMPT
  pay_with_balance()
OTHERWISE
  pay_with_points()
PASS IF bill == 0
```