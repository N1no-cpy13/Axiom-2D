# axm/memory.py
"""
Memory manager for AXM.

All allocations are managed via integer handles, NOT raw pointers.
This prevents AXM users from performing arbitrary memory access (segfaults, corrupting the Python heap, etc.).

Endianness: little-endian by default, with a _BE variant available.
"""

import ctypes
import struct


DEFAULT_MAX_ALLOC = 64 * 1024 * 1024  # 64 MB per alloc
DEFAULT_MAX_TOTAL = 256 * 1024 * 1024  # 256 MB total all alloc

class MemoryError_(Exception):
    """Specific memory operation error. Wrapped as RuntimeError in builtins."""
    pass


class MemoryBlock:
    """One memory alloc."""
    __slots__ = ("handle", "size", "buffer", "freed")

    def __init__(self, handle, size):
        self.handle = handle
        self.size = size
        # create_string_buffer automatically zero-init & have .raw / .value
        # Use (ctypes.c_ubyte * size)() to access per-byte without NUL issue
        self.buffer = (ctypes.c_ubyte * size)()
        self.freed = False

    @property
    def address(self):
        return ctypes.addressof(self.buffer)

    def __repr__(self):
        state = "freed" if self.freed else "alive"
        return f"<MemoryBlock #{self.handle} size={self.size} {state}>"


