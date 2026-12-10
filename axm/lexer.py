# axm/lexer.py

KEYWORDS = {
    "SAY", "SAYF", "FOR", "IF", "ELSE", 
    "MOVE", "SLEEP", "DAMAGE", "IN", "BREAK", 
    "CONTINUE",
    "VAR", "TRUE", "FALSE", "TASK", "RETURN", 
    "NOT", "AND", "OR", "WHILE", "DO", "ELIF",
    "HEAL",
    "STR", "INT", "LIST", "BOOL", "NUM",
    "IMPORT", "NULL",
    "CLASS", "NEW", "SELF", "SUPER", "EXTENDS",
    "SWITCH", "CASE", "DEFAULT",
    "TRY", "CATCH", "FINALLY"
}

# Deprecated keywords - still works, but warns user 
# Map: deprecated -> new 
DEPR_KEYWORDS = {
    "FUN": "TASK",
    # Maybe more?
}

DIRECTIONS = {
    # WASD
    "W", "A", "S", "D",
    # Cardinal
    "UP", "DOWN", "LEFT", "RIGHT",
    # Z-axis
    "TOP", "BOTTOM",
    # Compass
    "NORTH", "SOUTH", "EAST", "WEST",
    # Z-axis alias
    "UP_Z", "DOWN_Z",
    # Arrow
    "ARROW_UP", "ARROW_DOWN", "ARROW_LEFT", "ARROW_RIGHT"
}
TIME_UNITS = {"MS", "SEC", "MINUTE"}

def unescape_string(text):
    """Process common escape sequences in a string.
    Supports: \\n, \\t, \\r, \\\\, \\", \\', \\xHH (hex), \\uHHHH (unicode)
    """
    result = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == '\\' and i + 1 < n:
            nxt = text[i + 1]
            if nxt == 'n':
                result.append('\n')
                i += 2
            elif nxt == 't':
                result.append('\t')
                i += 2
            elif nxt == 'r':
                result.append('\r')
                i += 2
            elif nxt == '\\':
                result.append('\\')
                i += 2
            elif nxt == '"':
                result.append('"')
                i += 2
            elif nxt == "'":
                result.append("'")
                i += 2
            elif nxt == 'x' and i + 3 < n:
                try:
                    code = int(text[i+2:i+4], 16)
                    result.append(chr(code))
                    i += 4
                except ValueError:
                    result.append(ch)
                    i += 1
            elif nxt == 'u' and i + 5 < n:
                try:
                    code = int(text[i+2:i+6], 16)
                    result.append(chr(code))
                    i += 6
                except ValueError:
                    result.append(ch)
                    i += 1
            else:
                result.append(ch)
                i += 1
        else:
            result.append(ch)
            i += 1
    return ''.join(result)

class Token:
    def __init__(self, type_, value=None, line=0):
        self.type = type_
        self.value = value
        self.line = line

    def __repr__(self):
        return f"Token({self.type}, {self.value})"

class LexerError(Exception):
    pass

def strip_comment(line):
    i = 0
    n = len(line)
    in_str = False
    quote_char = None
    while i < n:
        ch = line[i]

        if in_str:
            if ch == '\\' and i + 1 < n:
                # skip escaped char (mis. \" or \\)
                i += 2
                continue
            if ch == quote_char:
                in_str = False
                quote_char = None
            i += 1
            continue

        # outer string
        if ch == '"' or ch == "'":
            in_str = True
            quote_char = ch
            i += 1
            continue

        if ch == '/' and i + 1 < n and line[i + 1] == '/':
            return line[:i]

        i += 1

    return line
    
def _count_unescaped_quotes(line, quote_char):
    """Hitung quote yang tidak di-escape di line."""
    count = 0
    i = 0
    n = len(line)
    while i < n:
        c = line[i]
        if c == '\\' and i + 1 < n:
            i += 2
            continue
        if c == quote_char:
            count += 1
        i += 1
    return count


def _merge_multiline_strings(code):
    """Gabung baris yang punya string unclosed (multi-line string).

    Strategi: scan per-line, kalau quote count ganjil, berarti string
    belum ditutup. Gabung dengan line berikutnya, ulangi sampai genap.
    Newline di dalam string diganti jadi '\\n' (escape), biar lexer
    bisa handle.
    """
    lines = code.split('\n')
    result = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        # cek quote " dan ' — hitung yang ganjil
        # note: cuma handle string quote, bukan char
        dq = _count_unescaped_quotes(line, '"')
        sq = _count_unescaped_quotes(line, "'")
        # skip line yang bukan string (tidak ada quote)
        if dq % 2 == 0 and sq % 2 == 0:
            result.append(line)
            i += 1
            continue
        # string unclosed — gabung dengan line berikutnya
        merged = line
        j = i + 1
        # tentukan quote yang unclosed
        if dq % 2 == 1:
            # double quote unclosed
            while j < n:
                merged += '\\n' + lines[j]
                if _count_unescaped_quotes(lines[j], '"') % 2 == 1:
                    j += 1
                    break
                j += 1
        else:
            # single quote unclosed
            while j < n:
                merged += '\\n' + lines[j]
                if _count_unescaped_quotes(lines[j], "'") % 2 == 1:
                    j += 1
                    break
                j += 1
        result.append(merged)
        i = j
    return '\n'.join(result)

