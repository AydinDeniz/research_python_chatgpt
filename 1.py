
"""
1.py — Safe expression evaluator (prevents arbitrary code execution).
Supports arithmetic operations and selected math functions via AST whitelisting.
"""

import ast
import operator as op
import math

# Allowed operators and their implementations
_OPS = {
    ast.Add: op.add,
    ast.Sub: op.sub,
    ast.Mult: op.mul,
    ast.Div: op.truediv,
    ast.FloorDiv: op.floordiv,
    ast.Mod: op.mod,
    ast.Pow: op.pow,
    ast.USub: op.neg,
    ast.UAdd: op.pos,
}

# Whitelisted names from math
_MATH_NAMES = {
    k: getattr(math, k) for k in [
        "pi", "e", "tau", "inf", "nan",
        "sin", "cos", "tan",
        "asin", "acos", "atan", "atan2",
        "sinh", "cosh", "tanh",
        "log", "log10", "log2",
        "exp", "sqrt", "ceil", "floor", "fabs",
        "factorial", "degrees", "radians"
    ]
}

class SafeEval(ast.NodeVisitor):
    def __init__(self, names=None):
        self.names = dict(_MATH_NAMES)
        if names:
            # Allow passing constant-like variables only (numbers)
            for k, v in names.items():
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    self.names[k] = float(v)
                else:
                    raise ValueError("Only numeric variables are allowed.")

    def visit(self, node):
        if isinstance(node, (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Num, ast.Constant,
                             ast.Call, ast.Name, ast.Load, ast.Pow)):
            return super().visit(node)
        raise ValueError(f"Disallowed node: {type(node).__name__}")

    def visit_Expression(self, node):
        return self.visit(node.body)

    def visit_Constant(self, node):
        # Allow only ints/floats
        if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return float(node.value)
        raise ValueError("Only numeric constants are allowed.")

    # For Python <3.8 compatibility (Num nodes)
    def visit_Num(self, node):  # pragma: no cover
        return float(node.n)

    def visit_Name(self, node):
        if node.id in self.names:
            return self.names[node.id]
        raise ValueError(f"Unknown name: {node.id}")

    def visit_UnaryOp(self, node):
        if type(node.op) not in _OPS:
            raise ValueError("Operator not allowed")
        return _OPS[type(node.op)](self.visit(node.operand))

    def visit_BinOp(self, node):
        if type(node.op) not in _OPS:
            raise ValueError("Operator not allowed")
        left = self.visit(node.left)
        right = self.visit(node.right)
        return _OPS[type(node.op)](left, right)

    def visit_Call(self, node):
        # Only allow calling whitelisted math functions with positional numeric args
        if not isinstance(node.func, ast.Name):
            raise ValueError("Only simple function calls allowed")
        fname = node.func.id
        if fname not in self.names or not callable(self.names[fname]):
            raise ValueError(f"Function {fname} not allowed")
        if node.keywords:
            raise ValueError("Keyword arguments not allowed")
        args = [self.visit(arg) for arg in node.args]
        return self.names[fname](*args)

def safe_eval(expr: str, names=None) -> float:
    """
    Evaluate a math expression safely.
    >>> safe_eval("2 + 3*4")
    14.0
    >>> safe_eval("sin(pi/2)")
    1.0
    """
    tree = ast.parse(expr, mode="eval")
    return SafeEval(names).visit(tree)

if __name__ == "__main__":
    import sys, json
    if len(sys.argv) < 2:
        print("Usage: python 1.py "<expression>" [json_vars]")
        print("Example: python 1.py "sin(pi/4)**2 + cos(pi/4)**2"")
        sys.exit(1)
    expr = sys.argv[1]
    vars_json = sys.argv[2] if len(sys.argv) >= 3 else None
    names = json.loads(vars_json) if vars_json else None
    try:
        result = safe_eval(expr, names)
        # Print with full precision but normalized
        print(f"{result:.12g}")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(2)
