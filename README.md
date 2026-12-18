# Nobu

**Nobu** is a tiny, custom-designed programming language built as a learning project.
It is implemented in Python and runs `.nobu` source files with a tree-walk interpreter.

- Version: `0.1.0`
- Runtime: Python 3.10+
- Dependencies: none

## Run

From the project folder:

```powershell
python main.py examples/hello.nobu
python main.py examples/basics.nobu
```

## Language tour

### Output

```nobu
say("Hello")
say("Score:", 100)
```

### Variables and data types

Variables are created with `store`. Types are inferred from the value.

```nobu
store name = "Nobu"     # string
store age = 16          # number (integer)
store ratio = 1.5       # number (decimal)
store ready = true      # boolean
store missing = nil     # no value
```

### Operators

Arithmetic: `+ - * / %`

Comparison: `== != < <= > >=`

Logic: `&& || !` (also `and`, `or`, `not`)

```nobu
store result = 2 + 3 * 4
say(result)
say(10 > 4 && 3 != 0)
```

### Conditions

```nobu
when (age >= 18) {
    say("Adult")
} elsewise {
    say("Under 18")
}
```

### Loops

A condition loop:

```nobu
store count = 0
loop (count < 3) {
    say(count)
    count += 1
}
```

Loop through an array:

```nobu
each item in [4, 8, 12] {
    say(item)
}
```

`break` and `continue` are supported inside loops.

### Arrays

```nobu
store colors = ["red", "green", "blue"]
say(colors[0])
say(size(colors))
```

Array indexes start at zero.

### Objects

Object literals use Nobu's `thing { ... }` form:

```nobu
store user = thing {
    name: "Nobu",
    age: 16
}
say(user.name)
```

### Functions

Functions are declared with `task`, return values with `send`:

```nobu
task multiply(a, b) {
    send a * b
}

say(multiply(6, 7))
```

### Built-in helpers

- `size(value)` — length of an array, string, or object
- `text(value)` — convert a value to text
- `number(value)` — convert a value to a number

## Current v0.1 limitations

This is an educational first version, not a production language. It currently has no static type checker, modules, classes, file I/O, standard library, or polished diagnostics. Arrays and objects support reading values; mutation of their individual entries is not implemented yet.

## Project structure

```text
nobu/
├── main.py
├── nobu/
│   ├── __init__.py
│   └── interpreter.py
├── examples/
│   ├── hello.nobu
│   └── basics.nobu
├── tests/
└── README.md
```

The interpreter contains a lexer, recursive-descent parser, AST nodes, environments, and evaluator.
