# Parser.py

Converts tokens into an Abstract Syntax Tree (AST).

---

## Grammar Overview

Supports:

- **Variables**: `VAR x = 5`, assignment `x = 5`, index assign `list[0] = 5`, attribute assign `dict.key = 5`
- **Compound assignment**: `x += 1`, `x -= 1`, `x *= 2`, `x /= 2`, `x %= 2`
- **Conditionals**: `IF cond`, `ELIF cond`, `ELSE` (indent-based, no braces)
- **Loops**: `FOR i IN 5`, `FOR item IN list`, `FOR char IN string`, `WHILE cond DO` (indent-based)
- **Loop control**: `BREAK`, `CONTINUE`
- **Functions**: `TASK name(params)`, `RETURN`, default params `b = 0`, **typed params** `a: INT`
- **Deprecated**: `FUN name(params)` (still works, warns user)
- **Entity actions**: `@player MOVE 5 "RIGHT"`, `@enemy DAMAGE 10`, `@player HEAL 10`
- **Entity attribute assignment**: `@player.health = 100`
- **I/O**: `SAY`, `SAYF` (f-strings with `{expr}`)
- **Lists**: `[1, 2, 3]`, indexing `list[0]`, slice `list[1..3]`
- **Dicts**: `{"key": value}`, access `dict.key`, `dict["key"]`, update `dict.key = value`
- **Attribute chain**: `a.b.c` (nested attribute access)
- **Entity ref**: `@player.x` (entity attribute)
- **Method call**: `@player.damage(10)`, `obj.method(args)`
- **Unary minus/plus/bitwise**: `-5`, `3 + -2`, `~5`
- **Type keywords as function**: `INT("42")`, `STR(42)`, `BOOL(1)`, `LIST(1,2,3)`, `NUM("3.14")`
- **Import**: `IMPORT "path/to/module.axc"`
- **NULL**: `NULL` literal (falsy)
- **Switch**: `SWITCH expr`, `CASE value`, `DEFAULT` (indent-based)
- **TRY/CATCH/FINALLY**: `TRY`, `CATCH err`, `FINALLY` (indent-based)
- **Pipe**: `value |> func`, `value |> func(arg)`
- **Function pointer**: `&func_name`, `(&func_name)(args)`

---

## Operator Precedence (lowest to highest)

1. `|>` (pipe)
2. `OR`
3. `AND`
4. `NOT`
5. Comparison (`==`, `!=`, `>`, `<`, `>=`, `<=`)
6. Bitwise OR (`.|`)
7. Bitwise XOR (`.^`)
8. Bitwise AND (`.&`)
9. Shift (`<<`, `>>`)
10. `+`, `-` (addition)
11. `*`, `/`, `%` (multiplication)
12. `**` (power, right-associative)
13. Unary `-`, `+`, `~`, `&` (function pointer)
14. Primary (literals, variables, calls, entity refs, lists, index, slice)
15. Postfix: `[]`, `()`, `.`

---

## Special Cases

### Entity actions

- `@player MOVE 5 "RIGHT"` -> `Move(EntityRef("player"), Number(5), String("RIGHT"))`
- `@enemy DAMAGE 10` -> `Damage(EntityRef("enemy"), Number(10))`
- `@player HEAL 10` -> `Heal(EntityRef("player"), Number(10))`
- `@player.health = 100` -> `Assignment(Attribute(EntityRef("player"), "health"), Number(100))`

### Attribute / method chain

- `a.b.c` -> `Attribute(Attribute(Variable("a"), "b"), "c")`
- `a.b()` -> `MethodCall(Attribute(Variable("a"), "b"), "b", [])`
- `@player.damage(10)` -> `MethodCall(Attribute(EntityRef("player"), "damage"), "damage", [Number(10)])`

### Type keywords as function

- `INT("42")` -> `FunctionCall("INT", [String("42")])`
- `LIST(1, 2, 3)` -> `FunctionCall("LIST", [Number(1), Number(2), Number(3)])`

### Functions

- `TASK add(a, b)` -> `FunctionDef("add", [Parameter("a"), Parameter("b")], body)`
- `TASK add(a, b = 0)` -> default param
- `TASK greet(name: STR)` -> **typed param** (uses `COLON`)
- `FUN add(a, b)` -> same as TASK, but warns (deprecated)

### Imports

- `IMPORT "utils.axc"` -> `Import("utils.axc")`

### Assignment

- `x = 5` -> `Assignment("x", Number(5))`
- `x += 1` -> `Assignment("x", BinaryOp(Variable("x"), "+", Number(1)))`
- `list[0] = 5` -> `Assignment(IndexAccess(Variable("list"), Number(0)), Number(5))`
- `dict.key = 5` -> `Assignment(Attribute(Variable("dict"), "key"), Number(5))`

### Control

- `BREAK` -> `Break()`
- `CONTINUE` -> `Continue()`
- `NULL` -> `Null()`
- `RETURN expr` -> `Return(expr)`
- `RETURN` (no value) -> `Return(None)`

