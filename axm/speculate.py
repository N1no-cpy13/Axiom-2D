# axm/speculate.py
# SUPPOSE and ATTEMPT: run a block, then keep or undo its changes

from .runtime import AXMRuntimeError, Instance, BoundMethod
from .signals import Signal
from .module_loader import Module
from engine.Entity import Entity


class SpeculationError(AXMRuntimeError):
    pass


# Operations whose effects cannot be undone
FORBIDDEN = (
    "SPAWN", "DESPAWN", "ON", "ATTACH", "START", "STOP", "INPUT",
    "WRITE_BYTES", "WRITE_TEXT", "ALLOC", "FREE",
    "MEM_ALLOC_STR", "MEM_FILL", "MEM_ZERO", "MEM_COPY",
    "MEM_WRITE", "MEM_WRITE_STR",
    "MEM_WRITE_U16", "MEM_WRITE_U16_BE", "MEM_WRITE_U32", "MEM_WRITE_U32_BE",
    "MEM_WRITE_I32", "MEM_WRITE_I32_BE", "MEM_WRITE_F32", "MEM_WRITE_F32_BE",
)


def _blocker(name):
    def blocked(*args):
        raise SpeculationError(f"{name} is not allowed inside SUPPOSE/ATTEMPT")
    return blocked


class Snapshot:
    """Remembers the content of every changeable value, restores it in place."""

    def __init__(self, roots):
        self.saved = []  # (object, copy of its content)
        seen = set()
        stack = list(roots)
        while stack:
            obj = stack.pop()
            if id(obj) in seen:
                continue
            seen.add(id(obj))

            if isinstance(obj, list):
                self.saved.append((obj, list(obj)))
                stack.extend(obj)
            elif isinstance(obj, dict):
                self.saved.append((obj, dict(obj)))
                stack.extend(obj.values())
            elif isinstance(obj, bytearray):
                self.saved.append((obj, bytes(obj)))
            elif isinstance(obj, tuple):
                stack.extend(obj)
            elif isinstance(obj, Entity):
                self.saved.append((obj, dict(obj.__dict__)))
                stack.extend(obj.__dict__.values())
            elif isinstance(obj, Instance):
                stack.append(obj.attrs)
            elif isinstance(obj, Module):
                stack.append(obj.globals)
            elif isinstance(obj, BoundMethod):
                stack.append(obj.instance)

    def restore(self):
        for obj, content in self.saved:
            if isinstance(obj, (list, bytearray)):
                obj[:] = content
            else:
                target = obj if isinstance(obj, dict) else obj.__dict__
                target.clear()
                target.update(content)


class Speculator:
    def __init__(self, runtime):
        self.rt = runtime
        self.depth = 0

    def suppose(self, node):
        self._try_branch(node.body, node.condition)

    def attempt(self, node):
        error = None
        for body in node.branches:
            try:
                if self._try_branch(body, node.condition):
                    return
            except SpeculationError:
                raise
            except (AXMRuntimeError, RuntimeError, TypeError, ValueError) as e:
                error = e  # this way failed, try the next one
        if error is not None:
            raise error

    # ---------- internal ----------
    def _try_branch(self, body, condition):
        rt = self.rt
        snapshot = Snapshot(self._roots())
        events = []
        world = rt.world
        emitter = getattr(world, "_event_emitter", None)
        world._event_emitter = lambda name, payload=None: events.append((name, payload))
        if self.depth == 0:
            for name in FORBIDDEN:
                setattr(rt.builtins, name, _blocker(name))
        self.depth += 1

        keep = False
        rt.push_scope({})
        try:
            result = rt.execute_block(body)
            if isinstance(result, Signal):
                raise SpeculationError(
                    "BREAK, CONTINUE and RETURN cannot leave a SUPPOSE/ATTEMPT block"
                )
            keep = rt.is_truthy(rt.eval(condition))
        finally:
            rt.pop_scope()
            self.depth -= 1
            if self.depth == 0:
                for name in FORBIDDEN:
                    rt.builtins.__dict__.pop(name, None)
            world._event_emitter = emitter
            if not keep:
                snapshot.restore()

        # events (e.g. collision) only happen for changes that are kept
        if keep and emitter:
            for name, payload in events:
                emitter(name, payload)
        return keep

    def _roots(self):
        rt = self.rt
        roots = [rt.globals]
        roots.extend(rt.scope_stack)
        roots.extend(rt.world.entities.values())
        roots.extend(rt.behaviors.items.values())
        roots.extend(rt.module_loader.loaded_modules.values())
        return roots