# axm/builtins.py
import sys 
import os 

import time 
import re 
import math 
import random 
import struct

class Builtins:
    def __init__(self, runtime):
        self.runtime = runtime
        self.world = runtime.world
    
    DIR_MAP = {
        "W": (0, 1, 0),    # Up
        "A": (-1, 0, 0),   # Left
        "S": (0, -1, 0),   # Down
        "D": (1, 0, 0),    # Right
    
        "UP": (0, 1, 0),
        "DOWN": (0, -1, 0),
        "LEFT": (-1, 0, 0),
        "RIGHT": (1, 0, 0),
    
        "NORTH": (0, 1, 0),
        "SOUTH": (0, -1, 0),
        "WEST": (-1, 0, 0),
        "EAST": (1, 0, 0),
    
        "TOP": (0, 0, 1),
        "BOTTOM": (0, 0, -1),
        "UP_Z": (0, 0, 1),
        "DOWN_Z": (0, 0, -1),
    
        "ARROW_UP": (0, 1, 0),
        "ARROW_DOWN": (0, -1, 0),
        "ARROW_LEFT": (-1, 0, 0),
        "ARROW_RIGHT": (1, 0, 0),
}

    # =========================
    # OUTPUT
    # =========================
    def SAY(self, text):
        print(f"[AXIOM] {str(text)}")

    # SAYF
    def SAYF(self, text):
        # alias
        return self.SAY(text)

    # =========================
    # ENTITY ACTIONS
    # =========================
    def MOVE(self, entity, steps, direction):
        # Validate
        if not isinstance(steps, (int, float)):
            raise RuntimeError("MOVE Steps must be number")
        if not isinstance(direction, str):
            raise RuntimeError("MOVE direction must be string")
        if not hasattr(entity, "vx") or not hasattr(entity, "vy"):
            raise RuntimeError("MOVE target is not entity")
        
        dir_key = direction.upper()
        
        if dir_key not in self.DIR_MAP:
            raise RuntimeError(f"Unknown direction: {direction}")
        
        dx, dy, dz = self.DIR_MAP[dir_key]
        
        entity.vx = dx * steps 
        entity.vy = dy * steps 
        entity.vz = dz * steps 
        
        entity._last_move = {"direction": dir_key, "steps": steps}
        
        return True

    def DAMAGE(self, entity, amount):
        if not isinstance(amount, (int, float)):
            raise RuntimeError(f"DAMAGE amount must be number, got {type(amount).__name__}")
        
        if not hasattr(entity, 'health'):
            raise RuntimeError(f"Expected Entity object, got {type(entity).__name__}")
        
        old_health = entity.health
        entity.damage(amount)
        return entity.health
    
    def HEAL(self, entity, amount):
        # Validate 
        if not isinstance(amount, (int, float)):
            raise RuntimeError(f"HEAL amount must be number, got {type(amount).__name__}")
        
        if amount < 0:
            raise RuntimeError(f"HEAL amount must be positive, got {amount}")
        
        from engine.Entity import Entity 
        if not isinstance(entity, Entity):
            raise RuntimeError(f"HEAL target is not Entity, got {type(entity).__name__}")
        
        # Pakai Entity.heal() — sudah clamp ke max_health
        return entity.heal(amount)
   
       # =========================
    # ENTITY RUNTIME API
    # =========================

    def SPAWN(self, name, role, health, x, y, z=0):
        if not isinstance(name, str) or not name:
            raise RuntimeError(f"SPAWN: name must be non-empty STR, got {type(name).__name__}")
        if not isinstance(role, str) or not role:
            raise RuntimeError(f"SPAWN: role must be non-empty STR, got {type(role).__name__}")
        if not isinstance(health, (int, float)) or isinstance(health, bool):
            raise RuntimeError(f"SPAWN: health must be numeric, got {type(health).__name__}")
        if not isinstance(x, (int, float)) or isinstance(x, bool):
            raise RuntimeError(f"SPAWN: x must be numeric, got {type(x).__name__}")
        if not isinstance(y, (int, float)) or isinstance(y, bool):
            raise RuntimeError(f"SPAWN: y must be numeric, got {type(y).__name__}")
        if not isinstance(z, (int, float)) or isinstance(z, bool):
            raise RuntimeError(f"SPAWN: z must be numeric, got {type(z).__name__}")
        if health <= 0:
            raise RuntimeError(f"SPAWN: health must be > 0, got {health}")

        entity = self.world.add_entity(name, role, health, x, y, z)
        return entity

    def DESPAWN(self, entity):
        from engine.Entity import Entity
        if not isinstance(entity, Entity):
            raise RuntimeError(f"DESPAWN: target must be Entity, got {type(entity).__name__}")
        self.world.remove_entity(entity.id)
        return True

    def GET_ENTITY(self, name):
        if not isinstance(name, str):
            raise RuntimeError(f"GET_ENTITY: name must be STR, got {type(name).__name__}")
        return self.world.get_entity_by_name(name) 

    def ENTITIES(self):
        return list(self.world.get_entities())

    def ENTITIES_BY_ROLE(self, role):
        if not isinstance(role, str):
            raise RuntimeError(f"ENTITIES_BY_ROLE: role must be STR, got {type(role).__name__}")
        return list(self.world.get_entities_by_role(role))

    def ENTITIES_IN_RADIUS(self, x, y, r):
        if not isinstance(x, (int, float)) or isinstance(x, bool):
            raise RuntimeError(f"ENTITIES_IN_RADIUS: x must be numeric")
        if not isinstance(y, (int, float)) or isinstance(y, bool):
            raise RuntimeError(f"ENTITIES_IN_RADIUS: y must be numeric")
        if not isinstance(r, (int, float)) or isinstance(r, bool) or r < 0:
            raise RuntimeError(f"ENTITIES_IN_RADIUS: r must be numeric >= 0")
        return list(self.world.get_entities_in_radius(x, y, r))

    def NEAREST_ENTITY(self, x, y):
        if not isinstance(x, (int, float)) or isinstance(x, bool):
            raise RuntimeError(f"NEAREST_ENTITY: x must be numeric")
        if not isinstance(y, (int, float)) or isinstance(y, bool):
            raise RuntimeError(f"NEAREST_ENTITY: y must be numeric")
        return self.world.get_nearest_entity(x, y)  # None → NULL

    def COUNT_ROLE(self, role):
        if not isinstance(role, str):
            raise RuntimeError(f"COUNT_ROLE: role must be STR, got {type(role).__name__}")
        return self.world.count_by_role(role)

    def WORLD_SIZE(self):
        return self.world.size()

    # =========================
    # INPUT & JSON
    # =========================

    def INPUT(self, prompt=None):
        if prompt is not None:
            if not isinstance(prompt, str):
                raise RuntimeError(f"INPUT: prompt must be STR, got {type(prompt).__name__}")
            try:
                return input(prompt)
            except EOFError:
                return ""
        try:
            return input()
        except EOFError:
            return ""

    def JSON_PARSE(self, text):
        import json
        if not isinstance(text, str):
            raise RuntimeError(f"JSON_PARSE: text must be STR, got {type(text).__name__}")
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            raise RuntimeError(f"JSON_PARSE: invalid JSON at line {e.lineno} col {e.colno}: {e.msg}")

    def JSON_STRINGIFY(self, value, indent=None):
        import json
        if indent is not None:
            if not isinstance(indent, int) or isinstance(indent, bool) or indent < 0:
                raise RuntimeError(f"JSON_STRINGIFY: indent must be INT >= 0")
        try:
            return json.dumps(value, indent=indent, ensure_ascii=False)
        except (TypeError, ValueError) as e:
            raise RuntimeError(f"JSON_STRINGIFY: cannot serialize: {e}")
   
   
    # SPECIALS FUNCTION 
    def ENABLE_ANSI(self):
        """
        Enable ANSI escape sequences on Windows terminal.
        Returns True on success.
        """
        import os
        import sys
        
        if os.name == 'nt':
            # Windows 10+ supports ANSI via virtual terminal processing
            try:
                import ctypes
                kernel32 = ctypes.windll.kernel32
                # Enable ENABLE_VIRTUAL_TERMINAL_PROCESSING (0x0004) on stdout handle
                handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
                mode = ctypes.c_uint32()
                if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                    kernel32.SetConsoleMode(handle, mode.value | 0x0004)
            except Exception:
                pass
        
        # Ensure stdout uses UTF-8 (Python 3.7+)
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except Exception:
            pass
        
        return True
    
    # OUTPUT (RAW)
    def PRINT_RAW(self, text=""):
        """Print without [AXIOM] prefix and without trailing newline
        Use \\n in text for newlines.
        """
        print(str(text), end="", flush=True)
        return None
    
    def PRINT(self, text=""):
        """Print without [AXIOM] prefix, with trailing newline"""
        print(str(text), flush=True)
        return None
    
    # GAME CLOCK
    def WORLD_TIME(self):
        """Game time in seconds (accumulated dt since start)"""
        if self.world is None:
            return 0.0
        return float(getattr(self.world, "game_time", 0.0))
    
    def WORLD_TICK(self):
        """Number of ticks elapsed since start"""
        if self.world is None:
            return 0
        return int(getattr(self.world, "tick_count", 0))
    
    def ON(self, event_name, handler):
        if not isinstance(event_name, str) or not event_name:
            raise RuntimeError("ON: event_name must be a non-empty string")
        
        if isinstance(handler, str):
            callback = lambda payload, fn=handler: self.runtime.call_function(fn, [payload])
        elif callable(handler):
            callback = lambda payload, cb=handler: cb(payload)
        else:
            raise RuntimeError(
                f"ON: handler must be function name or callable, got {type(handler).__name__}"
            )
        
        self.runtime.events.on(event_name, callback)
        return True
    
    # GAME LOOP
    def ATTACH(self, entity, instance):
        self.runtime.behaviors.attach(entity, instance)
        return True

    def START(self, name, *args):
        if not isinstance(name, str):
            raise RuntimeError("START: function name must be a string")
        self.runtime.scheduler.start(name, list(args))
        return True
    
    def STOP(self):
        self.runtime.stopped = True
        self.runtime.running = False
        return True
    
    # LISTS OPERATIONS 
    def LEN(self, obj):
        if hasattr(obj, 'value'):
            obj = obj.value
    
        # Check supported data type
        if isinstance(obj, (list, str, dict, bytearray, bytes)):
            return len(obj)
        else:
            raise RuntimeError(f"LEN: expected list or string, got {type(obj).__name__}")
    def APPEND(self, lst, item):
        if not isinstance(lst, list):
            raise RuntimeError(f"APPEND: expected list, got {type(lst).__name__}")
        lst.append(item)
        return lst 
    def POP(self, lst, idx=-1):
        if not isinstance(lst, list):
            raise RuntimeError(f"POP: expected list, got {type(lst).__name__}")
        try:
            return lst.pop(idx)
        except IndexError:
            raise RuntimeError(f"POP: index {idx} out of range")
    def REMOVE(self, lst, item):
        if not isinstance(lst, list):
            raise RuntimeError(f"REMOVE: expected list, got {type(lst).__name__}")
        try:
            lst.remove(item)
            return True 
        except ValueError:
            return False 
    def INSERT(self, lst, idx, item):
        if not isinstance(lst, list):
            raise RuntimeError(f"INSERT: expected list, got {type(lst).__name__}")
        lst.insert(idx, item)
        return lst 
    def SORT(self, lst, reverse=False):
        if not isinstance(lst, list):
            raise RuntimeError(f"SORT: expected list, got {type(lst).__name__}")
        try:
            lst.sort(reverse=reverse)
            return lst 
        except TypeError as e:
            raise RuntimeError(f"SORT: cannot sort list - {e}")
    def CONTAINS(self, lst, item):
        if not isinstance(lst, list):
            raise RuntimeError(f"CONTAINS: expected list, got {type(lst).__name__}")
        return item in lst 
    def INDEX_OF(self, lst, item):
        if not isinstance(lst, list):
            raise RuntimeError(f"INDEX_OF: expected list, got {type(lst).__name__}")
        try:
            return lst.index(item)
        except ValueError:
            return -1
    def SPLIT(self, t, delimeter=None):
        if not isinstance(t, str):
            raise RuntimeError(f"SPLIT: Expected string, got {type(t).__name__}")
        if delimeter is None:
            return t.split()
        return t.split(delimeter)
   
    # DICT OPERATIONS 
    def HAS_KEY(self, d, key):
        if not isinstance(d, dict):
            raise RuntimeError(f"HAS_KEY: expected dict, got {type(d).__name__}")
        return key in d
    
    def GET_KEY(self, d, key, default=None):
        if not isinstance(d, dict):
            raise RuntimeError(f"GET_KEY: expected dict, got {type(d).__name__}")
        return d.get(key, default)

    def SET_KEY(self, d, key, value):
        if not isinstance(d, dict):
            raise RuntimeError(f"SET_KEY: expected dict, got {type(d).__name__}")
        d[key] = value
        return d

    def DELETE_KEY(self, d, key):
        if not isinstance(d, dict):
            raise RuntimeError(f"DELETE_KEY: expected dict, got {type(d).__name__}")
        if key in d:
            del d[key]
            return True
        return False

    def KEYS(self, d):
        if not isinstance(d, dict):
            raise RuntimeError(f"KEYS: expected dict, got {type(d).__name__}")
        return list(d.keys())

    def VALUES(self, d):
        if not isinstance(d, dict):
            raise RuntimeError(f"VALUES: expected dict, got {type(d).__name__}")
        return list(d.values())

    def MERGE(self, d1, d2):
        if not isinstance(d1, dict) or not isinstance(d2, dict):
            raise RuntimeError(f"MERGE: expected dicts, got {type(d1).__name__}, {type(d2).__name__}")
        result = d1.copy()
        result.update(d2)
        return result

    def CLEAR(self, d):
        if not isinstance(d, dict):
            raise RuntimeError(f"CLEAR: expected dict, got {type(d).__name__}")
        d.clear()
        return d
        
    # STRING METHODS 
    def UPPER(self, s):
        if not isinstance(s, str):
            raise RuntimeError(f"UPPER: expected string, got {type(s).__name__}")
        return s.upper()
    def LOWER(self, s):
        if not isinstance(s, str):
            raise RuntimeError(f"LOWER: expected string, got {type(s).__name__}")
        return s.lower()
    def TRIM(self, s):
        if not isinstance(s, str):
            raise RuntimeError(f"TRIM: expected string, got {type(s).__name__}")
        return s.strip()
    def REPLACE(self, s, old, new):
        if not isinstance(s, str):
            raise RuntimeError(f"REPLACE: expected string, got {type(s).__name__}")
        if not isinstance(old, str):
            raise RuntimeError(f"REPLACE: old must be string, got {type(old).__name__}")
        if not isinstance(new, str):
            raise RuntimeError(f"REPLACE: new must be string, got {type(new).__name__}")
        return s.replace(old, new)
    
    # IS_[TYPE] OPERATIONS
    def IS_INT(self, dt):
        return isinstance(dt, int)
    def IS_STR(self, dt):
        return isinstance(dt, str)
    def IS_LIST(self, dt):
        return isinstance(dt, list)
    def IS_BOOL(self, dt):
        return isinstance(dt, bool)
    
    # STRING TO INT CONVERSION 
    def CINT(self, value):
        if isinstance(value, str):
            try:
                return int(value)
            except ValueError:
                raise RuntimeError(f"INT: Cannot convert '{value}' to integer")
        if isinstance(value, (int, float)):
            return int(value)
        raise RuntimeError(f"INT: Expected string or number, got {type(value).__name__}")
    def CSTR(self, value):
        return str(value)
    # Alias 
    def INT(self, value):
        return self.CINT(value)
    def STR(self, value):
        return self.CSTR(value)
    def BOOL(self, value):
        return bool(value)
    def LIST(self, *args):
        return list(args)
    def NUM(self, value):
        return float(value)
    def RANGE(self, *args):
        """RANGE(stop) / RANGE(start, stop) / RANGE(start, stop, step)

        Return list of integers (like Python's range(), but as a list).

        Examples:
          RANGE(5)         -> [0, 1, 2, 3, 4]
          RANGE(2, 7)      -> [2, 3, 4, 5, 6]
          RANGE(0, 10, 2)  -> [0, 2, 4, 6, 8]
          RANGE(10, 0, -2) -> [10, 8, 6, 4, 2]
          RANGE(5, 5)      -> []
        """
        n = len(args)
        if n == 1:
            start, stop, step = 0, args[0], 1
        elif n == 2:
            start, stop, step = args[0], args[1], 1
        elif n == 3:
            start, stop, step = args[0], args[1], args[2]
        else:
            raise RuntimeError(
                f"RANGE: expected 1-3 arguments, got {n}"
            )
        
        # Validate types (int only, not bool)
        for name, val in (("start", start), ("stop", stop), ("step", step)):
            if not isinstance(val, int) or isinstance(val, bool):
                raise RuntimeError(
                    f"RANGE: {name} must be INT, got {type(val).__name__}"
                )
        
        if step == 0:
            raise RuntimeError("RANGE: step cannot be zero")
        
        # Safety limit to prevent accidental huge allocations
        MAX_RANGE_SIZE = 1_000_000
        if step > 0:
            size = max(0, (stop - start + step - 1) // step)
        else:
            size = max(0, (start - stop - step - 1) // (-step))
        if size > MAX_RANGE_SIZE:
            raise RuntimeError(
                f"RANGE: size {size} exceeds limit {MAX_RANGE_SIZE}"
            )
        
        return list(range(start, stop, step))
    
    # MATH OPERATIONS
    def FLOOR(self, n):
        return math.floor(n)
    def CEIL(self, n):
        return math.ceil(n)
     
    def ROUND(self, n, decimals=0):
        return round(n, decimals)
    
    def ABS(self, n):
        return abs(n)
    
    def MIN(self, *args):
        if not args:
            raise RuntimeError("MIN: requires at least 1 argument")
        return min(args)
    def MAX(self, *args):
        if not args:
            raise RuntimeError("MAX: requires at least 1 argument")
        return max(args)
    
    def MID(self, n):
        return math.floor(n / 2)
    
    def POW(self, base, exponent):
        return base ** exponent
    
    def SQRT(self, n):
        if n<0:
            raise RuntimeError(f"SQRT: cannot calculate square root of negative numbers: {n}")
        return math.sqrt(n)
    
    def MOD(self, a,b):
        if b==0:
            raise RuntimeError("MOD: division by zero")
        
        return a % b
    
    def TIME(self):
        return time.time() * 1000
    
    def RAND(self, minv=0, maxv=100):
        return random.randint(minv, maxv)
    def RANDOM(self, minv=0, maxv=100):
        return self.RAND(minv, maxv)
    def RAND_FLOAT(self, minv=0.0, maxv=1.0):
        return random.uniform(minv, maxv)
    def RANDOM_FLOAT(self, minv=0.0, maxv=1.0):
        return self.RAND_FLOAT(minv, maxv)
    
    def SIN(self, n):
        return math.sin(n)
    def COS(self, n):
        return math.cos(n)
    def TAN(self, n):
        return math.tan(n)
    
    def LOG(self, n, base=10):
        if n<=0:
            raise RuntimeError(f"LOG: cannot calculate log of non-positive number: {n}")
        if base==10:
            return math.log10(n)
        return math.log(n, base)
    
    def LN(self, n):
        if n<=0:
            raise RuntimeError(f"LN: cannot calculate natural log of non-positive number: {n}")
        return math.log(n)
    
    def EXP(self, n):
        return math.exp(n)
    def CLAMP(self, n, minv, maxv):
        return max(minv, min(maxv, n))
    
    def SIGN(self, n):
        if n>0:
            return 1
        elif n<0:
            return -1
        return 0
    
    def ATAN2(self, y, x):
        return math.atan2(y, x)

    def ACOS(self, n):
        if n < -1 or n > 1:
            raise RuntimeError(f"ACOS: input must be in [-1, 1], got {n}")
        return math.acos(n)

    def ASIN(self, n):
        if n < -1 or n > 1:
            raise RuntimeError(f"ASIN: input must be in [-1, 1], got {n}")
        return math.asin(n)
    
    # -- FILE I/O ---
    def READ_BYTES(self, path):
        with open(str(path), "rb") as f:
            return bytearray(f.read())
    
    def WRITE_BYTES(self, path, buf):
        if not isinstance(buf, (bytearray, bytes)):
            raise TypeError(f"Expected byte buffer, got {type(buf).__name__}")
        with open(str(path), "wb") as f:
            written = f.write(buf)
        return written

    def READ_TEXT(self, path, encoding="utf-8"):
        with open(str(path), "r", encoding=encoding) as f:
            return f.read()

    def WRITE_TEXT(self, path, text, encoding="utf-8"):
        with open(str(path), "w", encoding=encoding) as f:
            return f.write(str(text))
    
    # --- BITWISE FUNCTION ---
    def BIT_AND(self, a, b):
        return int(a) & int(b)

    def BIT_OR(self, a, b):
        return int(a) | int(b)

    def BIT_XOR(self, a, b):
        return int(a) ^ int(b)

    def BIT_NOT(self, a, width=None):
        val = ~int(a)
        if width is not None:
            mask = (1 << int(width)) - 1
            return val & mask
        return val

    def SHL(self, a, n, width=None):
        shift = int(n)
        if shift < 0:
            raise ValueError("SHL shift count cannot be negative")
        val = int(a) << shift
        if width is not None:
            mask = (1 << int(width)) - 1
            return val & mask
        return val

    def SHR(self, a, n):
        shift = int(n)
        if shift < 0:
            raise ValueError("SHR shift count cannot be negative")
        return int(a) >> shift
    
    # --- BYTE BUFFER & U8 / U16 / U32 ---
    def BYTES(self, size):
        n = int(size)
        if n < 0:
            raise ValueError("BYTES size cannot be negative")
        return bytearray(n)
    
    def _check_buf_bounds(self, buf, addr, length):
        if not isinstance(buf, (bytearray, bytes)):
            raise TypeError(f"Expected byte buffer, got {type(buf).__name__}")
        idx = int(addr)
        if idx < 0 or idx + length > len(buf):
            raise IndexError(
                f"Buffer access out of bounds: addr={idx}, len={length}, buf_size={len(buf)}"
            )
        return idx 
    
    def READ_U8(self, buf, addr):
        idx = self._check_buf_bounds(buf, addr, 1)
        return buf[idx]
    
    def WRITE_U8(self, buf, addr, val):
        idx = self._check_buf_bounds(buf, addr, 1)
        buf[idx] = int(val) & 0xFF 
        return buf[idx]
    
    def READ_U16(self, buf, addr):
        idx = self._check_buf_bounds(buf, addr,  2)
        return struct.unpack_from("<H", buf, idx)[0]
    
    def WRITE_U16(self, buf, addr, val):
        idx = self._check_buf_bounds(buf, addr, 2)
        masked = int(val) & 0xFFFF
        struct.pack_into("<H", buf, idx, masked)
        return masked

    def READ_U32(self, buf, addr):
        idx = self._check_buf_bounds(buf, addr, 4)
        return struct.unpack_from("<I", buf, idx)[0]

    def WRITE_U32(self, buf, addr, val):
        idx = self._check_buf_bounds(buf, addr, 4)
        masked = int(val) & 0xFFFFFFFF
        struct.pack_into("<I", buf, idx, masked)
        return masked
    
    # =========================
    # MEMORY MANAGEMENT
    # =========================

    def _mem(self):
        """Ambil memory manager dari runtime."""
        mgr = getattr(self.runtime, "memory", None)
        if mgr is None:
            raise RuntimeError("Memory manager not initialized")
        return mgr

    def _mem_call(self, op, fn, *args):
        """Wrapper: translate MemoryError_ → RuntimeError dengan prefix op."""
        from .memory import MemoryError_
        try:
            return fn(*args)
        except MemoryError_ as e:
            raise RuntimeError(f"{op}: {e}") from e

    def ALLOC(self, size):
        return self._mem_call("ALLOC", self._mem().alloc, size)

    def FREE(self, handle):
        return self._mem_call("FREE", self._mem().free, handle)

    def MEM_READ(self, handle, offset):
        return self._mem_call("MEM_READ", self._mem().read_u8, handle, offset)

    def MEM_WRITE(self, handle, offset, value):
        return self._mem_call("MEM_WRITE", self._mem().write_u8, handle, offset, value)

    def MEM_READ_U16(self, handle, offset):
        return self._mem_call("MEM_READ_U16", self._mem().read_u16, handle, offset, "<")

    def MEM_READ_U16_BE(self, handle, offset):
        return self._mem_call("MEM_READ_U16_BE", self._mem().read_u16, handle, offset, ">")

    def MEM_WRITE_U16(self, handle, offset, value):
        return self._mem_call("MEM_WRITE_U16", self._mem().write_u16, handle, offset, value, "<")

    def MEM_WRITE_U16_BE(self, handle, offset, value):
        return self._mem_call("MEM_WRITE_U16_BE", self._mem().write_u16, handle, offset, value, ">")

    def MEM_READ_U32(self, handle, offset):
        return self._mem_call("MEM_READ_U32", self._mem().read_u32, handle, offset, "<")

    def MEM_READ_U32_BE(self, handle, offset):
        return self._mem_call("MEM_READ_U32_BE", self._mem().read_u32, handle, offset, ">")

    def MEM_WRITE_U32(self, handle, offset, value):
        return self._mem_call("MEM_WRITE_U32", self._mem().write_u32, handle, offset, value, "<")

    def MEM_WRITE_U32_BE(self, handle, offset, value):
        return self._mem_call("MEM_WRITE_U32_BE", self._mem().write_u32, handle, offset, value, ">")

    def MEM_READ_I32(self, handle, offset):
        return self._mem_call("MEM_READ_I32", self._mem().read_i32, handle, offset, "<")

    def MEM_READ_I32_BE(self, handle, offset):
        return self._mem_call("MEM_READ_I32_BE", self._mem().read_i32, handle, offset, ">")

    def MEM_WRITE_I32(self, handle, offset, value):
        return self._mem_call("MEM_WRITE_I32", self._mem().write_i32, handle, offset, value, "<")

    def MEM_WRITE_I32_BE(self, handle, offset, value):
        return self._mem_call("MEM_WRITE_I32_BE", self._mem().write_i32, handle, offset, value, ">")

    def MEM_READ_F32(self, handle, offset):
        return self._mem_call("MEM_READ_F32", self._mem().read_f32, handle, offset, "<")

    def MEM_READ_F32_BE(self, handle, offset):
        return self._mem_call("MEM_READ_F32_BE", self._mem().read_f32, handle, offset, ">")

    def MEM_WRITE_F32(self, handle, offset, value):
        return self._mem_call("MEM_WRITE_F32", self._mem().write_f32, handle, offset, value, "<")

    def MEM_WRITE_F32_BE(self, handle, offset, value):
        return self._mem_call("MEM_WRITE_F32_BE", self._mem().write_f32, handle, offset, value, ">")

    def MEM_READ_STR(self, handle, offset, length):
        return self._mem_call("MEM_READ_STR", self._mem().read_str, handle, offset, length)

    def MEM_WRITE_STR(self, handle, offset, text):
        return self._mem_call("MEM_WRITE_STR", self._mem().write_str, handle, offset, text)
    
    def MEM_ALLOC_STR(self, text):
        return self._mem_call("MEM_ALLOC_STR", self._mem().alloc_str, text)
    
    def MEM_READ_CSTR(self, handle, offset=0):
        return self._mem_call("MEM_READ_CSTR", self._mem().read_cstr, handle, offset)
    
    def MEM_FILL(self, handle, offset, length, value):
        return self._mem_call("MEM_FILL", self._mem().fill, handle, offset, length, value)

    def MEM_ZERO(self, handle):
        return self._mem_call("MEM_ZERO", self._mem().zero, handle)

    def MEM_COPY(self, src, src_off, dst, dst_off, length):
        return self._mem_call("MEM_COPY", self._mem().copy, src, src_off, dst, dst_off, length)

    def MEM_SIZE(self, handle):
        return self._mem_call("MEM_SIZE", self._mem().size, handle)

    def MEM_ADDR(self, handle):
        return self._mem_call("MEM_ADDR", self._mem().addr, handle)

    def MEM_IS_FREED(self, handle):
        return self._mem_call("MEM_IS_FREED", self._mem().is_freed, handle)

    def MEM_DUMP(self, handle, offset, length):
        dump = self._mem_call("MEM_DUMP", self._mem().dump, handle, offset, length)
        print(dump)
        return length

    def MEM_STATS(self):
        stats = self._mem().stats()
        for k, v in stats.items():
            print(f"  {k}: {v}")
        return stats