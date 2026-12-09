
# Memory.py

Handle-based memory manager for AXM. Backed by `ctypes` (real memory allocation),
exposed to AXM code as integer handles (no raw pointers).

**File**: `axm/memory.py`
**Builtins**: `axm/builtins.py` (`MEM_*`, `ALLOC`, `FREE`)

---

## Overview

AXM exposes real memory allocation to scripts. Each allocation is tracked by
a `MemoryBlock` in a registry, and the user only ever sees an **integer handle**
(not a pointer). Every read/write goes through bounds + validity checks.

**Why handles, not pointers?**

- Raw pointers would let user code segfault the Python interpreter
- Handles let us detect use-after-free, double-free, and out-of-bounds
- No way to corrupt Python's heap

---

## Safety Guarantees

| Check | Behavior |
|-------|----------|
| Unknown handle | `MEM_*` raises `RuntimeError` |
| Use-after-free | `MEM_*` raises `RuntimeError` |
| Double-free | `FREE` raises `RuntimeError` |
| Out-of-bounds read/write | `MEM_*` raises `RuntimeError` |
| Value out of range | `MEM_WRITE` (0-255), `U16` (0-65535), `U32` (0-4294967295), `I32` (-2^31..2^31-1) |
| Allocation too large | `ALLOC` raises `RuntimeError` |
| Total memory exceeded | `ALLOC` raises `RuntimeError` |
| `MEM_WRITE_STR` overflow | Raises (string + NUL must fit) |

Handles are **never reused** — once freed, a handle is permanently invalid.
This prevents dangling-handle bugs (a freed handle cannot alias a new allocation).

---

## Limits

Defaults (configurable via `GAME_CONFIG.json`):

| Limit | Default | Config key |
|-------|---------|------------|
| Per allocation | 64 MB | `MAX_ALLOC_SIZE` |
| Total across all blocks | 256 MB | `MAX_TOTAL_ALLOC` |

If `GAME_CONFIG.json` doesn't set these, the defaults are used.

---

## Lifecycle

1. **`ALLOC(size)`** — allocates a block, returns an integer handle (auto-increment)
2. **`MEM_*`** — read/write the block via handle + offset
3. **`FREE(handle)`** — marks the block as freed (memory is released when Python GCs it)
4. **`runtime.shutdown()`** — calls `memory.free_all()`, marking all blocks as freed

After `FREE`, the block is still in the registry (with `freed=True`), so
subsequent `MEM_*` calls raise "already freed" instead of "unknown handle".

---

## API

### Allocation

#### `ALLOC(size) -> INT`

Allocate `size` bytes. Returns a handle.

- `size` must be a positive integer
- Errors if `size > MAX_ALLOC_SIZE` or total would exceed `MAX_TOTAL_ALLOC`

```axm
VAR buf = ALLOC(64)
SAY MEM_SIZE(buf)      // 64
```

#### `FREE(handle) -> TRUE`

Mark the block as freed.

- Errors if handle is unknown or already freed

```axm
FREE(buf)
SAY MEM_IS_FREED(buf)  // TRUE
```

---

### Byte Access

#### `MEM_READ(handle, offset) -> INT`

Read 1 byte at `offset` (0-255).

#### `MEM_WRITE(handle, offset, value) -> INT`

Write 1 byte at `offset`. `value` must be 0-255.

```axm
MEM_WRITE(buf, 0, 65)      // 'A'
SAY MEM_READ(buf, 0)       // 65
```

---

### Multi-byte Access (Little-Endian default)

For each type, there is a default (LE) and a `_BE` variant (big-endian).

#### U16 (unsigned 16-bit, 0-65535)

- `MEM_READ_U16(handle, offset)`
- `MEM_READ_U16_BE(handle, offset)`
- `MEM_WRITE_U16(handle, offset, value)`
- `MEM_WRITE_U16_BE(handle, offset, value)`

#### U32 (unsigned 32-bit, 0-4294967295)

- `MEM_READ_U32(handle, offset)`
- `MEM_READ_U32_BE(handle, offset)`
- `MEM_WRITE_U32(handle, offset, value)`
- `MEM_WRITE_U32_BE(handle, offset, value)`

