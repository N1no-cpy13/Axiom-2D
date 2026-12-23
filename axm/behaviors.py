# axm/behaviors.py
# Attach a CLASS instance to an entity; the engine calls its methods:
#   on_tick(dt), on_collide(other), on_death()

from engine.Entity import Entity


class Behaviors:
    def __init__(self, runtime):
        self.rt = runtime
        self.items = {}  # entity id -> (entity, instance)
        self.busy = False
        runtime.events.on("collision", self._on_collision)
        runtime.events.on("entity_died", self._on_death)

    def attach(self, entity, instance):
        from .runtime import Instance
        if not isinstance(entity, Entity):
            raise RuntimeError("ATTACH: first argument must be an entity")
        if not isinstance(instance, Instance):
            raise RuntimeError("ATTACH: second argument must be a class instance (NEW ...)")
        instance.attrs["me"] = entity
        self.items[entity.id] = (entity, instance)

    def needs_loop(self):
        return any(
            self.rt._find_method(inst.class_def, "on_tick")
            for _, inst in self.items.values()
        )

    def update(self, dt):
        if self.busy:  # a behavior is sleeping
            return
        self.busy = True
        try:
            for entity_id, (entity, instance) in list(self.items.items()):
                if self.rt.stopped:
                    break
                # despawned or replaced
                if self.rt.world.get_entity(entity_id) is not entity:
                    self.items.pop(entity_id, None)
                    continue
                if entity.IsAlive:
                    self._call(instance, "on_tick", [dt])
        finally:
            self.busy = False

    def _call(self, instance, name, args):
        method = self.rt._find_method(instance.class_def, name)
        if method:
            self.rt._call_method(instance, method, args[:len(method.params)])

    def _on_collision(self, payload):
        a, b = payload["entity"], payload["other"]
        for me, other in ((a, b), (b, a)):
            item = self.items.get(me.id)
            if item and not self.rt.stopped:
                self._call(item[1], "on_collide", [other])

    def _on_death(self, payload):
        item = self.items.pop(payload["id"], None)
        if item:
            self._call(item[1], "on_death", [])