# Scheduler.py

Runs coroutines started with `START(name, *args)`.

- Each task has its own scope stack
- `SLEEP` in the task body (including `IF`/`WHILE`/`FOR`/`SWITCH`/`TRY`) pauses only that task
- `SLEEP` in a called function or `tick` handler still blocks everything
- Only `TASK`s from the main script can be started
- An error in any task stops the program

**Maintenance**: control flow is implemented in both `runtime.py` and `scheduler.py`. Change both.