#### I32 (signed 32-bit, -2^31 .. 2^31-1)

- `MEM_READ_I32(handle, offset)`
- `MEM_READ_I32_BE(handle, offset)`
- `MEM_WRITE_I32(handle, offset, value)`
- `MEM_WRITE_I32_BE(handle, offset, value)`

#### F32 (IEEE 754 single-precision float)

- `MEM_READ_F32(handle, offset)`
- `MEM_READ_F32_BE(handle, offset)`
- `MEM_WRITE_F32(handle, offset, value)`
- `MEM_WRITE_F32_BE(handle, offset, value)`

```axm
MEM_WRITE_U16(buf, 0, 513)         // LE: byte[0]=1, byte[1]=2
SAY MEM_READ_U16(buf, 0)           // 513
SAY MEM_READ_U16_BE(buf, 0)        // 258 (0x0102)

MEM_WRITE_U32(buf, 0, 16909060)    // 0x01020304
SAY MEM_READ_U32(buf, 0)           // 16909060

MEM_WRITE_I32(buf, 0, -1)
SAY MEM_READ_I32(buf, 0)           // -1

MEM_WRITE_F32(buf, 0, 3.14)
SAY MEM_READ_F32(buf, 0)           // 3.140000104904175 (float32 precision)
```

---

### String Access

#### `MEM_READ_STR(handle, offset, length) -> STR`

Read `length` bytes starting at `offset`, decode as UTF-8, stop at first NUL.

#### `MEM_WRITE_STR(handle, offset, text) -> INT`

Encode `text` as UTF-8, write it at `offset`, then a NUL terminator.
Returns bytes written (not including NUL).

Errors if `len(utf8) + 1 > block.size - offset`.

```axm
MEM_WRITE_STR(buf, 0, "hello")
SAY MEM_READ_STR(buf, 0, 5)        // hello
```

#### `MEM_ALLOC_STR(text) -> INT`

Convenience: allocate `len(utf8) + 1` bytes, write `text`, add NUL,
return the handle.

```axm
VAR s = MEM_ALLOC_STR("hello")
SAY MEM_SIZE(s)                    // 6 (5 chars + NUL)
SAY MEM_READ_CSTR(s)               // hello
```

#### `MEM_READ_CSTR(handle, offset=0) -> STR`

Read from `offset` until the first NUL (or end of block). Decodes as UTF-8.

```axm
VAR s = MEM_ALLOC_STR("abcdef")
SAY MEM_READ_CSTR(s, 2)            // cdef
```

---

### Bulk Operations

#### `MEM_FILL(handle, offset, length, value) -> INT`

Fill `length` bytes with `value` (0-255). Returns length.

```axm
MEM_FILL(buf, 0, 8, 0xFF)
SAY MEM_READ(buf, 0)               // 255
```

#### `MEM_ZERO(handle) -> INT`

Zero the entire block. Returns size.

```axm
MEM_ZERO(buf)
SAY MEM_READ(buf, 0)               // 0
```

#### `MEM_COPY(src_handle, src_offset, dst_handle, dst_offset, length) -> INT`

Copy `length` bytes from `src` to `dst`. Both blocks must be valid.

```axm
VAR src = MEM_ALLOC_STR("abc")
VAR dst = ALLOC(32)
MEM_COPY(src, 0, dst, 10, 3)
SAY MEM_READ_STR(dst, 10, 3)       // abc
```

---

### Info

#### `MEM_SIZE(handle) -> INT`

Return the block size (in bytes).

#### `MEM_ADDR(handle) -> INT`

Return the native address of the block (integer). **Info only** — do not use
this to access memory from AXM; use the handle + `MEM_*` instead.

#### `MEM_IS_FREED(handle) -> BOOL`

Return `TRUE` if the block has been freed.

#### `MEM_DUMP(handle, offset, length) -> INT`

Print a hex dump of `length` bytes starting at `offset`. Returns length.

Output format:
```
00000000  41 42 43 00 ...  |ABC.|
```

#### `MEM_STATS() -> DICT`

Print stats and return them as a dict:

