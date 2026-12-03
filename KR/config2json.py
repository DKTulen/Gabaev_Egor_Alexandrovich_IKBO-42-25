import argparse
import json
import math
import re
import sys


MOD_ARGS_COUNT = 2
SQRT_ARGS_COUNT = 1


TOKEN_RE = re.compile(r"""
    \s+
  | (?P<num>[+-]?(?:[1-9][0-9]*|0))
  | (?P<kw>table|mod|sqrt)
  | (?P<name>[A-Z]+)
  | (?P<op>\$\[|=>|<-|[\[\]()+\-,;])
""", re.VERBOSE)


class ConfigSyntaxError(Exception):
    pass


def tokenize(text):
    text = re.sub(r"(?m)^C\s.*$", "", text)
    tokens = []
    pos = 0

    while pos < len(text):
        match = TOKEN_RE.match(text, pos)

        if match is None:
            raise ConfigSyntaxError(
                f"неизвестный символ {text[pos]!r} "
                f"в позиции {pos}"
            )

        pos = match.end()

        if match.lastgroup:
            tokens.append((match.lastgroup, match.group()))

    return tokens


def apply_function(func, args):
    if func == "mod":
        if len(args) != MOD_ARGS_COUNT:
            raise ConfigSyntaxError(
                "mod() принимает 2 аргумента"
            )

        if args[1] == 0:
            raise ConfigSyntaxError(
                "mod(): деление на ноль"
            )

        return args[0] % args[1]

    if len(args) != SQRT_ARGS_COUNT:
        raise ConfigSyntaxError(
            "sqrt() принимает 1 аргумент"
        )

    if args[0] < 0:
        raise ConfigSyntaxError(
            "sqrt(): отрицательный аргумент"
        )

    root = math.sqrt(args[0])

    return int(root) if root.is_integer() else root


class Parser:

    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0
        self.constants = {}

    def _peek(self):
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]

        return ("eof", "")

    def _next(self):
        token = self._peek()
        self.pos += 1
        return token

    def _expect(self, value):
        _, text = self._next()

        if text != value:
            raise ConfigSyntaxError(
                f"ожидалось {value!r}, найдено {text!r}"
            )

    def parse_program(self):
        while self._is_declaration():
            self._declaration()

        result = self._value()

        if self._peek()[0] != "eof":
            raise ConfigSyntaxError(
                f"лишний текст: {self._peek()[1]!r}"
            )

        return result

    def _is_declaration(self):
        return (
            self.pos + 1 < len(self.tokens)
            and self.tokens[self.pos][0] == "name"
            and self.tokens[self.pos + 1][1] == "<-"
        )

    def _declaration(self):
        _, name = self._next()

        self._expect("<-")

        self.constants[name] = self._value()

        self._expect(";")

    def _value(self):
        kind, text = self._peek()

        if kind == "num":
            self._next()
            return int(text)

        if kind == "kw" and text == "table":
            return self._table()

        if text == "$[":
            self._next()

            value = self._expr()

            self._expect("]")

            return value

        raise ConfigSyntaxError(
            f"ожидалось значение, найдено {text!r}"
        )

    def _table(self):
        self._expect("table")
        self._expect("(")

        result = {}

        if self._peek()[1] != ")":
            while True:
                kind, key = self._next()

                if kind != "name":
                    raise ConfigSyntaxError(
                        f"ожидалось имя, найдено {key!r}"
                    )

                self._expect("=>")

                result[key] = self._value()

                if self._peek()[1] != ",":
                    break

                self._next()

        self._expect(")")

        return result

    def _expr(self):
        value = self._term()

        while self._peek()[1] in ("+", "-"):
            _, op = self._next()

            right = self._term()

            if op == "+":
                value += right
            else:
                value -= right

        return value

    def _term(self):
        kind, text = self._next()

        if kind == "num":
            return int(text)

        if kind == "name":
            return self._constant(text)

        if kind == "kw" and text in ("mod", "sqrt"):
            return self._call(text)

        raise ConfigSyntaxError(
            f"ожидался операнд, найдено {text!r}"
        )

    def _constant(self, name):
        if name not in self.constants:
            raise ConfigSyntaxError(
                f"константа {name} не объявлена"
            )

        value = self.constants[name]

        if not isinstance(value, (int, float)):
            raise ConfigSyntaxError(
                f"константа {name} не является числом"
            )

        return value

    def _call(self, func):
        self._expect("(")

        args = [self._expr()]

        while self._peek()[1] == ",":
            self._next()
            args.append(self._expr())

        self._expect(")")

        return apply_function(func, args)


def translate(text):
    return Parser(tokenize(text)).parse_program()


def main(argv=None):
    cli = argparse.ArgumentParser()

    cli.add_argument(
        "-i",
        "--input",
        required=True
    )

    args = cli.parse_args(argv)

    with open(args.input, encoding="utf-8") as source:
        text = source.read()

    try:
        result = translate(text)

    except ConfigSyntaxError as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1

    print(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2
        )
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())
