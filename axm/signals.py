# axm/signals.py

class Signal():
    pass

class ReturnSignal(Signal):
    def __init__(self, value):
        self.value = value
    def __repr__(self):
        return f"ReturnSignal({self.value})"

class BreakSignal(Signal):
    def __repr__(self):
        return "BreakSignal"

class ContinueSignal(Signal):
    def __repr__(self):
        return "ContinueSignal"

class EventBus:
    def __init__(self):
        self._listeners = {}

    def on(self, event_name, callback):
        if not isinstance(event_name, str) or not event_name:
            raise ValueError("Event name must be a non-empty string")
        if not callable(callback):
            raise ValueError("Event callback must be callable")
        self._listeners.setdefault(event_name, []).append(callback)

    def emit(self, event_name, payload=None):
        callbacks = list(self._listeners.get(event_name, []))
        for cb in callbacks:
            cb(payload)

    def clear(self, event_name=None):
        if event_name is None:
            self._listeners.clear()
        else:
            self._listeners.pop(event_name, None)