```
  total_handles: N
  alive: N
  freed: N
  total_allocated: N
  max_alloc: N
  max_total: N
```

---

## Examples

### Simple byte buffer

```axm
VAR buf = ALLOC(64)
MEM_WRITE(buf, 0, 65)
MEM_WRITE(buf, 1, 66)
SAY MEM_READ(buf, 0)           // 65
SAY MEM_READ(buf, 1)           // 66
FREE(buf)
```

### 32-bit integer

```axm
VAR buf = ALLOC(4)
MEM_WRITE_U32(buf, 0, 16909060)
SAY MEM_READ_U32(buf, 0)       // 16909060
FREE(buf)
```

### C-string roundtrip

```axm
VAR s = MEM_ALLOC_STR("hello world")
SAY MEM_READ_CSTR(s)           // hello world
SAY MEM_SIZE(s)                // 12
FREE(s)
```

### Copy between buffers

```axm
VAR a = MEM_ALLOC_STR("source")
VAR b = ALLOC(32)
MEM_COPY(a, 0, b, 5, 6)
SAY MEM_READ_CSTR(b, 5)        // source
FREE(a)
FREE(b)
```

### Error cases

```axm
VAR buf = ALLOC(4)

MEM_READ(buf, 10)              // ERROR: out of bounds
MEM_WRITE(buf, 0, 300)         // ERROR: value must be 0-255
FREE(buf)
FREE(buf)                      // ERROR: already freed
MEM_READ(buf, 0)               // ERROR: already freed
MEM_READ(9999, 0)              // ERROR: unknown handle
```

---

## Internal: MemoryManager

`axm/memory.py` defines:

### `MemoryBlock`

One allocation. Fields:

- `handle` — integer handle
- `size` — size in bytes
- `buffer` — `ctypes.c_ubyte * size` array
- `freed` — `True` after `FREE`

### `MemoryManager`

Registry + operations. Fields:

- `_blocks` — dict `{handle: MemoryBlock}`
- `_next_handle` — integer (auto-increment, never reused)
- `_total_allocated` — sum of alive block sizes
- `max_alloc`, `max_total` — limits

Key methods (called by builtins):

- `alloc(size)`, `free(handle)`, `free_all()`
- `read_u8`, `write_u8`
- `read_u16` / `write_u16` (endian param)
- `read_u32` / `write_u32` (endian param)
- `read_i32` / `write_i32` (endian param)
- `read_f32` / `write_f32` (endian param)
- `read_str`, `write_str`
- `alloc_str`, `read_cstr`
- `fill`, `zero`, `copy`
- `size`, `addr`, `is_freed`, `dump`, `stats`

### `MemoryError_`

Internal exception. Wrapped by `Builtins._mem_call()` into `RuntimeError`
with the operation name as prefix.

---

## Runtime Integration

- `Runtime.__init__` creates `self.memory = MemoryManager(max_alloc, max_total)`
- Limits read from `world.config` (i.e. `GAME_CONFIG.json`):
  - `MAX_ALLOC_SIZE` (default 64 MB)
  - `MAX_TOTAL_ALLOC` (default 256 MB)
- `Runtime.shutdown()` calls `self.memory.free_all()` — called from `axiom.py`
  after the main loop ends, and on `KeyboardInterrupt` (via `try/finally`)

If you call `MEM_*` outside a runtime (e.g. in a unit test), it raises
`RuntimeError: Memory manager not initialized`.

---

## Notes

- Handles are **integers**, not pointers. Do not pass them to `MEM_ADDR` and
  then dereference — use `MEM_*` builtins only.
- `MEM_READ_STR` stops at the first NUL — if your data has embedded NULs,
  use `MEM_READ_STR(handle, offset, exact_length)` to read past them.
- `MEM_ALLOC_STR` and `MEM_WRITE_STR` are UTF-8. `MEM_SIZE` for `"é"` is
  3 (2 bytes for `é` + 1 NUL).
- `MEM_READ_U16_BE` reads the same bytes as `MEM_READ_U16` but interprets
  them as big-endian — the byte order on disk doesn't change, only the
  interpretation.