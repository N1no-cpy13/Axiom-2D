# Lexer.py

Converts AXM source code into tokens for the parser.

---

## Token Types

- **Keywords**: `SAY`, `SAYF`, `IF`, `ELSE`, `ELIF`, `FOR`, `WHILE`, `DO`, `BREAK`, `CONTINUE`, `TASK`, `RETURN`, `VAR`, `MOVE`, `DAMAGE`, `HEAL`, `SLEEP`, `IN`, `NOT`, `AND`, `OR`, `TRUE`, `FALSE`, `STR`, `INT`, `LIST`, `BOOL`, `NUM`, `IMPORT`, `NULL`, `CLASS`, `NEW`, `SELF`, `SUPER`, `EXTENDS`, `SWITCH`, `CASE`, `DEFAULT`, `TRY`, `CATCH`, `FINALLY`
- **Deprecated keywords**: `FUN` (use `TASK` instead)
- **Identifiers**: Variable/function names (letters, digits, underscore)
- **Literals**: Numbers (int/float/scientific), strings (`"..."` or `'...'`), booleans (`TRUE`/`FALSE`), null (`NULL`)
- **Directions**: `W`, `A`, `S`, `D`, `UP`, `DOWN`, `LEFT`, `RIGHT`, `TOP`, `BOTTOM`, `NORTH`, `SOUTH`, `EAST`, `WEST`, `UP_Z`, `DOWN_Z`, `ARROW_UP`, `ARROW_DOWN`, `ARROW_LEFT`, `ARROW_RIGHT`
- **Time units**: `MS`, `SEC`, `MINUTE`
- **Operators**: `+`, `-`, `*`, `/`, `%`, `==`, `!=`, `>`, `<`, `>=`, `<=`, `**`, `<<`, `>>`, `.&`, `.|`, `.^`, `~`
- **Compound operators**: `+=`, `-=`, `*=`, `/=`, `%=`
- **Pipe**: `|>`
- **Slice**: `..`
- **Special**: `@` (entity ref), `.` (attr access), `(` `)` `[` `]` `{` `}` `,` `:` `=` (assign)
- **Control**: `NEWLINE`, `INDENT`, `DEDENT`, `EOF`

### Dict Tokens

- `{` -> `LBRACE`
- `}` -> `RBRACE`
- `:` -> `COLON`

### Deprecated Keywords

`FUN` is deprecated - use `TASK` instead. Lexer will:

1. Emit `[AXIOM WARNING] Deprecated syntax 'FUN' - use 'TASK' instead.`
2. Still tokenize `FUN` as `Token("FUN", "FUN")` (works)
3. Check `DEPRECATION_MODE` (config) - `warn` / `error` / `ignore`

See `Deprecation.md` for details.

---

## Indentation

- Uses **2 spaces** per level (tabs **forbidden**, raises `LexerError`)
- Generates `INDENT`/`DEDENT` tokens
- Brackets `[...]`, `(...)`, `{...}` allow multi-line (no indent processing inside)
- **Bracket validation**: unmatched `)`, `]`, `}` raise `LexerError`

---

## Comments

- `//` starts a line comment (ignored, but **not** inside strings)
- `strip_comment` uses a state machine that respects:
  - String quotes (`"` and `'`)
  - Backslash escapes (`\"`, `\\`, etc.)

Example:

    SAY "hello // not a comment" // this IS a comment
    // Output: [AXIOM] hello // not a comment

---

## String Literals

### Quote styles

- Double: `"..."` or Single: `'...'`
- Both support escapes

### Escapes (resolved at lex time)

| Escape | Result |
|--------|--------|
| `\n` | Newline |
| `\t` | Tab |
| `\r` | Carriage return |
| `\\` | Backslash |
| `\"` | Double quote |
| `\'` | Single quote |
| `\xHH` | Hex char (e.g. `\x41` -> `A`) |
| `\uHHHH` | Unicode char (e.g. `\u00e9` -> `é`) |

**Unescape happens in the lexer** (`unescape_string`). All `STRING` tokens arrive at the parser already unescaped.

Example:

    SAY "a\"b"          // prints: a"b
    SAY "line1\nline2"  // prints two lines
    SAY "\\n"           // prints: \n (literal backslash + n)

### Multi-line strings

Strings can span multiple lines. The lexer pre-merges unclosed-quote lines:

    VAR source = "line 1
    line 2
    line 3"

Result: `STRING` token containing `line 1\nline 2\nline 3` (with real newlines).

**Note**: Newline inside a multi-line string is preserved as `\n` (not `\\n`).

---

## Number Parsing

### Integers

    123
    0xFF       // hex (255)
    0x10       // hex (16)

### Floats

    3.14
    0.5
    100.0

### Scientific notation

    1e308
    1.5e-10
    2E+5
    3.14e0

- `e` / `E` followed by digits (or `+`/`-` then digits) is treated as scientific notation
- `e` not followed by digits is treated as an **identifier** (e.g. `VAR e = 5` is valid)

### Stop characters

Numbers break on whitespace, brackets, commas, operators, and `:`.

Example: `1+1` -> `NUMBER(1)`, `OP(+)`, `NUMBER(1)`

---

## Identifier Rules

- Start with letter or `_`
- Continue with letter, digit, or `_`
- **`:` is a stop character** (important for typed params: `x: INT` -> `IDENT(x)`, `COLON(:)`, `INT`)
- `.` is also a stop character (so `math.PI` -> `IDENT(math)`, `DOT(.)`, `IDENT(PI)`)

---

## NULL

- `NULL` -> `Token("NULL", None)`
- Used as literal for null value (falsy)

---

## Errors

- `LexerError`:
  - Tab character in indentation
  - Indentation not a multiple of 2
  - Unterminated string
  - Invalid hex literal
  - Unmatched bracket (`)`, `]`, `}` without opener)
  - Unclosed bracket at end of file
  - Invalid number

---

## Speculation Keywords

`SUPPOSE`, `KEEP`, `ATTEMPT`, `OTHERWISE`, `PASS`