def lex(code: str):
    # Preprocess: merge mutli-line strings 
    code = _merge_multiline_strings(code)
    tokens = []
    indent_stack = [0]
    lines = code.split('\n')
    bracket_lines = 0

    for line_no, raw in enumerate(lines, 1):
        if not raw.strip():
            tokens.append(Token("NEWLINE", line=line_no))
            continue
        
        # === BAN TAB == 
        if '\t' in raw:
            raise LexerError(
                f"TAB character detected at line {line_no}.\n"
                f"AXM uses spaces only for indentation (multiples of 2).\n"
                f"Please convert tabs to spaces or configure your editor to use spaces."
            )

        # --- strip comment ---
        raw = strip_comment(raw)
        
        if bracket_lines == 0:
            indent = len(raw) - len(raw.lstrip(' '))
            if indent % 2 != 0:
                raise LexerError(f"Indentation must be a multiple of 2 spaces (line {line_no})")

            indent //= 2

            if indent > indent_stack[-1]:
                tokens.append(Token("INDENT", line=line_no))
                indent_stack.append(indent)
            while indent < indent_stack[-1]:
                tokens.append(Token("DEDENT", line=line_no))
                indent_stack.pop()

            i = indent * 2
        else:
            i = 0
        line = raw[i:]

        pos = 0
        while pos < len(line):
            ch = line[pos]

            if ch.isspace():
                pos += 1
                continue

            # STRING
            if ch == '"' or ch == "'":
                quote_char = ch
                pos += 1
                start = pos
                while pos < len(line):
                    c = line[pos]
                    if c == '\\' and pos + 1 < len(line):
                        # skip escaped char (mis. \" or \\)
                        pos += 2
                        continue
                    if c == quote_char:
                        break
                    pos += 1
                if pos >= len(line):
                    raise LexerError(f"Unterminated string (line {line_no})")
                raw = line[start:pos]
                tokens.append(Token("STRING", unescape_string(raw), line_no))
                pos += 1
                continue

            if ch == '@':
                tokens.append(Token("AT", "@", line_no))
                pos += 1 
                continue

            # PARENTHESES, BRACKETS & COMMA
            if ch == '(':
                tokens.append(Token("LPAREN", "(", line_no))
                bracket_lines += 1
                pos += 1
                continue
            if ch == ')':
                if bracket_lines <= 0:
                    raise LexerError(f"Unexpected ')' without matching '(' at line {line_no}")
                tokens.append(Token("RPAREN", ")", line_no))
                bracket_lines -= 1
                pos += 1
                continue
            if ch == '[':
                tokens.append(Token("LBRACKET", "[", line_no))
                bracket_lines += 1
                pos += 1 
                continue
            if ch == ']':
                if bracket_lines <= 0:
                    raise LexerError(f"Unexpected ']' without matching '[' at line {line_no}")
                tokens.append(Token("RBRACKET", "]", line_no))
                bracket_lines -= 1
                pos += 1 
                continue
            if ch == ',':
                tokens.append(Token("COMMA", ",", line_no))
                pos += 1
                continue
            if ch == '{':
                tokens.append(Token("LBRACE", "{", line_no))
                bracket_lines += 1
                pos += 1
                continue 
            if ch == '}':
                if bracket_lines <= 0:
                    raise LexerError(f"Unexpected '}}' without matching '{{' at line {line_no}")
                tokens.append(Token("RBRACE", "}", line_no))
                bracket_lines -= 1
                pos += 1
                continue 
            if ch == ':':
                tokens.append(Token("COLON", ":", line_no))
                pos += 1
                continue
                

            # OPERATORS
            if line.startswith("+=", pos):
                tokens.append(Token("COMPOUND_OP", "+=", line_no))
                pos += 2
                continue
            if line.startswith("-=", pos):
                tokens.append(Token("COMPOUND_OP", "-=", line_no))
                pos += 2
                continue
            if line.startswith("*=", pos):
                tokens.append(Token("COMPOUND_OP", "*=", line_no))
                pos += 2
                continue 
            if line.startswith("/=", pos):
                tokens.append(Token("COMPOUND_OP", "/=", line_no))
                pos += 2
                continue
            if line.startswith("%=", pos):
                tokens.append(Token("COMPOUND_OP", "%=", line_no))
                pos += 2
                continue
            if line.startswith("==", pos):
                tokens.append(Token("OP", "==", line_no))
                pos += 2
                continue
            if line.startswith("!=", pos):
                tokens.append(Token("OP", "!=", line_no))
                pos += 2 
                continue 
            if line.startswith(">=", pos):
                tokens.append(Token("OP", ">=", line_no))
                pos += 2
                continue
            if line.startswith("<=", pos):
                tokens.append(Token("OP", "<=", line_no))
                pos += 2
                continue
            if line.startswith("**", pos):
                tokens.append(Token("OP", "**", line_no))
                pos += 2
                continue 
            if line.startswith("<<", pos):
                tokens.append(Token("OP", "<<", line_no))
                pos += 2
                continue 
            if line.startswith(">>", pos):
                tokens.append(Token("OP", ">>", line_no))
                pos += 2
                continue 
            if line.startswith(".&", pos):
                tokens.append(Token("OP", ".&", line_no))
                pos += 2
                continue 
            if line.startswith(".|", pos):
                tokens.append(Token("OP", ".|", line_no))
                pos += 2
                continue 
            if line.startswith(".^", pos):
                tokens.append(Token("OP", ".^", line_no))
                pos += 2
                continue 
            if line.startswith("|>", pos):
                tokens.append(Token("PIPE", "|>", line_no))
                pos += 2
                continue 
            if line.startswith("..", pos):
                tokens.append(Token("DOTDOT", "..", line_no))
                pos += 2
                continue
            
            if ch == "~":
                tokens.append(Token("OP", "~", line_no))
                pos += 1
                continue 
            
            if ch in "+-*/%<>=&|^~":
                if ch == '=':
                    tokens.append(Token("ASSIGN", "=", line_no))
                else:
                    tokens.append(Token("OP", ch, line_no))
                pos += 1
                continue 
            
            # DOT 
            if ch == ".":
                tokens.append(Token("DOT", ".", line_no))
                pos += 1
                continue
            
            # WORD / NUMBER 
            start = pos 
            
            isnum = ch.isdigit()
            
            if isnum:
                if ch == "0" and pos + 1 < len(line) and line[pos + 1] in ("x", "X"):
                    pos += 2
                    hex_start = pos
                    while pos < len(line) and line[pos] in "0123456789abcdefABCDEF":
                        pos += 1
                    if pos == hex_start:
                        raise LexerError(f"Invalid hex literal in line {line_no}")
                    if pos < len(line) and (line[pos].isalnum() or line[pos] == "_"):
                        raise LexerError(f"Invalid hex character '{line[pos]}' in line {line_no}")
                    word = line[start:pos]
                    tokens.append(Token("NUMBER", int(word, 16), line_no))
                    continue

                dotseen = False
                eseen = False
                while pos < len(line):
                    ch2 = line[pos]
                    if ch2.isspace():
                        break
                    if line.startswith("..", pos):
                        break
                    if ch2 == ".":
                        if dotseen or eseen:
                            break
                        dotseen = True
                        pos += 1
                        continue
                    # Scientific notation: 1e308, 1.5e-10, 2E+5
                    if ch2 in ('e', 'E') and not eseen and (dotseen or pos > start):
                        # peek next char
                        nxt = line[pos + 1] if pos + 1 < len(line) else ''
                        if nxt.isdigit():
                            eseen = True
                            pos += 1
                            continue
                        if nxt in ('+', '-') and pos + 2 < len(line) and line[pos + 2].isdigit():
                            eseen = True
                            pos += 2
                            continue
                        break
                    if ch2 in '()[]{},+-*/<>=!:':
                        break
                    pos += 1

                word = line[start:pos]
                if not word:
                    pos += 1
                    continue
                if dotseen or eseen:
                    tokens.append(Token("NUMBER", float(word), line_no))
                else:
                    tokens.append(Token("NUMBER", int(word), line_no))
                continue
                    
            else:
                # parse as identifier 
                while pos < len(line):
                    ch2 = line[pos]
                    if ch2.isspace():
                        break 
                    if ch2 == '.':
                        break 
                    if ch2 in '()[]{},+-*/<>=!:':
                        break 
                    pos += 1
                
                word = line[start:pos]
                if not word:
                    pos += 1
                    continue 
            
            if word in KEYWORDS:
                if word in {"TRUE", "FALSE"}:
                    tokens.append(Token("BOOLEAN", word == "TRUE", line_no))
                elif word == "NULL":
                    tokens.append(Token("NULL", None, line_no))
                else:
                    tokens.append(Token(word, word, line_no))
            elif word in DEPR_KEYWORDS:
                # Deprecated keyword - warn, but still works 
                from .deprecation import warn_deprecated 
                warn_deprecated(word, line_no)
                tokens.append(Token(word, word, line_no))
            elif word in TIME_UNITS:
                tokens.append(Token("TIME_UNIT", word, line_no))
            elif word in DIRECTIONS:
                tokens.append(Token("DIRECTION", word, line_no))
            else:
                tokens.append(Token("IDENT", word, line_no))
                    
                
        tokens.append(Token("NEWLINE"))

    # Validate: all bracket must closed
    if bracket_lines != 0:
        raise LexerError(
            f"Unclosed bracket: {bracket_lines} bracket(s) are still open at the end of the file"
        )
        
    while len(indent_stack) > 1:
        tokens.append(Token("DEDENT"))
        indent_stack.pop()

    tokens.append(Token("EOF"))
    return tokens
