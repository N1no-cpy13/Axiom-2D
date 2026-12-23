# axm/parser.py

from .ast import *
import re 
from .lexer import lex 

class ParserError(Exception):
    pass

class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    # ---------- basic helpers ----------
    def cur(self):
        if self.pos >= len(self.tokens):
            return Token("EOF", None)
        return self.tokens[self.pos]
    
    ONE_LINE_STARTS = ("SAY", "SAYF", "RETURN", "BREAK", "CONTINUE",
                                        "SLEEP", "DAMAGE", "IDENT", "AT", "SELF", "SUPER", "IMPORT")
    oneline = False
    
    def eat(self, type_):
        if self.cur().type == type_:
            self.pos += 1
        elif type_ == "INDENT" and self.cur().type in self.ONE_LINE_STARTS:
            self.oneline = True
        else:
            raise ParserError(
                f"Expected {type_}, got {self.cur().type} at line {self.cur().line}"
            )

    def skip_newlines(self):
        while self.cur().type == "NEWLINE":
            self.eat("NEWLINE")
    
    def parse_entity_action_from_expr(self, subject):
        if self.cur().type == "MOVE":
            self.eat("MOVE")
            amount = self.parse_expression()
            
            # Direction can be a STRING literal or IDENT (bare word)
            if self.cur().type == "STRING":
                direction = self.parse_expression()
            elif self.cur().type == "IDENT":
                # Convert bare IDENT to Str
                direction = String(self.cur().value)
                self.eat("IDENT")
            else:
                raise ParserError(
                    f"Expected direction (STRING or IDENT), "
                    f"got {self.cur().type} at line {self.cur().line}"
                )
            
            self.skip_newlines()
            return Move(subject, amount, direction)
        
        if self.cur().type == "DAMAGE":
            self.eat("DAMAGE")
            amount = self.parse_expression()
            self.skip_newlines()
            return Damage(subject, amount)
        
        if self.cur().type == "HEAL":
            self.eat("HEAL")
            amount = self.parse_expression()
            self.skip_newlines()
            return Heal(subject, amount)
        
        raise ParserError("Invalid entity action")
    
    def parse_block(self):
        if self.oneline:
            self.oneline = False
            stmt = self.statement()
            ended = (self.tokens[self.pos - 1].type == "NEWLINE"
                          or self.cur().type in ("EOF", "ELIF", "ELSE", "CATCH", "FINALLY", "KEEP", "OTHERWISE", "PASS"))
            if not ended:
                raise ParserError(f"One-line block allows only 1 statement (line {stmt.line})")
            return [stmt]
            
        body = []
        while self.cur().type != "DEDENT":
            if self.cur().type == "NEWLINE":
                self.eat("NEWLINE")
                continue
            
            stmt = self.statement()
            if stmt is not None:
                body.append(stmt)
       
        self.eat("DEDENT")
        return body 

    # ---------- expression parser ----------
    def parse_expression(self):
        return self.parse_pipe()
    
    def parse_pipe(self):
        left = self.parse_or()
        while self.cur().type == "PIPE":
            self.eat("PIPE")
            right = self.parse_or()
            left = PipeExpr(left, right)
        return left
    
    def parse_or(self):
        left = self.parse_and()
        while self.cur().type == "OR":
            op = self.cur().value
            self.eat("OR")
            right = self.parse_and()
            left = LogicalOp(left, "OR", right)
        return left
    
    def parse_and(self):
        left = self.parse_not()
        while self.cur().type == "AND":
            op = self.cur().value 
            self.eat("AND")
            right = self.parse_not()
            left = LogicalOp(left, "AND", right)
        return left 
    
    def parse_not(self):
        if self.cur().type == "NOT":
            self.eat("NOT")
            expr = self.parse_not()
            return LogicalOp(expr, "NOT")
        return self.parse_comparison()
    
    def parse_comparison(self):
        left = self.parse_bitwise_or()
        while self.cur().type == "OP" and self.cur().value in ("==", ">", "<", "!=", ">=", "<="):
            op = self.cur().value
            self.eat("OP")
            right = self.parse_bitwise_or()
            left = BinaryOp(left, op, right)
        return left 
    
    def parse_bitwise_or(self):
        left = self.parse_bitwise_xor()
        while self.cur().type == "OP" and self.cur().value == ".|":
            self.eat("OP")
            right = self.parse_bitwise_xor()
            left = BinaryOp(left, ".|", right)
        return left 
    
    def parse_bitwise_xor(self):
        left = self.parse_bitwise_and()
        while self.cur().type == "OP" and self.cur().value == ".^":
            self.eat("OP")
            right = self.parse_bitwise_and()
            left = BinaryOp(left, ".^", right)
        return left 
    
    def parse_bitwise_and(self):
        left = self.parse_shift()
        while self.cur().type == "OP" and self.cur().value == ".&":
            self.eat("OP")
            right = self.parse_shift()
            left = BinaryOp(left, ".&", right)
        return left 
    
    def parse_shift(self):
        left = self.parse_addition()
        while self.cur().type == "OP" and self.cur().value in ("<<", ">>"):
            op = self.cur().value
            self.eat("OP")
            right = self.parse_addition()
            left = BinaryOp(left, op, right)
        return left 
    
    def parse_addition(self):
        left = self.parse_multiplication()
        while self.cur().type == "OP" and self.cur().value in ("+", "-"):
            op = self.cur().value
            self.eat("OP")
            right = self.parse_multiplication()
            left = BinaryOp(left, op, right)
        return left
    
    def parse_multiplication(self):
        left = self.parse_unary()
        while self.cur().type == "OP" and self.cur().value in ("*", "/", "%"):
            op = self.cur().value
            self.eat("OP")
            right = self.parse_unary()
            left = BinaryOp(left, op, right)
        return left 
    
    def parse_unary(self):
        if self.cur().type == "OP" and self.cur().value == "&":
            next_tok = self.tokens[self.pos + 1] if self.pos + 1 < len(self.tokens) else Token("EOF")
            if next_tok.type == "IDENT":
                self.eat("OP")
                fn_name = self.cur().value 
                self.eat("IDENT")
                return FuncPtr(fn_name)
        if self.cur().type == "OP" and self.cur().value in ("-", "+", "~"):
            op = self.cur().value 
            self.eat("OP")
            operand = self.parse_unary()
            if op == "-":
                return BinaryOp(Number(0), "-", operand)
            if op == "~":
                return UnaryOp("~", operand)
            return operand
        return self.parse_power()
    
    def parse_power(self):
        left = self.parse_primary()
        if self.cur().type == "OP" and self.cur().value == "**":
            self.eat("OP")
            right = self.parse_unary() # right-associative
            return BinaryOp(left, "**", right)
        return left
    
    def parse_primary_atom(self):
        token = self.cur()
        from .ast import EntityRef 
        
        # unary minus / plus 
        if token.type == 'OP' and token.value in ("-", "+"):
            op = token.value 
            self.eat("OP")
            operand = self.parse_primary_atom()
            if op == '-':
                # wrap as 0 - operand, or Number(-val) if literal 
                if isinstance(operand, Number):
                    return Number(-operand.value)
                return BinaryOp(Number(0), "-", operand)
            return operand
        
        # @entity 
        if token.type == "AT":
            self.eat("AT")
            if self.cur().type != "IDENT":
                raise ParserError("Expected entity name after '@'")
            name = self.cur().value 
            self.eat("IDENT")
            
            expr = EntityRef(name)
            
            # support @<ent>.prop 
            while self.cur().type=="DOT":
                self.eat("DOT")
                if self.cur().type!="IDENT":
                    raise ParserError("Expected attribute name after '.'")
                attr = self.cur().value 
                self.eat("IDENT")
                
                # Check Method call 
                if self.cur().type == "LPAREN":
                    self.eat("LPAREN")
                    args = []
                    if self.cur().type != "RPAREN":
                        args.append(self.parse_expression())
                        while self.cur().type == "COMMA":
                            self.eat("COMMA")
                            args.append(self.parse_expression())
                    self.eat("RPAREN")
                    expr = MethodCall(Attribute(expr, attr), attr, args)
                else:
                    expr = Attribute(expr, attr)
                    
            return expr 
            
        if token.type in ("INT", "STR", "LIST", "BOOL", "NUM"):
            name = token.value 
            self.eat(token.type)
            
            if self.cur().type == "LPAREN":
                return self.parse_function_call(name)
                
            raise ParserError(f"Type keyword '{name}' must be followed by '('")
            
        if token.type == "NEW":
            self.eat("NEW")
            if self.cur().type != "IDENT":
                raise ParserError("Expected class name after NEW")
            class_name = self.cur().value 
            self.eat("IDENT")
            # support module.Class
            while self.cur().type == "DOT":
                self.eat("DOT")
                if self.cur().type != "IDENT":
                    raise ParserError("Expected attribute name after '.'")
                attr = self.cur().value
                self.eat("IDENT")
                class_name = Attribute(Variable(class_name), attr)
            # Argument 
            self.eat("LPAREN")
            self.skip_newlines()
            args = []
            if self.cur().type != "RPAREN":
                args.append(self.parse_expression())
                self.skip_newlines()
                while self.cur().type == "COMMA":
                    self.eat("COMMA")
                    self.skip_newlines()
                    if self.cur().type == "RPAREN":
                        break
                    args.append(self.parse_expression())
                    self.skip_newlines()
            self.eat("RPAREN")
            return NewExpr(class_name, args)
        
        if token.type == "SELF":
            self.eat("SELF")
            expr = SelfExpr()
            # handle postfix
            while True:
                if self.cur().type == "DOT":
                    self.eat("DOT")
                    if self.cur().type != "IDENT":
                        raise ParserError("Expected attribute name after '.'")
                    attr = self.cur().value
                    self.eat("IDENT")
                    if self.cur().type == "LPAREN":
                        self.eat("LPAREN")
                        args = []
                        if self.cur().type != "RPAREN":
                            args.append(self.parse_expression())
                            while self.cur().type == "COMMA":
                                self.eat("COMMA")
                                args.append(self.parse_expression())
                        self.eat("RPAREN")
                        expr = MethodCall(Attribute(expr, attr), attr, args)
                    else:
                        expr = Attribute(expr, attr)
                else:
                    break
            return expr
        
        if token.type == "SUPER":
            self.eat("SUPER")
            self.eat("LPAREN")
            self.eat("RPAREN")
            expr = SuperExpr()
            # handle postfix (DOT + method call)
            while True:
                if self.cur().type == "DOT":
                    self.eat("DOT")
                    if self.cur().type != "IDENT":
                        raise ParserError("Expected attribute name after '.'")
                    attr = self.cur().value
                    self.eat("IDENT")
                    if self.cur().type == "LPAREN":
                        self.eat("LPAREN")
                        args = []
                        if self.cur().type != "RPAREN":
                            args.append(self.parse_expression())
                            while self.cur().type == "COMMA":
                                self.eat("COMMA")
                                args.append(self.parse_expression())
                        self.eat("RPAREN")
                        expr = MethodCall(Attribute(expr, attr), attr, args)
                    else:
                        expr = Attribute(expr, attr)
                else:
                    break
            return expr
        
        if token.type == "IDENT":
            name = token.value 
            self.eat("IDENT")
            
            if self.cur().type == "LPAREN":
                return self.parse_function_call(name)
            
            expr = Variable(name)
            
            # Attribute chain + method call (a.b.c.d()...)
            while self.cur().type == "DOT":
                self.eat("DOT")
                if self.cur().type != "IDENT":
                    raise ParserError("Expected attribute name after '.'")
                attr = self.cur().value 
                self.eat("IDENT")
                
                # Check method call 
                if self.cur().type == "LPAREN":
                    self.eat("LPAREN")
                    args = []
                    if self.cur().type != "RPAREN":
                        args.append(self.parse_expression())
                        while self.cur().type == "COMMA":
                            self.eat("COMMA")
                            args.append(self.parse_expression())
                    self.eat("RPAREN")
                    expr = MethodCall(Attribute(expr, attr), attr, args)
                else:
                    expr = Attribute(expr, attr)
            
            return expr
                
        elif token.type == "NUMBER":
            val = token.value 
            self.eat("NUMBER")
            return Number(val)
        
        elif token.type == "STRING":
            val = token.value 
            self.eat("STRING")
            return String(val)
        
        elif token.type == "BOOLEAN":
            val = token.value 
            self.eat("BOOLEAN")
            return Boolean(val)
            
        elif token.type == "NULL":
            self.eat("NULL")
            return Null()
        
        elif token.type == "LPAREN":
            self.eat("LPAREN")
            expr = self.parse_expression()
            self.eat("RPAREN")
            return expr 
        elif token.type == "LBRACKET":
            self.eat("LBRACKET")
            elements = [] 
            
            self.skip_newlines()
            
            if self.cur().type != "RBRACKET":
                elements.append(self.parse_expression())
                self.skip_newlines()
                
                while self.cur().type == "COMMA":
                    self.eat("COMMA")
                    self.skip_newlines()
                    if self.cur().type == "RPAREN":
                        break
                    elements.append(self.parse_expression())
                    self.skip_newlines()
            
            self.eat("RBRACKET")
            return ListLiteral(elements)
        elif token.type == "LBRACE":
            self.eat("LBRACE")
            pairs = []
            
            self.skip_newlines()
            
            if self.cur().type != "RBRACE":
                while True:
                    # Key: string or expression 
                    if self.cur().type == "STRING":
                        key = String(self.cur().value)
                        self.eat("STRING")
                    else:
                        key = self.parse_expression()
                                        
                    self.eat("COLON")
                    value = self.parse_expression()
                    pairs.append((key, value))
                    
                    self.skip_newlines()
                    if self.cur().type == "COMMA":
                        self.eat("COMMA")
                        self.skip_newlines()
                    else:
                        break
            
            self.eat("RBRACE")
            return DictLiteral(pairs)
        else:
            raise ParserError(f"Unexpected token in expression: {token.type} at line {token.line}")
        
    def parse_primary(self):
        expr = self.parse_primary_atom()
        
        while True:
            if self.cur().type == "LBRACKET":
                self.eat("LBRACKET")
                if self.cur().type == "DOTDOT":
                    self.eat("DOTDOT")
                    end = None if self.cur().type == "RBRACKET" else self.parse_expression()
                    self.eat("RBRACKET")
                    expr = SliceAccess(expr, None, end)
                else:
                    first = self.parse_expression()
                    if self.cur().type == "DOTDOT":
                        self.eat("DOTDOT")
                        end = None if self.cur().type == "RBRACKET" else  self.parse_expression()
                        self.eat("RBRACKET")
                        expr = SliceAccess(expr, first, end)
                    else:
                        self.eat("RBRACKET")
                        expr = IndexAccess(expr, first)
            elif self.cur().type == "DOT":
                self.eat("DOT")
                if self.cur().type != "IDENT":
                    raise ParserError("Expected attribute name after '.'")
                attr = self.cur().value 
                self.eat("IDENT")
                expr = Attribute(expr, attr)
            elif self.cur().type == "LPAREN" and not isinstance(expr, FunctionCall):
                self.eat("LPAREN")
                args = []
                if self.cur().type != "RPAREN":
                    args.append(self.parse_expression())
                    while self.cur().type == "COMMA":
                        self.eat("COMMA")
                        args.append(self.parse_expression())
                self.eat("RPAREN")
                expr = CallExpr(expr, args)
            else:
                break
        
        return expr 

    # ---------- f-string parser ----------
    def parse_fstring_parts(self, rawtt):
        
        parts = [] 
        i = 0
        length = len(rawtt)
        
        while i < length:
            if rawtt[i] == '{':
                
                # Search closing brace 
                j = i + 1
                brace = 1 
                while j < length and brace > 0:
                    if rawtt[j] == '{':
                        brace += 1
                    elif rawtt[j] == '}':
                        brace -= 1
                    j += 1
                
                if brace != 0:
                    raise ParserError("Unclosed { in f-string")
                
                expr_code = rawtt[i+1:j-1].strip()
                
                tokens = lex(expr_code)
                parser = Parser(tokens)
                expr = parser.parse_expression()
                
                parts.append(expr)
                i = j 
            else:
                start = i 
                while i < length and rawtt[i] != '{':
                    i += 1
                if start < i:
                    parts.append(String(rawtt[start:i]))

        return parts
    
    def parse_function_call(self, name):
        self.eat("LPAREN")
        args = [] 
        if self.cur().type != "RPAREN":
            args.append(self.parse_expression())
            while self.cur().type == "COMMA":
                self.eat("COMMA")
                args.append(self.parse_expression())
        self.eat("RPAREN")
        return FunctionCall(name, args)
    
    def parse_pipe_tail(self, expr):
        while self.cur().type == "PIPE":
            self.eat("PIPE")
            right = self.parse_or()
            expr = PipeExpr(expr, right)
        return expr

    # ---------- entry ----------
    def parse(self):
        nodes = []
        while self.cur().type != "EOF":
            if self.cur().type == "NEWLINE":
                self.eat("NEWLINE")
                continue 
            
            stmt = self.statement()
            if stmt is not None:
                nodes.append(stmt)
        
        return nodes 

    # ---------- statements ----------
    def statement(self):
        line = self.cur().line
        node = self._statement()
        if node is not None:
            node.line = line
        return node
    
    def _statement(self):
        t = self.cur()
        
        if t.type == "CLASS":
            return self.parse_class_def()
        if t.type == "FUN" or t.type == "TASK":
            return self.parse_function_def()
        if t.type == "TRY":
            return self.parse_try_catch()
        if t.type == "SUPPOSE":
            return self.parse_suppose()
        if t.type == "ATTEMPT":
            return self.parse_attempt()
        if t.type == "IMPORT":
            self.eat("IMPORT")
            if self.cur().type != "STRING":
                raise ParserError(f"Expected string path after IMPORT, got {self.cur().type}")
            path = self.cur().value 
            self.eat("STRING")
            self.skip_newlines()
            return Import(path)
        if t.type == "RETURN":
            return self.parse_return()
        if t.type == "IF":
            return self.parse_if()
        if t.type == "SWITCH":
            return self.parse_switch()
        if t.type == "WHILE":
            return self.parse_while()
        if t.type == "SAY":
            return self.parse_say()
        if t.type == "SAYF":
            return self.parse_sayf()
        if t.type == "SLEEP":
            return self.parse_sleep()
        if t.type == "FOR":
            return self.parse_for()
        if t.type == "DAMAGE":
            self.eat("DAMAGE")
            target = self.parse_expression()
            amount = self.parse_expression()
            self.skip_newlines()
            return Damage(target, amount)
        if t.type == "BREAK":
            self.eat("BREAK")
            self.skip_newlines()
            return Break()
        if t.type == "CONTINUE":
            self.eat("CONTINUE")
            self.skip_newlines()
            return Continue()
        if t.type == "VAR":
            return self.parse_var_declaration()
        
        if t.type == "AT":
            expr = self.parse_primary()
            
            # Entity action: @player MOVE 1 UP, @player DAMAGE 10, @player HEAL 5
            if self.cur().type in ("MOVE", "DAMAGE", "HEAL"):
                return self.parse_entity_action_from_expr(expr)
            
            # Assignment: @player.x = 5, @player.health = 100
            if self.cur().type == "ASSIGN":
                self.eat("ASSIGN")
                value = self.parse_expression()
                self.skip_newlines()
                return Assignment(expr, value)
            
            # Expression / pipe
            expr = self.parse_pipe_tail(expr)
            self.skip_newlines()
            return expr 
        
        if t.type == "SELF" or t.type == "SUPER":
            expr = self.parse_primary()
            
            if self.cur().type == "ASSIGN":
                self.eat("ASSIGN")
                value = self.parse_expression()
                self.skip_newlines()
                return Assignment(expr, value)
            
            expr = self.parse_pipe_tail(expr)
            self.skip_newlines()
            return expr
        
        if t.type == "IDENT":
            name = t.value 
            next_token = self.tokens[self.pos + 1] if self.pos + 1 < len(self.tokens) else Token("EOF")
            
            # entity action on a variable
            if next_token.type in ("MOVE", "DAMAGE", "HEAL"):
                self.eat("IDENT")
                return self.parse_entity_action_from_expr(Variable(name))

            # attribute assignment
            if next_token and next_token.type == "DOT":
                var_expr = self.parse_primary()
                
                if self.cur().type == "ASSIGN":
                    self.eat("ASSIGN")
                    value = self.parse_expression()
                    self.skip_newlines()
                    return Assignment(var_expr, value)
                else:
                    expr = self.parse_pipe_tail(var_expr)
                    self.skip_newlines()
                    return expr
            
            # idx/slice assignment
            if next_token and next_token.type == "LBRACKET":
                var_expr = self.parse_primary()
                
                if self.cur().type == "ASSIGN":
                    self.eat("ASSIGN")
                    value = self.parse_expression()
                    self.skip_newlines()
                    return Assignment(var_expr, value)
                else:
                    expr = self.parse_pipe_tail(var_expr)
                    self.skip_newlines()
                    return expr

            # compound assignment
            elif next_token and next_token.type == "COMPOUND_OP":
                self.eat("IDENT")
                op_token = self.cur()
                self.eat("COMPOUND_OP")
                value = self.parse_expression()
                self.skip_newlines()
                bin_op = op_token.value[0] # "+=" -> "+" 
                expr = BinaryOp(Variable(name), bin_op, value)
                return Assignment(name, expr)
            
            # regular assignment (name = value)
            elif next_token and next_token.type == "ASSIGN":
                self.eat("IDENT")
                self.eat("ASSIGN")
                value = self.parse_expression()
                self.skip_newlines()
                return Assignment(name, value)
            
            # funccall or funcptrcall
            elif next_token.type == "LPAREN":
                self.eat("IDENT")
                call_node = self.parse_function_call(name)
                if self.cur().type == "LPAREN":
                    args = []
                    self.eat("LPAREN")
                    if self.cur().type != "RPAREN":
                        args.append(self.parse_expression())
                        while self.cur().type == "COMMA":
                            self.eat("COMMA")
                            args.append(self.parse_expression())
                    self.eat("RPAREN")
                    call_node = CallExpr(call_node, args)
                expr = self.parse_pipe_tail(call_node)
                self.skip_newlines()
                return expr
                
            # common variable / pipe
            else:
                self.eat("IDENT")
                expr = self.parse_pipe_tail(Variable(name))
                self.skip_newlines()
                return expr
                
        if t.type == "NEWLINE":
            self.eat("NEWLINE")
            return None

        raise ParserError(f"Unexpected token {t.type} at line {t.line}")

    # ---------- parsers ----------
    def parse_var_declaration(self):
        self.eat("VAR")
        if self.cur().type != "IDENT":
            raise ParserError(f"Expected variable name after VAR, got {self.cur().type}")
        var_name = self.cur().value
        self.eat("IDENT")
        self.eat("ASSIGN")
        value_expr = self.parse_expression()
        self.skip_newlines()
        return Var(var_name, value_expr)
    
    def parse_return(self):
        self.eat("RETURN")
        if self.cur().type in ("NEWLINE", "DEDENT"):
            self.skip_newlines()
            return Return(None)
        value = self.parse_expression()
        self.skip_newlines()
        return Return(value)

    def parse_if(self):
        self.eat("IF")
        condition = self.parse_expression()
        self.skip_newlines()
        self.eat("INDENT")
        
        body = self.parse_block()
        
        elifs = []
        else_body = []
        
        while self.cur().type == "ELIF":
            self.eat("ELIF")
            elif_cond = self.parse_expression()
            self.skip_newlines()
            self.eat("INDENT")
            elif_body = self.parse_block()
            elifs.append((elif_cond, elif_body))
        
        if self.cur().type == "ELSE":
            self.eat("ELSE")
            self.skip_newlines()
            self.eat("INDENT")
            else_body = self.parse_block()
        
        return If(condition, body, elifs, else_body)
        
    def parse_switch(self):
        self.eat("SWITCH")
        subject = self.parse_expression()
        self.skip_newlines()
        self.eat("INDENT")
        
        cases = []
        default_body = None
        
        while self.cur().type != "DEDENT":
            if self.cur().type == "NEWLINE":
                self.eat("NEWLINE")
                continue
            if self.cur().type == "CASE":
                self.eat("CASE")
                case_expr = self.parse_expression()
                self.skip_newlines()
                self.eat("INDENT")
                body = self.parse_block()
                cases.append((case_expr, body))
            elif self.cur().type == "DEFAULT":
                self.eat("DEFAULT")
                self.skip_newlines()
                self.eat("INDENT")
                default_body = self.parse_block()
            else:
                raise ParserError(f"Expected CASE or DEFAULT in SWITCH, got {self.cur().type}")
        
        self.eat("DEDENT")
        self.skip_newlines()
        return Switch(subject, cases, default_body)
    
    def parse_while(self):
        self.eat("WHILE")
        condition = self.parse_expression()
        self.eat("DO")
        self.skip_newlines()
        self.eat("INDENT")
        
        body = self.parse_block()
        return While(condition, body)
    
    def parse_function_def(self):
        if self.cur().type == "TASK":
            self.eat("TASK")
        else:
            self.eat("FUN")
        name = self.cur().value
        self.eat("IDENT")
        self.eat("LPAREN")
        
        params = []
        
        # Parse parameters 
        if self.cur().type != "RPAREN":
            while self.cur().type != "RPAREN":
                # parameter name MUST be IDENT
                if self.cur().type != "IDENT":
                    raise ParserError(
                        f"Expected parameter name (IDENT), got {self.cur().type} "
                        f"at line {self.cur().line}"
                    )
                param_name = self.cur().value
                self.eat("IDENT")
                
                param_type = None 
                default_value = None 
                
                # Parse type annotation (param: TYPE) — pakai COLON
                if self.cur().type == "COLON":
                    self.eat("COLON")
                    if self.cur().type in ("STR", "INT", "LIST", "BOOL", "NUM"):
                        param_type = self.cur().type
                        self.eat(param_type)
                    else:
                        raise ParserError(
                            f"Expected type (STR/INT/LIST/BOOL/NUM) after ':', "
                            f"got {self.cur().type} at line {self.cur().line}"
                        )
                
                # Parse default value (= value)
                if self.cur().type == "ASSIGN":
                    self.eat("ASSIGN")
                    default_value = self.parse_expression()
                
                # Create Parameter object 
                params.append(Parameter(param_name, param_type, default_value))
                
                # Check for comma 
                if self.cur().type == "COMMA":
                    self.eat("COMMA")
                elif self.cur().type != "RPAREN":
                    raise ParserError(
                        f"Expected ',' or ')' in function parameters, "
                        f"got {self.cur().type} at line {self.cur().line}"
                    )
                
        self.eat("RPAREN")
        self.skip_newlines()
        self.eat("INDENT")
            
        # parse body 
        body = self.parse_block()
        self.skip_newlines()
            
        return FunctionDef(name, params, body)
    
    def parse_class_def(self):
        self.eat("CLASS")
        if self.cur().type != "IDENT":            
            raise ParserError(f"Expected class name after CLASS, got {self.cur().type}")
        
        name = self.cur().value 
        self.eat("IDENT")
        
        parent = None
        if self.cur().type == "EXTENDS":
            self.eat("EXTENDS")
            # parent can IDENT (local class) or module.Class (Attribute)
            if self.cur().type != "IDENT":
                raise ParserError("Expected class name after EXTENDS")
            parent_name = self.cur().value 
            self.eat("IDENT")
            if self.cur().type == "DOT":
                self.eat("DOT")
                if self.cur().type != "IDENT":
                    raise ParserError("Expected attribute name after '.'")
                attr = self.cur().value 
                self.eat("IDENT")
                parent = Attribute(Variable(parent_name), attr)
            else:
                parent = parent_name
                
        self.skip_newlines()
        self.eat("INDENT")
        
        body = []
        while self.cur().type != "DEDENT":
            if self.cur().type == "NEWLINE":
                self.eat("NEWLINE")
                continue 
            if self.cur().type == "VAR":
                body.append(self.parse_var_declaration())
            elif self.cur().type in ("FUN", "TASK"):
                body.append(self.parse_function_def())
            else:
                raise ParserError(f"Only VAR and TASK allowed in CLASS body, got {self.cur().type}")
        self.eat("DEDENT")
        self.skip_newlines()

        return ClassDef(name, parent, body)
    
    def parse_speculative_block(self, keyword):
        self.eat(keyword)
        self.skip_newlines()
        self.eat("INDENT")
        body = self.parse_block()
        self.skip_newlines()
        return body
    
    def parse_verdict(self, keyword, owner):
        if self.cur().type != keyword:
            raise ParserError(
                f"{owner} requires '{keyword} IF <condition>' at line {self.cur().line}"
            )
        self.eat(keyword)
        self.eat("IF")
        condition = self.parse_expression()
        self.skip_newlines()
        return condition
    
    def parse_suppose(self):
        body = self.parse_speculative_block("SUPPOSE")
        return Suppose(body, self.parse_verdict("KEEP", "SUPPOSE"))
    

    def parse_attempt(self):
        branches = [self.parse_speculative_block("ATTEMPT")]
        while self.cur().type == "OTHERWISE":
            branches.append(self.parse_speculative_block("OTHERWISE"))
        return Attempt(branches, self.parse_verdict("PASS", "ATTEMPT"))
    
    def parse_try_catch(self):
        self.eat("TRY")
        self.skip_newlines()
        self.eat("INDENT")
        try_body = self.parse_block()
        # try_body must have at least 1 statement
        if not try_body:
            raise ParserError("TRY body cannot be empty")
        
        catch_var = None
        catch_body = []
        finally_body = []
        
        # Optional CATCH
        if self.cur().type == "CATCH":
            self.eat("CATCH")
            if self.cur().type != "IDENT":
                raise ParserError(
                    f"Expected error variable name after CATCH, "
                    f"got {self.cur().type} at line {self.cur().line}"
                )
            catch_var = self.cur().value
            self.eat("IDENT")
            self.skip_newlines()
            self.eat("INDENT")
            catch_body = self.parse_block()
        
        # Optional FINALLY
        if self.cur().type == "FINALLY":
            self.eat("FINALLY")
            self.skip_newlines()
            self.eat("INDENT")
            finally_body = self.parse_block()
        
        # Must have at least CATCH or FINALLY
        if catch_var is None and not finally_body:
            raise ParserError(
                "TRY requires at least one CATCH or FINALLY block"
            )
        
        self.skip_newlines()
        return TryCatch(try_body, catch_var, catch_body, finally_body)
            
    def parse_say(self):
        self.eat("SAY")
        # Selalu parse sebagai expression — biar SAY "a" + "b" jalan
        expr = self.parse_expression()
        self.skip_newlines()
        return Say(expr)

    def parse_sayf(self):
        self.eat("SAYF")
        raw_text = self.cur().value
        self.eat("STRING")
        parts = self.parse_fstring_parts(raw_text)
        self.skip_newlines()
        return SayF(parts)

    def parse_sleep(self):
        self.eat("SLEEP")
        duration = self.parse_expression()
        
        if self.cur().type != "TIME_UNIT":
            raise ParserError("Expected time unit after SLEEP duration")
        
        unit = self.cur().value 
        self.eat("TIME_UNIT")
        
        self.skip_newlines()
        return Sleep(duration, String(unit))

    def parse_for(self):
        self.eat("FOR")
        var_name = self.cur().value 
        self.eat("IDENT")
        self.eat("IN")
        times = self.parse_expression()
        self.skip_newlines()
        self.eat("INDENT")
        
        body = self.parse_block()
        return For(var_name, times, body)


# ---------- public API ----------
def parse(tokens):
    return Parser(tokens).parse()