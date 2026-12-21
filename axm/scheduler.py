# axm/scheduler.py
# Coroutines: many TASKs running side by side, each with its own SLEEP

from .ast import Sleep, If, While, For, Switch, TryCatch
from .signals import Signal, ReturnSignal, BreakSignal, ContinueSignal
from .runtime import AXMRuntimeError


class Coroutine:
    def __init__(self):
        self.gen = None
        self.scopes = []
        self.wake_at = 0.0
        self.sleeps = 0


class Scheduler:
    def __init__(self, runtime):
        self.rt = runtime
        self.tasks = []
        self.time = 0.0
        self.current = None

    def start(self, name, args):
        funcdef = self.rt.functions.get(name)
        if funcdef is None:
            raise AXMRuntimeError(f"START: function '{name}' not defined")

        scope = {}
        for i, param in enumerate(funcdef.params):
            if i < len(args):
                if param.param_type:
                    actual = self.rt.get_type_name(args[i])
                    if not self.rt.is_type_match(param.param_type, actual):
                        raise AXMRuntimeError(
                            f"Parameter '{param.name}' expects {param.param_type}, got {actual}"
                        )
                scope[param.name] = args[i]
            elif param.default is not None:
                scope[param.name] = self.rt.eval(param.default)
            else:
                raise AXMRuntimeError(f"START: missing parameter '{param.name}' for '{name}'")

        task = Coroutine()
        task.scopes = [scope]
        task.gen = self._block(funcdef.body)
        self.tasks.append(task)

    def update(self, dt):
        self.time += dt
        if self.current is not None:  # already inside a task
            return

        for task in list(self.tasks):
            if self.rt.stopped:
                break
            if task.wake_at > self.time:
                continue

            saved = self.rt.scope_stack
            self.rt.scope_stack = task.scopes
            self.current = task
            try:
                seconds = next(task.gen)
                task.wake_at = self.time + seconds
                task.sleeps += 1
            except StopIteration:
                self.tasks.remove(task)
            finally:
                self.rt.scope_stack = saved
                self.current = None

        if self.rt.stopped:
            self.tasks.clear()

    # ---------- pausable execution ----------
    def _block(self, body):
        for stmt in body:
            if self.rt.stopped:
                return ReturnSignal(None)
            result = yield from self._statement(stmt)
            if isinstance(result, Signal):
                return result
        return None

    def _scoped(self, body):
        self.rt.push_scope({})
        try:
            return (yield from self._block(body))
        finally:
            self.rt.pop_scope()

    def _statement(self, node):
        try:
            if isinstance(node, Sleep):
                duration = self.rt.eval(node.duration)
                unit = self.rt.eval(node.unit)
                scale = {"MS": 0.001, "SEC": 1, "MINUTE": 60}[unit]
                yield max(0.0, duration * scale)
                return None
            if isinstance(node, If):
                return (yield from self._if(node))
            if isinstance(node, While):
                return (yield from self._while(node))
            if isinstance(node, For):
                return (yield from self._for(node))
            if isinstance(node, Switch):
                return (yield from self._switch(node))
            if isinstance(node, TryCatch):
                return (yield from self._try(node))

            result = self.rt.execute_node(node)
            return result if isinstance(result, Signal) else None
        except (AXMRuntimeError, RuntimeError, TypeError, ValueError) as e:
            line = getattr(node, "line", None)
            if line and not getattr(e, "axm_line", None):
                e.axm_line = line
                e.args = (f"{e} (line {line})",)
            raise

    def _if(self, node):
        branches = [(node.condition, node.body)] + list(node.elifs)
        for condition, body in branches:
            if self.rt.is_truthy(self.rt.eval(condition)):
                return (yield from self._scoped(body))
        if node.else_body:
            return (yield from self._scoped(node.else_body))
        return None

    def _while(self, node):
        limit = getattr(self.rt, "max_while_iterations", 10000)
        count = 0
        while self.rt.is_truthy(self.rt.eval(node.condition)):
            if self.rt.stopped:
                return ReturnSignal(None)
            if count >= limit:
                raise AXMRuntimeError(
                    f"While loop exceeded {limit} iterations without SLEEP"
                )
            sleeps = self.current.sleeps
            result = yield from self._scoped(node.body)
            # a loop that sleeps is allowed to run forever
            count = 0 if self.current.sleeps != sleeps else count + 1
            if isinstance(result, BreakSignal):
                break
            if isinstance(result, ReturnSignal):
                return result
        return None

    def _for(self, node):
        items = self.rt.eval(node.times)
        if isinstance(items, bool) or not isinstance(items, (int, list, str)):
            raise AXMRuntimeError(
                f"FOR loop requires int, list, or string, got {type(items).__name__}"
            )
        if isinstance(items, int):
            items = range(items)
        elif isinstance(items, list):
            items = list(items)

        self.rt.push_scope({})
        try:
            for item in items:
                self.rt.current_scope()[node.var_name] = item
                result = yield from self._block(node.body)
                if isinstance(result, BreakSignal):
                    break
                if isinstance(result, ReturnSignal):
                    return result
        finally:
            self.rt.pop_scope()
        return None

    def _switch(self, node):
        subject = self.rt.eval(node.subject)
        for case_expr, body in node.cases:
            if subject == self.rt.eval(case_expr):
                return (yield from self._scoped(body))
        if node.default_body is not None:
            return (yield from self._scoped(node.default_body))
        return None

    def _try(self, node):
        result = None
        pending = None
        try:
            try:
                result = yield from self._block(node.try_body)
            except (AXMRuntimeError, RuntimeError, ImportError) as e:
                if node.catch_var is None:
                    raise
                self.rt.push_scope({node.catch_var: str(e)})
                try:
                    result = yield from self._block(node.catch_body)
                finally:
                    self.rt.pop_scope()
        except Exception as e:
            pending = e

        if node.finally_body:
            final = yield from self._scoped(node.finally_body)
            if isinstance(final, Signal):
                return final
        if pending is not None:
            raise pending
        return result