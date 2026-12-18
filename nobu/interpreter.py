"""
Nobu language v0.1
A small, dependency-free tree-walk interpreter.
"""
from __future__ import annotations
import re
import sys
from dataclasses import dataclass


class NobuError(Exception):
    pass


@dataclass
class Token:
    kind: str
    value: object
    line: int
    column: int


TOKEN_RE = re.compile(
    r'(?P<SPACE>[ \t\r]+)|'
    r'(?P<NEWLINE>\n)|'
    r'(?P<COMMENT>\#.*)|'
    r'(?P<NUMBER>\d+(?:\.\d+)?)|'
    r'(?P<STRING>"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')|'
    r'(?P<IDENT>[A-Za-z_][A-Za-z0-9_]*)|'
    r'(?P<OP>==|!=|<=|>=|&&|\|\||\+=|-=|\*=|/=|[+\-*/%<>=!])|'
    r'(?P<PUNCT>[(){}\[\],:.])'
)


def lex(source: str) -> list[Token]:
    tokens = []
    pos, line, col = 0, 1, 1
    while pos < len(source):
        match = TOKEN_RE.match(source, pos)
        if not match:
            raise NobuError(f"Unexpected character {source[pos]!r} at {line}:{col}")
        kind = match.lastgroup
        raw = match.group()
        if kind == "NEWLINE":
            tokens.append(Token("NEWLINE", raw, line, col))
            line, col = line + 1, 1
        else:
            if kind not in ("SPACE", "COMMENT"):
                value = raw
                if kind == "NUMBER":
                    value = float(raw) if "." in raw else int(raw)
                    kind = "NUMBER"
                elif kind == "STRING":
                    # Decode common escapes without evaluating arbitrary Python.
                    body = raw[1:-1]
                    value = bytes(body, "utf-8").decode("unicode_escape")
                elif kind == "IDENT" and raw in ("true", "false", "nil"):
                    kind = "LITERAL"
                    value = {"true": True, "false": False, "nil": None}[raw]
                tokens.append(Token(kind, value, line, col))
            col += len(raw)
        pos = match.end()
    tokens.append(Token("EOF", None, line, col))
    return tokens