### FOR

- `FOR i IN 5` -> `For("i", Number(5), body)`
- `FOR item IN [1,2,3]` -> `For("item", ListLiteral([...]), body)`
- `FOR char IN "abc"` -> `For("char", String("abc"), body)`

### Dict

- `{"key": value}` -> `DictLiteral([(String("key"), value)])`
- `dict.key` -> `Attribute(Variable("dict"), "key")`
- `dict["key"]` -> `IndexAccess(Variable("dict"), String("key"))`

### List

- `[1, 2, 3]` -> `ListLiteral([Number(1), Number(2), Number(3)])`
- `list[0]` -> `IndexAccess(Variable("list"), Number(0))`
- `list[1..3]` -> `SliceAccess(Variable("list"), Number(1), Number(3))`
- `list[..3]` -> `SliceAccess(Variable("list"), None, Number(3))`
- `list[1..]` -> `SliceAccess(Variable("list"), Number(1), None)`

### CLASS / NEW / SELF / SUPER

- `CLASS Vec2 ...` -> `ClassDef("Vec2", parent=None, body=[...])`
- `CLASS Player EXTENDS Entity` -> `ClassDef("Player", parent="Entity", body=[...])`
- `NEW Vec2(3, 4)` -> `NewExpr("Vec2", [Number(3), Number(4)])`
- `NEW module.Vec2(3, 4)` -> `NewExpr(Attribute(Variable("module"), "Vec2"), [...])`
- `SELF.name` -> `Attribute(SelfExpr(), "name")`
- `SELF.method()` -> `MethodCall(Attribute(SelfExpr(), "method"), "method", [...])`
- `SUPER().__init__(...)` -> `MethodCall(Attribute(SuperExpr(), "__init__"), "__init__", [...])`
- `SUPER().method()` -> `MethodCall(Attribute(SuperExpr(), "method"), "method", [...])`

### Switch

- `SWITCH x ...` -> `Switch(subject, cases, default_body)`
- `CASE 1 ...` -> `(case_expr, body)`
- `DEFAULT ...` -> `default_body`

### TRY / CATCH / FINALLY

- `TRY ... CATCH err ... FINALLY ...` -> `TryCatch(try_body, catch_var, catch_body, finally_body)`
  - `try_body` — list of statements (required, min 1)
  - `catch_var` — string (or `None` if no CATCH)
  - `catch_body` — list of statements (or `[]`)
  - `finally_body` — list of statements (or `[]`)
- `TRY ... CATCH err ...` -> `TryCatch(try_body, "err", catch_body, [])`
- `TRY ... FINALLY ...` -> `TryCatch(try_body, None, [], finally_body)`
- `TRY` requires at least one `CATCH` or `FINALLY`

### Pipe

- `value |> func` -> `PipeExpr(value, Variable("func"))`
- `value |> func(arg)` -> `PipeExpr(value, FunctionCall("func", [arg]))`
- `value |> &func` -> `PipeExpr(value, FuncPtr("func"))`

### Function pointer

- `&func_name` -> `FuncPtr("func_name")`
- `(&func_name)(args)` -> `CallExpr(FuncPtr("func_name"), [args])`

### Unary operators

- `-5` -> `BinaryOp(Number(0), "-", Number(5))` (special case for literal)
- `-x` -> `BinaryOp(Number(0), "-", Variable("x"))`
- `~5` -> `UnaryOp("~", Number(5))`
- `NOT x` -> `LogicalOp(Variable("x"), "NOT")`

### String interpolation (SAYF)

- `SAYF "text {expr} more"` -> `SayF([String("text "), expr, String(" more")])`
- `SAYF "{a} {b}"` -> `SayF([Variable("a"), String(" "), Variable("b")])`

### SAY

- `SAY expr` -> `Say(expr)`
- `SAY "hello"` -> `Say(String("hello"))`
- `SAY "a" + "b"` -> `Say(BinaryOp(String("a"), "+", String("b")))`

**Note**: `SAY` accepts **only 1 expression**. Use `SAYF` for multiple values.

---

## Errors

- `ParserError`:
  - Unexpected token
  - Missing `)`, `]`, `}`
  - Missing indent after block opener
  - Invalid direction
  - Invalid type annotation
  - Unexpected `ASSIGN`
  - `TRY` body empty
  - `TRY` without `CATCH` or `FINALLY`
  - `CATCH` without variable name

---

## One-Line Blocks

If `INDENT` is expected but a simple statement follows on the same line,
`parse_block` reads exactly one statement.

---

## Speculation and Entity Variables

- `SUPPOSE <block> KEEP IF <expr>`
- `ATTEMPT <block> {OTHERWISE <block>} PASS IF <expr>`
- `MOVE`, `DAMAGE` and `HEAL` also work after a variable: `me MOVE 1 LEFT`