class MemoryManager:
    """Registry handle → MemoryBlock.
    Handle auto-increment, NOT reused (prevents dangling handle bugs).
    """

    def __init__(self, max_alloc=DEFAULT_MAX_ALLOC, max_total=DEFAULT_MAX_TOTAL):
        self._blocks = {}          # handle -> MemoryBlock
        self._next_handle = 1
        self._total_allocated = 0
        self.max_alloc = max_alloc
        self.max_total = max_total

    # ---------- lifecycle ----------
    def alloc(self, size):
        if not isinstance(size, int) or isinstance(size, bool):
            raise MemoryError_(f"size must be INT, got {type(size).__name__}")
        if size <= 0:
            raise MemoryError_(f"size must be > 0, got {size}")
        if size > self.max_alloc:
            raise MemoryError_(
                f"size {size} exceeds max per-alloc limit {self.max_alloc}"
            )
        if self._total_allocated + size > self.max_total:
            raise MemoryError_(
                f"would exceed total memory limit "
                f"({self._total_allocated + size} > {self.max_total})"
            )

        handle = self._next_handle
        self._next_handle += 1
        block = MemoryBlock(handle, size)
        self._blocks[handle] = block
        self._total_allocated += size
        return handle

    def free(self, handle):
        block = self._get(handle, "FREE")
        if block.freed:
            raise MemoryError_(f"memory block #{handle} already freed")
        block.freed = True
        block.buffer = None  # drop reference, let GC
        self._total_allocated -= block.size
        # NOTE: handles are NOT removed from _blocks — so use-after-free
        # can be detected, not "unknown handle"

    def free_all(self):
        """Cleanup all blocks. Called during shutdown."""
        for block in self._blocks.values():
            if not block.freed:
                block.freed = True
                block.buffer = None
        self._blocks.clear()
        self._total_allocated = 0

    # ---------- internal ----------
    def _get(self, handle, op="MEM"):
        if not isinstance(handle, int) or isinstance(handle, bool):
            raise MemoryError_(f"handle must be INT, got {type(handle).__name__}")
        block = self._blocks.get(handle)
        if block is None:
            raise MemoryError_(f"unknown handle #{handle}")
        return block

    def _get_alive(self, handle, op="MEM"):
        block = self._get(handle, op)
        if block.freed:
            raise MemoryError_(f"memory block #{handle} already freed")
        return block

    def _check_bounds(self, block, offset, length, op="MEM"):
        if not isinstance(offset, int) or isinstance(offset, bool):
            raise MemoryError_(f"offset must be INT, got {type(offset).__name__}")
        if offset < 0:
            raise MemoryError_(f"offset must be >= 0, got {offset}")
        if offset + length > block.size:
            raise MemoryError_(
                f"out of bounds (offset={offset}, length={length}, size={block.size})"
            )

    # ---------- byte read/write ----------
    def read_u8(self, handle, offset):
        block = self._get_alive(handle, "MEM_READ")
        self._check_bounds(block, offset, 1, "MEM_READ")
        return int(block.buffer[offset])

    def write_u8(self, handle, offset, value):
        block = self._get_alive(handle, "MEM_WRITE")
        self._check_bounds(block, offset, 1, "MEM_WRITE")
        if not isinstance(value, int) or isinstance(value, bool):
            raise MemoryError_(f"value must be INT, got {type(value).__name__}")
        if not (0 <= value <= 255):
            raise MemoryError_(f"value must be 0-255, got {value}")
        block.buffer[offset] = value
        return value

    # ---------- multi-byte (little-endian default) ----------
    def read_u16(self, handle, offset, endian="<"):
        block = self._get_alive(handle, "MEM_READ_U16")
        self._check_bounds(block, offset, 2, "MEM_READ_U16")
        return struct.unpack_from(endian + "H", block.buffer, offset)[0]

    def write_u16(self, handle, offset, value, endian="<"):
        block = self._get_alive(handle, "MEM_WRITE_U16")
        self._check_bounds(block, offset, 2, "MEM_WRITE_U16")
        if not isinstance(value, int) or isinstance(value, bool):
            raise MemoryError_(f"value must be INT")
        if not (0 <= value <= 0xFFFF):
            raise MemoryError_(f"value must be 0-65535, got {value}")
        struct.pack_into(endian + "H", block.buffer, offset, value)
        return value

    def read_u32(self, handle, offset, endian="<"):
        block = self._get_alive(handle, "MEM_READ_U32")
        self._check_bounds(block, offset, 4, "MEM_READ_U32")
        return struct.unpack_from(endian + "I", block.buffer, offset)[0]

    def write_u32(self, handle, offset, value, endian="<"):
        block = self._get_alive(handle, "MEM_WRITE_U32")
        self._check_bounds(block, offset, 4, "MEM_WRITE_U32")
        if not isinstance(value, int) or isinstance(value, bool):
            raise MemoryError_(f"value must be INT")
        if not (0 <= value <= 0xFFFFFFFF):
            raise MemoryError_(f"value must be 0-4294967295, got {value}")
        struct.pack_into(endian + "I", block.buffer, offset, value)
        return value

    def read_i32(self, handle, offset, endian="<"):
        block = self._get_alive(handle, "MEM_READ_I32")
        self._check_bounds(block, offset, 4, "MEM_READ_I32")
        return struct.unpack_from(endian + "i", block.buffer, offset)[0]

    def write_i32(self, handle, offset, value, endian="<"):
        block = self._get_alive(handle, "MEM_WRITE_I32")
        self._check_bounds(block, offset, 4, "MEM_WRITE_I32")
        if not isinstance(value, int) or isinstance(value, bool):
            raise MemoryError_(f"value must be INT")
        if not (-0x80000000 <= value <= 0x7FFFFFFF):
            raise MemoryError_(f"value out of int32 range: {value}")
        struct.pack_into(endian + "i", block.buffer, offset, value)
        return value

    def read_f32(self, handle, offset, endian="<"):
        block = self._get_alive(handle, "MEM_READ_F32")
        self._check_bounds(block, offset, 4, "MEM_READ_F32")
        return struct.unpack_from(endian + "f", block.buffer, offset)[0]

    def write_f32(self, handle, offset, value, endian="<"):
        block = self._get_alive(handle, "MEM_WRITE_F32")
        self._check_bounds(block, offset, 4, "MEM_WRITE_F32")
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise MemoryError_(f"value must be numeric")
        struct.pack_into(endian + "f", block.buffer, offset, float(value))
        return value

    # ---------- string ----------
    def read_str(self, handle, offset, length):
        block = self._get_alive(handle, "MEM_READ_STR")
        self._check_bounds(block, offset, length, "MEM_READ_STR")
        raw = bytes(block.buffer[offset:offset + length])
        # stop di NUL pertama (kalau ada)
        nul = raw.find(b"\x00")
        if nul >= 0:
            raw = raw[:nul]
        return raw.decode("utf-8", errors="replace")

    def write_str(self, handle, offset, text):
        block = self._get_alive(handle, "MEM_WRITE_STR")
        if not isinstance(text, str):
            raise MemoryError_(f"text must be STR, got {type(text).__name__}")
        encoded = text.encode("utf-8")
        needed = len(encoded) + 1  # + null terminator
        self._check_bounds(block, offset, needed, "MEM_WRITE_STR")
        for i, b in enumerate(encoded):
            block.buffer[offset + i] = b
        block.buffer[offset + len(encoded)] = 0
        return len(encoded)
    
    # ---------- C-string helpers  ---------- 
    def alloc_str(self, text):
        """alloc + type str + null-terminate. Return handle."""
        if not isinstance(text, str):
            raise MemoryError_(f"text must be STR, got {type(text).__name__}")
        encoded = text.encode("utf-8")
        size = len(encoded) + 1 # + null terminator
        handle = self.alloc(size)
        block = self._blocks[handle]
        for i, b in enumerate(encoded):
            block.buffer[i] = b
        block.buffer[len(encoded)] = 0
        return handle
    
    def read_cstr(self, handle, offset=0):
        """Read str from offset until first NUL or EOF bloc,k."""
        block = self._get_alive(handle, "MEM_READ_CSTR")
        if not isinstance(offset, int) or isinstance(offset, bool):
            raise MemoryError_(f"offset must be INT, got {type(offset).__name__}")
        if offset < 0:
            raise MemoryError_(f"offset must be >= 0, got {offset}")
        if offset >= block.size:
            raise MemoryError_(
                f"offset {offset} out of bounds (size={block.size})"
            )
        # scan until NUL or EOF 
        end = offset 
        while end < block.size and block.buffer[end] != 0:
            end += 1
        raw = bytes(block.buffer[offset:end])
        return raw.decode("utf-8", errors="replace")

    # ---------- bulk ----------
    def fill(self, handle, offset, length, value):
        block = self._get_alive(handle, "MEM_FILL")
        self._check_bounds(block, offset, length, "MEM_FILL")
        if not isinstance(value, int) or isinstance(value, bool):
            raise MemoryError_(f"value must be INT")
        if not (0 <= value <= 255):
            raise MemoryError_(f"value must be 0-255, got {value}")
        for i in range(length):
            block.buffer[offset + i] = value
        return length

    def zero(self, handle):
        block = self._get_alive(handle, "MEM_ZERO")
        for i in range(block.size):
            block.buffer[i] = 0
        return block.size

    def copy(self, src_handle, src_off, dst_handle, dst_off, length):
        src = self._get_alive(src_handle, "MEM_COPY")
        dst = self._get_alive(dst_handle, "MEM_COPY")
        self._check_bounds(src, src_off, length, "MEM_COPY(src)")
        self._check_bounds(dst, dst_off, length, "MEM_COPY(dst)")
        for i in range(length):
            dst.buffer[dst_off + i] = src.buffer[src_off + i]
        return length

    # ---------- info ----------
    def size(self, handle):
        return self._get(handle, "MEM_SIZE").size

    def addr(self, handle):
        block = self._get_alive(handle, "MEM_ADDR")
        return block.address

    def is_freed(self, handle):
        block = self._get(handle, "MEM_IS_FREED")
        return block.freed

    def dump(self, handle, offset, length):
        block = self._get_alive(handle, "MEM_DUMP")
        self._check_bounds(block, offset, length, "MEM_DUMP")
        lines = []
        base = offset
        end = offset + length
        while base < end:
            chunk = min(16, end - base)
            hex_part = " ".join(f"{block.buffer[base + i]:02x}" for i in range(chunk))
            ascii_part = "".join(
                chr(block.buffer[base + i]) if 32 <= block.buffer[base + i] < 127 else "."
                for i in range(chunk)
            )
            lines.append(f"{base:08x}  {hex_part:<47}  |{ascii_part}|")
            base += chunk
        return "\n".join(lines)

    # ---------- stats (debug) ----------
    def stats(self):
        alive = sum(1 for b in self._blocks.values() if not b.freed)
        freed = sum(1 for b in self._blocks.values() if b.freed)
        return {
            "total_handles": len(self._blocks),
            "alive": alive,
            "freed": freed,
            "total_allocated": self._total_allocated,
            "max_alloc": self.max_alloc,
            "max_total": self.max_total,
        }