@dataclass
class Node:
    kind: str
    value: object = None
    children: list = None


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.i = 0

    def peek(self):
        return self.tokens[self.i]

    def check(self, *values):
        t = self.peek()
        return t.kind in values or t.value in values

    def advance(self):
        t = self.peek()
        if t.kind != "EOF":
            self.i += 1
        return t

    def match(self, *values):
        if self.check(*values):
            return self.advance()
        return None

    def expect(self, value, message=None):
        t = self.match(value)
        if not t:
            here = self.peek()
            raise NobuError(message or f"Expected {value!r} at {here.line}:{here.column}, got {here.value!r}")
        return t

    def skip_lines(self):
        while self.match("NEWLINE", ";"):
            pass

    def parse(self):
        statements = []
        self.skip_lines()
        while not self.check("EOF"):
            statements.append(self.statement())
            self.skip_lines()
        return Node("block", children=statements)

    def statement(self):
        if self.match("store"):
            name = self.expect("IDENT", "Expected a variable name after 'store'").value
            self.expect("=")
            return Node("store", name, [self.expression()])
        if self.match("say"):
            self.expect("(")
            args = self.arguments_after_open()
            return Node("say", children=args)
        if self.match("when"):
            self.expect("(")
            condition = self.expression()
            self.expect(")")
            yes = self.block()
            no = Node("block", children=[])
            if self.match("elsewise"):
                no = self.block()
            return Node("if", children=[condition, yes, no])
        if self.match("loop"):
            self.expect("(")
            condition = self.expression()
            self.expect(")")
            return Node("while", children=[condition, self.block()])
        if self.match("each"):
            name = self.expect("IDENT", "Expected loop variable after 'each'").value
            self.expect("in")
            iterable = self.expression()
            return Node("each", name, [iterable, self.block()])
        if self.match("task"):
            name = self.expect("IDENT", "Expected function name").value
            self.expect("(")
            params = []
            if not self.check(")"):
                while True:
                    params.append(self.expect("IDENT", "Expected parameter name").value)
                    if not self.match(","):
                        break
            self.expect(")")
            return Node("function", name, [params, self.block()])
        if self.match("send"):
            if self.check("NEWLINE", "}", "EOF", ";"):
                return Node("return", children=[Node("literal", None)])
            return Node("return", children=[self.expression()])
        if self.match("break"):
            return Node("break")
        if self.match("continue"):
            return Node("continue")
        expr = self.expression()
        if self.match("="):
            if expr.kind != "variable":
                raise NobuError("Only variables can be assigned with '='")
            return Node("assign", expr.value, [self.expression()])
        if self.match("+=", "-=", "*=", "/="):
            op = self.tokens[self.i - 1].value
            if expr.kind != "variable":
                raise NobuError("Compound assignment needs a variable")
            return Node("compound", (expr.value, op), [self.expression()])
        return Node("expression", children=[expr])

    def block(self):
        self.expect("{", "Expected '{' to start a block")
        self.skip_lines()
        body = []
        while not self.check("}", "EOF"):
            body.append(self.statement())
            self.skip_lines()
        self.expect("}", "Expected '}' to close block")
        return Node("block", children=body)

    def arguments_after_open(self):
        args = []
        if not self.check(")"):
            while True:
                args.append(self.expression())
                if not self.match(","):
                    break
        self.expect(")")
        return args

    PRECEDENCE = {
        "||": 1, "or": 1,
        "&&": 2, "and": 2,
        "==": 3, "!=": 3,
        "<": 4, "<=": 4, ">": 4, ">=": 4,
        "+": 5, "-": 5,
        "*": 6, "/": 6, "%": 6,
    }

    def expression(self, min_prec=0):
        left = self.prefix()
        while True:
            t = self.peek()
            op = t.value
            if t.kind == "IDENT" and op in ("and", "or"):
                pass
            elif t.kind != "OP":
                break
            prec = self.PRECEDENCE.get(op, -1)
            if prec < min_prec:
                break
            self.advance()
            right = self.expression(prec + 1)
            left = Node("binary", op, [left, right])
        return left

    def prefix(self):
        if self.match("!", "-"):
            op = self.tokens[self.i - 1].value
            return Node("unary", op, [self.expression(7)])
        # `thing { ... }` is Nobu's object-literal form, so recognize it
        # before the general identifier case below.
        if self.check("IDENT") and self.peek().value == "thing":
            self.advance()
            self.expect("{")
            pairs = []
            self.skip_lines()
            while not self.check("}"):
                key = self.advance()
                if key.kind not in ("IDENT", "STRING"):
                    raise NobuError("Object keys must be names or strings")
                self.expect(":")
                pairs.append((key.value, self.expression()))
                if not self.match(","):
                    self.skip_lines()
                    if not self.check("}"):
                        raise NobuError("Expected ',' between object fields")
                self.skip_lines()
            self.expect("}")
            return Node("object", children=pairs)
        if self.match("NUMBER", "STRING", "LITERAL"):
            t = self.tokens[self.i - 1]
            return Node("literal", t.value)
        if self.match("IDENT"):
            name = self.tokens[self.i - 1].value
            if name == "not":
                return Node("unary", "!", [self.expression(7)])
            node = Node("variable", name)
            while True:
                if self.match("("):
                    node = Node("call", children=[node, self.arguments_after_open()])
                elif self.match("["):
                    index = self.expression()
                    self.expect("]")
                    node = Node("index", children=[node, index])
                elif self.match("."):
                    key = self.expect("IDENT", "Expected property name after '.'").value
                    node = Node("property", key, [node])
                else:
                    break
            return node
        if self.match("("):
            expr = self.expression()
            self.expect(")")
            return expr
        if self.match("["):
            values = []
            if not self.check("]"):
                while True:
                    values.append(self.expression())
                    if not self.match(","):
                        break
            self.expect("]")
            return Node("array", children=values)
        t = self.peek()
        raise NobuError(f"Expected an expression at {t.line}:{t.column}, got {t.value!r}")


class Environment:
    def __init__(self, parent=None):
        self.values = {}
        self.parent = parent

    def define(self, name, value):
        self.values[name] = value

    def get(self, name):
        if name in self.values:
            return self.values[name]
        if self.parent:
            return self.parent.get(name)
        raise NobuError(f"Unknown name: {name}")

    def assign(self, name, value):
        if name in self.values:
            self.values[name] = value
        elif self.parent:
            self.parent.assign(name, value)
        else:
            raise NobuError(f"Cannot assign unknown name: {name}")


class ReturnSignal(Exception):
    def __init__(self, value):
        self.value = value


class BreakSignal(Exception):
    pass


class ContinueSignal(Exception):
    pass


@dataclass
class UserFunction:
    name: str
    params: list
    body: Node
    closure: Environment


