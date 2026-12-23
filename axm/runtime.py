# axm/runtime.py
# patched by NinoBuilder33
from .builtins import Builtins
import time
from .ast import *
from .signals import Signal, ReturnSignal, BreakSignal, ContinueSignal, EventBus
from .module_loader import ModuleLoader

class Instance:
    def __init__(self, class_def):
        self.class_def = class_def
        self.attrs = {}
    def __repr__(self):
        return f"<Instance of {self.class_def.name}>"

class SuperProxy:
    def __init__(self, instance, parent_class, runtime):
        self.instance = instance
        self.parent_class = parent_class
        self.runtime = runtime
    def __repr__(self):
        return f"<Super of {self.instance.class_def.name}>"

class BoundMethod:
    def __init__(self, instance, method_def, runtime):
        self.instance = instance
        self.method_def = method_def
        self.runtime = runtime
    def __call__(self, *args):
        return self.runtime._call_method(self.instance, self.method_def, list(args))

class FuncPtrValue:
    def __init__(self, func_name, func_def, runtime):
        self.func_name = func_name
        self.func_def = func_def
        self.runtime = runtime
    def __repr__(self):
        return f"<fnptr {self.func_name}>"

class AXMRuntimeError(Exception):
    pass

class Runtime:
    TYPE_METHODS = {
        list: ("LEN", "APPEND", "POP", "REMOVE", "INSERT", "SORT",
               "CONTAINS", "INDEX_OF"),
        dict: ("LEN", "HAS_KEY", "GET_KEY", "SET_KEY", "DELETE_KEY",
               "KEYS", "VALUES", "MERGE", "CLEAR"),
        str: ("LEN", "UPPER", "LOWER", "TRIM", "REPLACE", "SPLIT"),
    }
    
    def __init__(self, world):
        self.world = world
        self.globals = {}
        self.functions = {}
        
        self.classes = {}
        
        self.running = True
        self.stopped = False
        self.pc = 0
        self.program = []
        
        self.scope_stack = []
        self.module_loader = ModuleLoader(self)
                
        self.builtins = Builtins(self)
        
        # Coroutines
        from .scheduler import Scheduler
        self.scheduler = Scheduler(self)
        
        self.events = EventBus()

        # SUPPOSE / ATTEMPT
        from .speculate import Speculator
        self.speculator = Speculator(self)

        # Entity behaviors
        from .behaviors import Behaviors
        self.behaviors = Behaviors(self)
        if hasattr(self.world, "set_event_emitter"):
            self.world.set_event_emitter(self.events.emit)
        self.dt = 0.0
        
        # Memory manager
        from .memory import MemoryManager
        max_alloc = 64 * 1024 * 1024
        max_total = 256 * 1024 * 1024
        if hasattr(world, "config"):
            cfg = getattr(world, "config", {}) or {}
            max_alloc = int(cfg.get("MAX_ALLOC_SIZE", max_alloc))
            max_total = int(cfg.get("MAX_TOTAL_ALLOC", max_total))
        self.memory = MemoryManager(max_alloc=max_alloc, max_total=max_total)

    # Basic tools
    def get_entity(self, name):
        ent = self.world.get_entity_by_name(name)
        if not ent:
            raise AXMRuntimeError(f"Entity '{name}' not found")
        return ent
    
    def emit_event(self, event_name, payload=None):
        return self.events.emit(event_name, payload)
    
    def call_function(self, name, args=None):
        args = args or []
        funcdef = self.functions.get(name)
        if not funcdef or not isinstance(funcdef, FunctionDef):
            raise AXMRuntimeError(f"Function '{name}' not defined")
        
        self.push_scope({})
        func_scope = self.current_scope()
        
        for i, param in enumerate(funcdef.params):
            if i < len(args):
                arg_value = args[i]
                if param.param_type:
                    expected_type = param.param_type
                    actual_type = self.get_type_name(arg_value)
                    if not self.is_type_match(expected_type, actual_type):
                        self.pop_scope()
                        raise AXMRuntimeError(
                            f"Parameter '{param.name}' expects {expected_type}, got {actual_type}"
                        )
                func_scope[param.name] = arg_value
            elif param.default is not None:
                func_scope[param.name] = self.eval(param.default)
            else:
                self.pop_scope()
                raise AXMRuntimeError(
                    f"Missing required parameter '{param.name}' for function '{name}'"
                )
                
        try:
            for stmt in funcdef.body:
                result = self.execute_node(stmt)
                if isinstance(result, ReturnSignal):
                    return result.value 
        finally:
            self.pop_scope()
        
        return None
                
    
    def axm_format_bool(self, value):
        if isinstance(value, bool):
            return "TRUE" if value else "FALSE"
        if value is None:
            return "NULL"
        if isinstance(value, Instance):
            method = self._find_method(value.class_def, "to_string")
            if method:
                return self._call_method(value, method, [])
        return str(value)
    
    def is_truthy(self, value):
        if isinstance(value, bool):
            return value 
        if value is None:
            return False 
        if isinstance(value, (int, float)):
            return value != 0
        if isinstance(value, str):
            return value != ""
        return True 
    
    def lookup(self, name):
        # local scope first
        for scope in reversed(self.scope_stack):
            if name in scope:
                return scope[name]
        # SELF attributes
        for scope in reversed(self.scope_stack):
            if "SELF" in scope:
                instance = scope["SELF"]
                if name in instance.attrs:
                    return instance.attrs[name]
                break
        # global
        if name in self.globals:
            return self.globals[name] 
        
        # suggestion 
        all_names = self._get_all_variable_name()
        suggestion = self._closest_match(name, all_names)
        
        if suggestion:
            raise AXMRuntimeError(
                f"Unknown variable or function '{name}'. Did you mean '{suggestion}'?"
            )
        else:
            raise AXMRuntimeError(f"Unknown variable or function '{name}'")
        
    def _closest_match(self, name, candidates, maxDist=3):
        if not candidates:
            return None 
        
        # Simple cases: exact match (shouldn't happen but safety)
        if name in candidates:
            return name 
        
        best_match = None 
        best_distance = maxDist + 1 
        
        for candidate in candidates:
            distance = self._levenshtein(name, candidate)
            if distance < best_distance:
                best_distance = distance 
                best_match = candidate 
        
        return best_match if best_distance <= maxDist else None 
        
    def _levenshtein(self, s1, s2):
        if len(s1) < len(s2):
            return self._levenshtein(s2, s1)
        
        if len(s2) == 0:
            return len(s1)
        
        previous_row = range(len(s2) + 1)
        for i, c1 in enumerate(s1):
            current_row = [i + 1]
            for j, c2 in enumerate(s2):
                # Insert, delete, substitute 
                insertions = previous_row[j + 1] + 1 
                deletions = current_row[j] + 1 
                substitutions = previous_row[j] + (c1 != c2)
                current_row.append(min(insertions, deletions, substitutions))
            previous_row = current_row
        
        return previous_row[-1]
    
    def _get_all_variable_name(self):
        names = set()
        
        # from scope_stack
        for scope in self.scope_stack:
            names.update(scope.keys())
        
        # From globals 
        names.update(self.globals.keys())
        
        # From functions 
        names.update(self.functions.keys())
        
        # From builtins 
        for name in dir(self.builtins):
            if not name.startswith('_') and callable(getattr(self.builtins, name)):
                names.add(name)
        
        return names 
    
    def get_type_name(self, val):
        if isinstance(val, str):
            return "STR"
        # BOOL harus dicek SEBELUM int (bool subclass int di Python)
        if isinstance(val, bool):
            return "BOOL"
        if isinstance(val, int):
            return "INT"
        if isinstance(val, float):
            return "NUM"
        if isinstance(val, list):
            return "LIST"
        if isinstance(val, dict):
            return "DICT"
        if val is None:
            return "NULL"
        return "UNKNOWN"
    
    def is_type_match(self, expected, actual):
        if expected == actual:
            return True
        # NUM menerima INT dan NUM
        if expected == "NUM" and actual in ("INT", "NUM"):
            return True
        # BOOL adalah subclass int di Python — jangan sampai INT nerima BOOL
        if expected == "INT" and actual == "INT":
            return True
        # LIST
        if expected == "LIST" and actual == "LIST":
            return True
        # STR
        if expected == "STR" and actual == "STR":
            return True
        # BOOL
        if expected == "BOOL" and actual == "BOOL":
            return True
        return False
    
    def push_scope(self, initial=None):
        self.scope_stack.append(initial or {})
    
    def pop_scope(self):
        if self.scope_stack:
            return self.scope_stack.pop()
        return None
    
    def _resolve_class_ref(self, ref):
        if ref is None:
            return None
        if isinstance(ref, ClassDef):
            return ref
        if isinstance(ref, str):
            return self.classes.get(ref)
        if isinstance(ref, Attribute):
            obj = self.eval(ref.obj)
            from .module_loader import Module
            if isinstance(obj, Module):
                return obj.classes.get(ref.attr)
        return None
    
    def _find_method(self, class_def, name):
        cur = class_def
        while cur is not None:
            if not isinstance(cur, ClassDef):
                cur = self._resolve_class_ref(cur)
                continue
            for stmt in cur.body:
                if isinstance(stmt, FunctionDef) and stmt.name == name:
                    return stmt
            cur = cur.parent  # sudah ClassDef atau None
        return None
    
    def _call_method(self, instance, method_def, args):
        self.push_scope({})
        scope = self.current_scope()
        scope["SELF"] = instance
        scope["__CLASS__"] = getattr(method_def, 'owner_class', instance.class_def)
        # bind parameter 
        for i, param in enumerate(method_def.params):
            if i < len(args):
                scope[param.name] = args[i]
            elif param.default is not None:
                scope[param.name] = self.eval(param.default)
            else:
                self.pop_scope()
                raise AXMRuntimeError(f"Missing parameter '{param.name}' for method '{method_def.name}'")
        try:
            for stmt in method_def.body:
                result = self.execute_node(stmt)
                if isinstance(result, ReturnSignal):
                    return result.value
            return None
        finally:
            self.pop_scope()
            
    
    def current_scope(self):
        return self.scope_stack[-1] if self.scope_stack else None
    
    def _invoke_user_function(self, name, funcdef, args):
        self.push_scope({})
        func_scope = self.current_scope()
        for i, param in enumerate(funcdef.params):
            if i < len(args):
                arg_value = args[i]
                if param.param_type:
                    expected_type = param.param_type
                    actual_type = self.get_type_name(arg_value)
                    if not self.is_type_match(expected_type, actual_type):
                        self.pop_scope()
                        raise AXMRuntimeError(
                            f"Parameter '{param.name}' expects {expected_type}, got {actual_type}"
                        )
                func_scope[param.name] = arg_value
            elif param.default is not None:
                func_scope[param.name] = self.eval(param.default)
            else:
                self.pop_scope()
                raise AXMRuntimeError(
                    f"Missing required parameter '{param.name}' for function '{name}'"
                )
        try:
            for stmt in funcdef.body:
                result = self.execute_node(stmt)
                if isinstance(result, ReturnSignal):
                    return result.value
        finally:
            self.pop_scope()
        return None
    
    def load(self, ast):
        self.program = ast 
        self.pc = 0
    
    def shutdown(self):
        """Cleanup resource runtime"""
        if hasattr(self, "memory") and self.memory is not None:
            self.memory.free_all()

    # =========================
    # EXPRESSION EVALUATOR
    # =========================
    def eval(self, expr):
        if isinstance(expr, Number):
            return expr.value 
        elif isinstance(expr, String):
            return expr.value 
        elif isinstance(expr, Boolean):
            return expr.value 
        elif isinstance(expr, Null):
            return None
        elif isinstance(expr, NewExpr):
            # resolve class 
            if isinstance(expr.class_name, str):
                class_def = self.classes.get(expr.class_name)
            else:
                # Attribute: module.Class
                obj = self.eval(expr.class_name.obj)
                from .module_loader import Module
                if isinstance(obj, Module):
                    class_def = obj.classes.get(expr.class_name.attr)
                else:
                    class_def = None
            if class_def is None:
                raise AXMRuntimeError(f"Class '{expr.class_name}' not found")
            
            instance = Instance(class_def)
            
            # deep copy default attrs from class and its parents
            import copy
            chain = []
            cur = class_def
            while cur is not None:
                if not isinstance(cur, ClassDef):
                    cur = self._resolve_class_ref(cur)
                    continue
                chain.append(cur)
                cur = cur.parent
            for cd in reversed(chain):
                for stmt in cd.body:
                    if isinstance(stmt, Var):
                        val = self.eval(stmt.value)
                        instance.attrs[stmt.name] = copy.deepcopy(val)
            
            # Call __init__ if exist
            init_method = self._find_method(class_def, "__init__")
            if init_method:
                args = [self.eval(a) for a in expr.args]
                self._call_method(instance, init_method, args)
            
            return instance
        
        elif isinstance(expr, SelfExpr):
            # SELF only valid inside method
            if not self.scope_stack:
                raise AXMRuntimeError("SELF used outside method")
            for scope in reversed(self.scope_stack):
                if "SELF" in scope:
                    return scope["SELF"]
            raise AXMRuntimeError("SELF not found in scope")
            
        elif isinstance(expr, SuperExpr):
            if not self.scope_stack:
                raise AXMRuntimeError("SUPER used outside method")
            for scope in reversed(self.scope_stack):
                if "SELF" in scope:
                    instance = scope["SELF"]
                    owner_class = scope.get("__CLASS__")
                    if owner_class is None or owner_class.parent is None:
                        raise AXMRuntimeError("SUPER used in class without parent")
                    return SuperProxy(instance, owner_class.parent, self)
            raise AXMRuntimeError("SUPER not found in scope")
            
        elif isinstance(expr, Variable):
            return self.lookup(expr.name)
        
        elif isinstance(expr, FuncPtr):
            func_name = expr.func_name
            if hasattr(self.builtins, func_name) and callable(getattr(self.builtins, func_name)) and func_name not in self.functions:
                raise AXMRuntimeError(f"Function pointers cannot target builtin function '{func_name}'")
            func_def = self.functions.get(func_name)
            if not isinstance(func_def, FunctionDef):
                raise AXMRuntimeError(f"Function '{func_name}' not defined")
            return FuncPtrValue(func_name, func_def, self)
        
        elif isinstance(expr, CallExpr):
            target_val = self.eval(expr.callee)
            if not isinstance(target_val, FuncPtrValue):
                raise AXMRuntimeError(f"Target is not a function pointer: {type(target_val).__name__}")
            arg_vals = [self.eval(a) for a in expr.args]
            return self._invoke_user_function(target_val.func_name, target_val.func_def, arg_vals)
                
        elif isinstance(expr, EntityRef):
            return self.get_entity(expr.name)
        
        elif isinstance(expr, Attribute):            
            obj = self.eval(expr.obj)
            attr_name = expr.attr
            
            # Built-in type methods
            for type_, names in self.TYPE_METHODS.items():
                if isinstance(obj, type_) and attr_name in names:
                    if isinstance(obj, dict) and attr_name in obj:
                        break # dict key wins over method name 
                    builtin = getattr(self.builtins, attr_name)
                    return lambda *args: builtin(obj, *args)
            
            # Dict attribute access (player.name -> player["name"])
            if isinstance(obj, dict):
                if attr_name not in obj:
                    raise AXMRuntimeError(f"Dict key '{attr_name}' not found")
                return obj[attr_name]
            
            if isinstance(obj, Instance):
                if attr_name in obj.attrs:
                    return obj.attrs[attr_name]
                # search method
                method = self._find_method(obj.class_def, attr_name)
                if method:
                    return BoundMethod(obj, method, self)
                raise AXMRuntimeError(f"Instance of '{obj.class_def.name}' has no attribute '{attr_name}'")
                
            # SuperProxy handling
            if isinstance(obj, SuperProxy):
                method = self._find_method(obj.parent_class, attr_name)
                if method:
                    return BoundMethod(obj.instance, method, self)
                raise AXMRuntimeError(f"Parent class has no attribute '{attr_name}'")
            
            # Module handling
            from .module_loader import Module, BoundModuleFunction 
            if isinstance(obj, Module):
                if attr_name in obj.globals:
                    return obj.globals[attr_name]
                if attr_name in obj.functions:
                    return BoundModuleFunction(obj, attr_name, self)
                raise AXMRuntimeError(f"Module '{obj.name}' has no attribute '{attr_name}'")
            
            # Entity handling 
            from engine.Entity import Entity 
            if not isinstance(obj, Entity):
                obj_name = getattr(expr.obj, 'name', '?')
                raise AXMRuntimeError(
                    f"'{obj_name}' is not an entity. Use @{obj_name}"
                )
            
            if not hasattr(obj, attr_name):
                raise AXMRuntimeError(
                    f"Entity '{obj.name}' has no attribute '{attr_name}'"
                )
            
            value = getattr(obj, attr_name)
            return value 
    
        elif isinstance(expr, BinaryOp):
            left = self.eval(expr.left)
            right = self.eval(expr.right)
            op = expr.op 
        
            if op == "+":
                return left + right 
            elif op == "-":
                return left - right 
            elif op == "*":
                return left * right 
            elif op == "**":
                return left ** right
            elif op == "%":
                if right == 0:
                    raise AXMRuntimeError("Modulo by zero")
                return left % right
            elif op == "/":
                if right == 0:
                    raise AXMRuntimeError("Division by zero")
                return left / right 
            elif op == "==":
                return left == right 
            elif op == ">":
                return left > right 
            elif op == "<":
                return left < right 
            elif op == "!=":
                return left != right 
            elif op == ">=":
                return left >= right 
            elif op == "<=":
                return left <= right
            elif op == ".&":
                if not isinstance(left, int) or isinstance(left, bool) or not isinstance(right, int) or isinstance(right, bool):
                    raise AXMRuntimeError("Bitwise '.&' requires integer operands")
                return left & right 
            elif op == ".|":
                if not isinstance(left, int) or isinstance(left, bool) or not isinstance(right, int) or isinstance(right, bool):
                    raise AXMRuntimeError("Bitwise '.|' requires integer operands")
                return left | right 
            elif op == ".^":
                if not isinstance(left, int) or isinstance(left, bool) or not isinstance(right, int) or isinstance(right, bool):
                    raise AXMRuntimeError("Bitwise '.^' requires integer operands")
                return left ^ right 
            elif op == "<<":
                if not isinstance(left, int) or isinstance(left, bool) or not isinstance(right, int) or isinstance(right, bool):
                    raise AXMRuntimeError("Bitwise '<<' requires integer operands")
                if right < 0:
                    raise AXMRuntimeError("Shift count cannot be negative")
                return left << right 
            elif op == ">>":
                if not isinstance(left, int) or isinstance(left, bool) or not isinstance(right, int) or isinstance(right, bool):
                    raise AXMRuntimeError("Bitwise '>>' requires integer operands")
                if right < 0:
                    raise AXMRuntimeError("Shift count cannot be negative")
                return left >> right
            else:
                raise AXMRuntimeError(f"Unsupported operator: {op}")
        
        elif isinstance(expr, LogicalOp):
            # NOT — unary, tidak short-circuit
            if expr.op == "NOT":
                return not bool(self.eval(expr.left))

            # AND / OR — short-circuit, jangan eval right kalau tidak perlu
            left = self.eval(expr.left)

            if expr.op == "AND":
                if not self.is_truthy(left):
                    return False
                return self.is_truthy(self.eval(expr.right))

            if expr.op == "OR":
                if self.is_truthy(left):
                    return True
                return self.is_truthy(self.eval(expr.right))

            raise AXMRuntimeError(f"Unknown logical operator: {expr.op}")
        
        elif isinstance(expr, UnaryOp):
                operand = self.eval(expr.operand)
                if expr.op == "~":
                    if not isinstance(operand, int) or isinstance(operand, bool):
                        raise AXMRuntimeError("Bitwise '~' requires integer operand")
                    return ~operand
                raise AXMRuntimeError(f"Unsupported unary operator: {expr.op}")
        
        elif isinstance(expr, FunctionCall):
            return self.execute_node(expr)
            
        elif isinstance(expr, MethodCall):
            obj = self.eval(expr.obj)
            
            if isinstance(obj, Instance):
                method = self._find_method(obj.class_def, expr.method)
                if method is None:
                    raise AXMRuntimeError(f"Instance of '{obj.class_def.name}' has no method '{expr.method}'")
                args = [self.eval(a) for a in expr.args]
                return self._call_method(obj, method, args)
            if isinstance(obj, SuperProxy):
                method = self._find_method(obj.parent_class, expr.method)
                if method is None:
                    raise AXMRuntimeError(f"Parent class has no method '{expr.method}'")
                args = [self.eval(a) for a in expr.args]
                return self._call_method(obj.instance, method, args)
            
            # Module bound function
            from .module_loader import BoundModuleFunction
            if isinstance(obj, BoundModuleFunction):
                args = [self.eval(arg) for arg in expr.args]
                return obj.call(args)
            
            # bound method (from Attribute eval on Entity)
            if callable(obj) and not isinstance(obj, type):
                args = [self.eval(arg) for arg in expr.args]
                return obj(*args)
            
            method_name = expr.method 
            args = [self.eval(arg) for arg in expr.args]
            
            if not hasattr(obj, method_name):
                raise AXMRuntimeError(f"'{type(obj).__name__}' has no method '{method_name}'")
            
            method = getattr(obj, method_name)
            if not callable(method):
                raise AXMRuntimeError(f"'{method_name}' is not callable")
            
            return method(*args)
            
        elif isinstance(expr, ListLiteral):
            return [self.eval(e) for e in expr.elements]
        elif isinstance(expr, DictLiteral):
            result = {}
            for key_expr, value_expr in expr.pairs:
                key = self.eval(key_expr)
                value = self.eval(value_expr)
                result[key] = value 
            return result
        elif isinstance(expr, IndexAccess):
            target = self.eval(expr.target)
            index = self.eval(expr.index)
            
            # Dict indexing (any key type)
            if isinstance(target, dict):
                if index not in target:
                    raise AXMRuntimeError(f"Dict key '{index}' not found")
                return target[index]
            
            # instance attribute indexing (dynamic getattr)
            if isinstance(target, Instance):
                if isinstance(index, str):
                    if index in target.attrs:
                        return target.attrs[index]
                    method = self._find_method(target.class_def, index)
                    if method:
                        return BoundMethod(target, method, self)
                    raise AXMRuntimeError(f"Instance of '{target.class_def.name}' has no attribute '{index}'")
                raise AXMRuntimeError(f"Instance index must be string, got {type(index).__name__}")
            
            if not isinstance(index, int):
                raise AXMRuntimeError(f"Index must be integer, got {type(index).__name__}")
            
            # Support string indexing 
            if isinstance(target, str):
                try:
                    return target[index] 
                except IndexError:
                    raise AXMRuntimeError(f"String index {index} out of range (length {len(target)})")
           
            # Support list indexing 
            if isinstance(target, list):
                try:
                    return target[index]
                except IndexError:
                    raise AXMRuntimeError(f"List index {index} out of range (length {len(target)})")
            
            raise AXMRuntimeError(f"Cannot index type: {type(target).__name__}")
        
        elif isinstance(expr, SliceAccess):
            target = self.eval(expr.target)
            start = self.eval(expr.start) if expr.start is not None else None
            end = self.eval(expr.end) if expr.end is not None else None
            
            if start is not None and (not isinstance(start, int) or isinstance(start, bool)):
                raise AXMRuntimeError(f"Slice start must be integer, got {type(start).__name__}")
            if end is not None and (not isinstance(end, int) or isinstance(end, bool)):
                raise AXMRuntimeError(f"Slice end must be integer, got {type(end).__name__}")
            
            if isinstance(target, (bytearray, bytes, list, str)):
                return target[start:end]
            
            raise AXMRuntimeError(f"Cannot slice type: {type(target).__name__}")
        
        elif isinstance(expr, PipeExpr):
            piped_val = self.eval(expr.left)
            stage = expr.right 
            
            if isinstance(stage, FunctionCall):
                extra_args = [self.eval(a) for a in stage.args]
                all_args = [piped_val] + extra_args
                
                funcdef = self.functions.get(stage.name)
                if isinstance(funcdef, FunctionDef):
                    return self._invoke_user_function(stage.name, funcdef, all_args)
                
                try:
                    ptr_val = self.lookup(stage.name)
                except AXMRuntimeError:
                    ptr_val = None
                if isinstance(ptr_val, FuncPtrValue):
                    return self._invoke_user_function(ptr_val.func_name, ptr_val.func_def, all_args)
                
                builtinf = getattr(self.builtins, stage.name, None)
                if builtinf and callable(builtinf):
                    return builtinf(*all_args)
                
                raise AXMRuntimeError(f"Function '{stage.name}' not defined")
            
            if isinstance(stage, Variable):
                funcdef = self.functions.get(stage.name)
                if isinstance(funcdef, FunctionDef):
                    return self._invoke_user_function(stage.name, funcdef, [piped_val])
                
                try:
                    val = self.lookup(stage.name)
                except AXMRuntimeError:
                    val = None
                if isinstance(val, FuncPtrValue):
                    return self._invoke_user_function(val.func_name, val.func_def, [piped_val])
                
                builtinf = getattr(self.builtins, stage.name, None)
                if builtinf and callable(builtinf):
                    return builtinf(piped_val)
                
                raise AXMRuntimeError(f"Pipe target '{stage.name}' is not a callable function or pointer")
            
            if isinstance(stage, FuncPtr):
                ptr_val = self.eval(stage)
                return self._invoke_user_function(ptr_val.func_name, ptr_val.func_def, [piped_val])
            
            raise AXMRuntimeError(f"Invalid pipe stage: {type(stage).__name__}")
            
        else:
            raise AXMRuntimeError(f"Cannot evaluate expression: {expr}")
        

    # =========================
    # EXECUTION
    # =========================
    def execute(self, ast_nodes):
        self.program = ast_nodes
        self.pc = 0 
        self.running = True 
    
    def execute_block(self, body):
        for stmt in body:
            result = self.execute_node(stmt)
         
            if isinstance(result, Signal):
                return result 
                
        return None  
    
    def _execute_try_catch(self, node):
        """Execute TRY/CATCH/FINALLY
        
        - try_body executes; if it raises, catch_body runs with the error
        message bound to catch_var.
        - finally_body always runs (success or error).
        - If finally_body raises, that error propagates (overrides original).
        - ReturnSignal / BreakSignal / ContinueSignal bubble up normally.
        """
        caught_error = None
        result = None
        
        # --- TRY ---
        try:
            result = self.execute_block(node.try_body)
        except (AXMRuntimeError, RuntimeError, ImportError) as e:
            caught_error = e
            # Bind error msg to catch_var
            if node.catch_var is not None:
                self.push_scope({})
                try:
                    self.current_scope()[node.catch_var] = str(e)
                    result = self.execute_block(node.catch_body)
                finally:
                    self.pop_scope()
            # If no CATCH, error propagates (finally still runs below)
        finally:
            # --- FINALLY ---
            if node.finally_body:
                # Run finally, but PRESERVE result signal if try/catch returned one
                from .signals import Signal as _Signal
                finally_result = self.execute_block(node.finally_body)
                # Only override if finally produced a signal (return/break/continue)
                # OR if try/catch didn't produce one
                if isinstance(finally_result, _Signal):
                    result = finally_result
                elif result is None:
                    result = finally_result 
        
        # Re-raise if we caught but had no CATCH block
        if caught_error is not None and node.catch_var is None:
            raise caught_error 
        
        return result
    
    def tick(self, dt=0.0):
        if not self.running:
            return 
        
        if self.pc < len(self.program):
            self._run_program(dt)
        else:
            self.dt = dt
            self.events.emit("tick", dt)
        
        if not self.stopped:
            self.scheduler.update(dt)
            self.behaviors.update(dt)
        
        # After the script ends, keep looping only if a tick handler exists
        if self.pc >= len(self.program):
            has_handler = bool(self.events._listeners.get("tick"))
            has_task = bool(self.scheduler.tasks)
            has_behavior = self.behaviors.needs_loop()
            self.running = (has_handler or has_task or has_behavior) and not self.stopped
    
    def _run_program(self, dt):
        self.dt = dt 
        if not self.running:
            return
        
        while self.running and self.pc < len(self.program):
            node = self.program[self.pc]
            
            is_yield = isinstance(node, (Move, Damage, Heal))
            
            result = self.execute_node(node)
            
            if isinstance(result, ReturnSignal):
                raise AXMRuntimeError(
                            "RETURN used outside of a function. "
                            "RETURN is only allowed inside TASK/FUN."
                        )
            
            if isinstance(result, BreakSignal):
                self.pc += 1
                if self.pc >= len(self.program):
                    self.running = False
                return 
            
            self.pc += 1
            
            if self.pc >= len(self.program):
                self.running = False
                return
            
            if is_yield:
                return

    def execute_node(self, node):
        try:
            return self._execute_node(node)
        except (AXMRuntimeError, RuntimeError, TypeError, ValueError) as e:
            line = getattr(node, "line", None)
            if line and not getattr(e, "axm_line", None):
                e.axm_line = line
                e.args = (f"{e} (line {line})",)
            raise 
    
    def _execute_node(self, node):

        # SAY
        if isinstance(node, Say):
            value = self.eval(node.expr)
            text = self.axm_format_bool(value)
            self.builtins.SAY(text)

        # SAYF
        elif isinstance(node, SayF):
            text = ""
            for part in node.parts:
                val = self.eval(part)
                text += self.axm_format_bool(val)
            self.builtins.SAYF(text)

        # MOVE
        elif isinstance(node, Move):
            entity = self.eval(node.entity)
            
            from engine.Entity import Entity 
            if not isinstance(entity, Entity):
                raise AXMRuntimeError("MOVE target is not an entity. use @entity")
            
            amount = self.eval(node.amount)
            direction = self.eval(node.direction)
            self.builtins.MOVE(entity, amount, direction)

        # SLEEP
        elif isinstance(node, Sleep):
            if self.speculator.depth:
                raise AXMRuntimeError("SLEEP is not allowed inside SUPPOSE/ATTEMPT")
            duration = self.eval(node.duration)
            unit = self.eval(node.unit)
            
            if unit == "MS":
                seconds = duration / 1000
            elif unit == "SEC":
                seconds = duration 
            elif unit == "MINUTE":
                seconds = duration * 60 
            else:
                raise AXMRuntimeError(f"Invalid time unit: {unit}")
            
            if seconds > 0:
                deadline = time.perf_counter() + float(seconds)
                last = time.perf_counter()
                while  True:
                    now = time.perf_counter()
                    if now >= deadline:
                        break
                    step_dt = min(now - last, deadline - now, 0.1)
                    last = now 
                    if step_dt > 0:
                        self.dt = step_dt
                        if self.world is not None and hasattr(self.world, "tick"):
                            self.world.tick(step_dt)
                        self.scheduler.update(step_dt)
                        self.behaviors.update(step_dt)
                    time.sleep(min(0.02, max(0.0, deadline - now)))
                
        # DAMAGE
        elif isinstance(node, Damage):
            entity = self.eval(node.entity)
            amount = self.eval(node.amount)
            self.builtins.DAMAGE(entity, amount)
        
        # HEAL 
        elif isinstance(node, Heal):
            entity = self.eval(node.entity)
            amount = self.eval(node.amount)
            self.builtins.HEAL(entity, amount)

        # FOR
        elif isinstance(node, For):
            iterable = self.eval(node.times)
            
            if isinstance(iterable, bool):
                raise AXMRuntimeError("FOR loop requires int, list, or string, got BOOL")
            if isinstance(iterable, int):
                # FOR i IN 5 - range 0..4 
                items = range(iterable)
            elif isinstance(iterable, list):
                # FOR item IN [...] - snapshot biar aman kalau body mutate list
                items = list(iterable)
            elif isinstance(iterable, str):
                # FOR char IN "abc" - iterate string (immutable, aman)
                items = iterable
            else:
                raise AXMRuntimeError(f"FOR loop requires int, list, or string, got {type(iterable).__name__}")
            
            self.push_scope()
            
            try:
                for item in items:
                    self.current_scope()[node.var_name] = item 
                    
                    result = self.execute_block(node.body)
                    if isinstance(result, BreakSignal):
                        break 
                    if isinstance(result, ContinueSignal):
                        continue 
                    if isinstance(result, ReturnSignal):
                        return result
            finally:
                self.pop_scope()

        # VAR DECL
        elif isinstance(node, Var):
            value = self.eval(node.value)
            if self.scope_stack:
                self.current_scope()[node.name] = value 
            else:
                # Top-Level -> global 
                self.globals[node.name] = value 
        
        # Var Assignment 
        elif isinstance(node, Assignment):
            value = self.eval(node.value)
            
            # Index Assignment (list or dict)
            if isinstance(node.name, IndexAccess):
                target = self.eval(node.name.target)
                index = self.eval(node.name.index)
                
                # Dict assignment (any key type)
                if isinstance(target, dict):
                    target[index] = value 
                    return value
                
                # Instance attribute assignment (dynamic setattr)
                if isinstance(target, Instance):
                    if isinstance(index, str):
                        target.attrs[index] = value
                        return value
                    raise AXMRuntimeError(f"Instance index must be string, got {type(index).__name__}")
                
                if not isinstance(target, list):
                    raise AXMRuntimeError(f"Cannot assign to index of non-list: {type(target).__name__}")
                if not isinstance(index, int):
                    raise AXMRuntimeError(f"List index must be integer, got {type(index).__name__}")
                
                try:
                    target[index] = value 
                except IndexError:
                    raise AXMRuntimeError(f"List index {index} out of range (length {len(target)})")
                
                return value 
           
            # Dict/entity attribute assignment (obj.attr = value)
            elif isinstance(node.name, Attribute):
                obj = self.eval(node.name.obj)
                attr_name = node.name.attr 
                
                if isinstance(obj, Instance):
                    obj.attrs[attr_name] = value
                    return value
                
                # Dict attribute assignment
                if isinstance(obj, dict):
                    obj[attr_name] = value 
                    return value 
                
                # Entity attribute assignment
                from engine.Entity import Entity 
                if isinstance(obj, Entity):
                    if not hasattr(obj, attr_name):
                        raise AXMRuntimeError(
                            f"Entity '{obj.name}' has no attribute '{attr_name}'"
                        )
                    try:
                        setattr(obj, attr_name, value)
                    except AttributeError as e:
                        # Property read-only (mis. Entity.x, Entity.IsDead)
                        raise AXMRuntimeError(
                            f"Cannot assign to read-only attribute '{attr_name}' "
                            f"on entity '{obj.name}': {e}"
                        )
                    return value
                
                raise AXMRuntimeError(f"Cannot assign attribute to {type(obj).__name__}")
           
            # Regular assignment 
            elif isinstance(node.name, str):
                var_name = node.name
               
                found = False 
                for scope in reversed(self.scope_stack):
                    if var_name in scope:
                        scope[var_name] = value 
                        found = True 
                        break 
                        
                if not found:
                    # Check SELF
                    for scope in reversed(self.scope_stack):
                        if "SELF" in scope:
                            instance = scope["SELF"]
                            if var_name in instance.attrs:
                                instance.attrs[var_name] = value
                                found = True
                                break
               
                if not found:
                    if var_name in self.globals:
                        self.globals[var_name] = value 
                    else:
                        raise AXMRuntimeError(f"Undefined variable '{var_name}'")
               
                return value 
           
            else:
                raise AXMRuntimeError(f"Invalid assignment target: {type(node.name).__name__}")
           
        # FunctionDef
        elif isinstance(node, FunctionDef):
            # Save func def
            self.functions[node.name] = node 
        
        # FunctionCall
        elif isinstance(node, FunctionCall):
            # 1) user-defined function
            funcdef = self.functions.get(node.name)
            if isinstance(funcdef, FunctionDef):
                args = [self.eval(arg) for arg in node.args]
                return self._invoke_user_function(node.name, funcdef, args)
            
            # 2) function pointer stored in var/scope
            try:
                ptr_val = self.lookup(node.name)
            except AXMRuntimeError:
                ptr_val = None
            if isinstance(ptr_val, FuncPtrValue):
                args = [self.eval(arg) for arg in node.args]
                return self._invoke_user_function(ptr_val.func_name, ptr_val.func_def, args)
            
            # 3) builtin
            builtinf = getattr(self.builtins, node.name, None)
            if builtinf and callable(builtinf):
                args = [self.eval(arg) for arg in node.args]
                return builtinf(*args)
            
            # 4) SELF method
            for scope in reversed(self.scope_stack):
                if "SELF" in scope:
                    instance = scope["SELF"]
                    method = self._find_method(instance.class_def, node.name)
                    if method:
                        args = [self.eval(arg) for arg in node.args]
                        return self._call_method(instance, method, args)
                    break
            
            # 5) error + suggestion
            all_names = self._get_all_variable_name()
            suggestion = self._closest_match(node.name, all_names)
            if suggestion:
                raise AXMRuntimeError(
                    f"Function '{node.name}' not defined. Did you mean '{suggestion}'?"
                )
            raise AXMRuntimeError(f"Function '{node.name}' not defined")
        
        # MethodCall
        elif isinstance(node, MethodCall):
            return self.eval(node)
                    
        elif isinstance(node, Return):
            value = self.eval(node.value) if node.value else None 
            return ReturnSignal(value)

        # BREAK
        elif isinstance(node, Break):
            return BreakSignal()
        
        # CONTINUE
        elif isinstance(node, Continue):
            return ContinueSignal()
        
        # IF
        elif isinstance(node, If):
            # IF 
            if self.is_truthy(self.eval(node.condition)):
                self.push_scope({})
                try:
                    result = self.execute_block(node.body)
                    if isinstance(result, Signal):
                        return result 
                finally:
                    self.pop_scope()
                return None
            
            # ELIF(s)
            for elif_cond, elif_body in node.elifs:
                if self.is_truthy(self.eval(elif_cond)):
                    self.push_scope({})
                    try:
                        result = self.execute_block(elif_body)
                        if isinstance(result, Signal):
                            return result 
                    finally:
                        self.pop_scope()
                    return None 
            
            # ELSE 
            if node.else_body:
                self.push_scope({})
                try:
                    result = self.execute_block(node.else_body)
                    if isinstance(result, Signal):
                        return result
                finally:
                    self.pop_scope()
        
        elif isinstance(node, TryCatch):
            return self._execute_try_catch(node)
        
        elif isinstance(node, Suppose):
            self.speculator.suppose(node)
        
        elif isinstance(node, Attempt):
            self.speculator.attempt(node)

        elif isinstance(node, Switch):
            subject_val = self.eval(node.subject)
            matched = False
            for case_expr, body in node.cases:
                case_val = self.eval(case_expr)
                if subject_val == case_val:
                    matched = True
                    self.push_scope({})
                    try:
                        result = self.execute_block(body)
                        if isinstance(result, Signal):
                            return result
                    finally:
                        self.pop_scope()
                    break
            if not matched and node.default_body is not None:
                self.push_scope({})
                try:
                    result = self.execute_block(node.default_body)
                    if isinstance(result, Signal):
                        return result
                finally:
                    self.pop_scope()
            return None
        
        elif isinstance(node, Import):
            # Pass current module base_dir (for nested imports)
            base_dir = self.module_loader.current_base_dir()
            module = self.module_loader.load(node.path, base_dir=base_dir)
            module_name = node.path.replace(".axc", "").split("/")[-1].split("\\")[-1]
            self.globals[module_name] = module 
            
            # register classes (error on collision unless allowed)
            allow_collision = getattr(self.world, "config", {}).get(
                "ALLOW_CLASS_COLLISION", False
            )
            for cls_name, cls_def in module.classes.items():
                if cls_name in self.classes:
                    if allow_collision:
                        # Skip with warning
                        print(
                            f"[AXIOM WARNING] Class '{cls_name}' already "
                            f"defined (module '{module_name}'); skipping."
                        )
                        continue
                    raise AXMRuntimeError(
                        f"Class '{cls_name}' already defined "
                        f"(collision from module '{module_name}'). "
                        f"Set ALLOW_CLASS_COLLISION=true in config to skip."
                    )
                self.classes[cls_name] = cls_def
        
        elif isinstance(node, ClassDef):
            # Resolve parent to ClassDef reference
            if node.parent is not None:
                resolved = self._resolve_class_ref(node.parent)
                if resolved is None:
                    raise AXMRuntimeError(f"Parent class '{node.parent}' not found")
                node.parent = resolved
            # Save owner_class for every method
            for stmt in node.body:
                if isinstance(stmt, FunctionDef):
                    stmt.owner_class = node
            self.classes[node.name] = node
        
        # WHILE
        elif isinstance(node, While):
            MAX_ITERATIONS = getattr(self, 'max_while_iterations', 10000)
            iteration = 0
            
            while self.is_truthy(self.eval(node.condition)):
                if iteration >= MAX_ITERATIONS:
                    raise AXMRuntimeError(
                        f"While loop exceeded {MAX_ITERATIONS} iterations (possible infinite loop). "
                        f"Check your condition or add BREAK."
                    )
                    
                self.push_scope({})
                try:
                    result = self.execute_block(node.body)
                finally:
                    self.pop_scope()

                if isinstance(result, BreakSignal):
                    break
                    
                if isinstance(result, ContinueSignal):
                    iteration += 1
                    
                    continue

                if isinstance(result, ReturnSignal):
                    return result
                
                iteration += 1

            return None
