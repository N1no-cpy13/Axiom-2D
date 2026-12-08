
# Signals.py

Implements control flow using marker objects (not exceptions).

---

## Signals

- `Signal` — Base marker class (not an Exception)
- `ReturnSignal(value)` — Returned by `RETURN` statements, caught by function calls
- `BreakSignal` — Returned by `BREAK` statements, caught by loops
- `ContinueSignal` — Returned by `CONTINUE` statements, caught by loops

## EventBus

Simple event system:

- `EventBus.on(event_name, callback)` — Register callback (validates name & callable)
- `EventBus.emit(event_name, payload=None)` — Call all callbacks for event
- `EventBus.clear(event_name=None)` — Remove all callbacks (or one event's)

Used by `Runtime.events`. Connected to `world.set_event_emitter(self.events.emit)`.

Example:

```axm
ON("entity_died", "my_handler")     // handler by function name
ON("entity_died", my_callback)      // handler by callable
```

## Usage

The runtime checks `isinstance(result, Signal)` to implement non-local control flow.
Signals are **returned** (not raised), so no try/except needed for control flow.

## Why not exceptions?

Marker objects are simpler and avoid the overhead of exception handling for
normal control flow. The runtime propagates signals up the call stack by
returning them from `execute_node` and `execute_block`.

## Example

```python
# In execute_node:
elif isinstance(node, Return):
    value = self.eval(node.value) if node.value else None
    return ReturnSignal(value)

elif isinstance(node, Break):
    return BreakSignal()

elif isinstance(node, Continue):
    return ContinueSignal()

# In execute_block:
result = self.execute_node(stmt)
if isinstance(result, Signal):
    return result  # propagate

# In For loop:
if isinstance(result, BreakSignal):
    break
if isinstance(result, ContinueSignal):
    continue
if isinstance(result, ReturnSignal):
    return result   # bubble up to enclosing function
```

## RETURN Behavior

- Inside function (`TASK`) -> caught by `_invoke_user_function`, returns value
- Inside `FOR`/`WHILE` (inside function) -> bubbles up, caught by function
- Inside `FOR`/`WHILE` (top-level) -> bubbles up to `tick()`, which raises `AXMRuntimeError`
- Directly at top-level -> `tick()` raises `AXMRuntimeError`

This makes `RETURN` safe: only valid inside `TASK`/`FUN`.