class Interpreter:
    def __init__(self):
        self.globals = Environment()
        self.globals.define("size", lambda x: len(x))
        self.globals.define("text", lambda x: str(x))
        self.globals.define("number", self.to_number)

    @staticmethod
    def to_number(value):
        try:
            return float(value) if "." in str(value) else int(value)
        except (ValueError, TypeError):
            raise NobuError(f"Cannot convert {value!r} to a number")

    def run(self, tree):
        self.execute(tree, self.globals)

    def execute(self, node, env):
        k = node.kind
        if k == "block":
            for statement in node.children:
                self.execute(statement, env)
        elif k == "store":
            env.define(node.value, self.evaluate(node.children[0], env))
        elif k == "assign":
            env.assign(node.value, self.evaluate(node.children[0], env))
        elif k == "compound":
            name, op = node.value
            old = env.get(name)
            right = self.evaluate(node.children[0], env)
            env.assign(name, self.binary(op[0], old, right))
        elif k == "say":
            print(*(self.evaluate(x, env) for x in node.children))
        elif k == "if":
            branch = node.children[1] if self.truthy(self.evaluate(node.children[0], env)) else node.children[2]
            self.execute(branch, Environment(env))
        elif k == "while":
            while self.truthy(self.evaluate(node.children[0], env)):
                try:
                    self.execute(node.children[1], Environment(env))
                except ContinueSignal:
                    continue
                except BreakSignal:
                    break
        elif k == "each":
            values = self.evaluate(node.children[0], env)
            for value in values:
                loop_env = Environment(env)
                loop_env.define(node.value, value)
                try:
                    self.execute(node.children[1], loop_env)
                except ContinueSignal:
                    continue
                except BreakSignal:
                    break
        elif k == "function":
            env.define(node.value, UserFunction(node.value, node.children[0], node.children[1], env))
        elif k == "return":
            raise ReturnSignal(self.evaluate(node.children[0], env))
        elif k == "break":
            raise BreakSignal()
        elif k == "continue":
            raise ContinueSignal()
        elif k == "expression":
            self.evaluate(node.children[0], env)
        else:
            raise NobuError(f"Unknown statement type: {k}")

    def evaluate(self, node, env):
        k = node.kind
        if k == "literal":
            return node.value
        if k == "variable":
            return env.get(node.value)
        if k == "array":
            return [self.evaluate(x, env) for x in node.children]
        if k == "object":
            return {key: self.evaluate(value, env) for key, value in node.children}
        if k == "unary":
            value = self.evaluate(node.children[0], env)
            return not self.truthy(value) if node.value == "!" else -value
        if k == "binary":
            left = self.evaluate(node.children[0], env)
            if node.value in ("&&", "and") and not self.truthy(left):
                return left
            if node.value in ("||", "or") and self.truthy(left):
                return left
            right = self.evaluate(node.children[1], env)
            return self.binary(node.value, left, right)
        if k == "call":
            callee = self.evaluate(node.children[0], env)
            args = [self.evaluate(x, env) for x in node.children[1]]
            if isinstance(callee, UserFunction):
                if len(args) != len(callee.params):
                    raise NobuError(f"{callee.name} expects {len(callee.params)} argument(s), got {len(args)}")
                local = Environment(callee.closure)
                for name, value in zip(callee.params, args):
                    local.define(name, value)
                try:
                    self.execute(callee.body, local)
                except ReturnSignal as result:
                    return result.value
                return None
            if callable(callee):
                try:
                    return callee(*args)
                except TypeError as e:
                    raise NobuError(str(e))
            raise NobuError("This value cannot be called")
        if k == "index":
            target = self.evaluate(node.children[0], env)
            index = self.evaluate(node.children[1], env)
            try:
                return target[index]
            except (IndexError, KeyError, TypeError) as e:
                raise NobuError(f"Invalid index: {e}")
        if k == "property":
            target = self.evaluate(node.children[0], env)
            if not isinstance(target, dict) or node.value not in target:
                raise NobuError(f"Object has no property {node.value!r}")
            return target[node.value]
        raise NobuError(f"Unknown expression type: {k}")

    @staticmethod
    def truthy(value):
        return bool(value)

    @staticmethod
    def binary(op, a, b):
        try:
            if op == "+": return a + b
            if op == "-": return a - b
            if op == "*": return a * b
            if op == "/": return a / b
            if op == "%": return a % b
            if op == "==": return a == b
            if op == "!=": return a != b
            if op == "<": return a < b
            if op == "<=": return a <= b
            if op == ">": return a > b
            if op == ">=": return a >= b
            if op in ("&&", "and"): return bool(a) and bool(b)
            if op in ("||", "or"): return bool(a) or bool(b)
        except (TypeError, ZeroDivisionError) as e:
            raise NobuError(f"Operator {op!r} failed: {e}")
        raise NobuError(f"Unknown operator: {op}")


def run_source(source: str):
    tokens = lex(source)
    tree = Parser(tokens).parse()
    Interpreter().run(tree)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("Nobu v0.1 | usage: python main.py <file.nobu>")
        return 2
    path = argv[0]
    if not path.endswith(".nobu"):
        print("Nobu files must use the .nobu extension")
        return 2
    try:
        with open(path, "r", encoding="utf-8") as f:
            run_source(f.read())
    except (OSError, NobuError) as e:
        print(f"Nobu error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
