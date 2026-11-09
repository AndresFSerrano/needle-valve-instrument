import ast
from dataclasses import dataclass

import numpy as np

VOLUME_NAME = "V"
FUNCTIONS = {
    "exp": np.exp,
    "log": np.log,
    "ln": np.log,
    "log10": np.log10,
    "sqrt": np.sqrt,
    "sin": np.sin,
    "cos": np.cos,
    "tan": np.tan,
    "abs": np.abs,
}
OPERATORS = {
    ast.Add: np.add,
    ast.Sub: np.subtract,
    ast.Mult: np.multiply,
    ast.Div: np.divide,
    ast.Pow: np.power,
}


class ExpressionError(ValueError):
    pass


@dataclass(frozen=True)
class Formula:
    text: str
    tree: ast.AST
    parameters: tuple

    def evaluate(self, volume, values):
        names = dict(zip(self.parameters, values, strict=True))
        names[VOLUME_NAME] = volume
        with np.errstate(all="ignore"):
            return _evaluate(self.tree, names)


def parse_formula(text):
    cleaned = text.strip().replace("^", "**").replace(",", ".")
    if not cleaned:
        raise ExpressionError("Falta la fórmula")
    try:
        tree = ast.parse(cleaned, mode="eval").body
    except SyntaxError as error:
        raise ExpressionError("La fórmula no se entiende") from error
    parameters = []
    _check(tree, parameters)
    if VOLUME_NAME not in _names(tree):
        raise ExpressionError("La fórmula debe usar V")
    if not parameters:
        raise ExpressionError("La fórmula necesita al menos un parámetro")
    return Formula(text.strip(), tree, tuple(parameters))


def _names(tree):
    return {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}


def _check(node, parameters):
    if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
        return
    if isinstance(node, ast.Name):
        if node.id != VOLUME_NAME and node.id not in FUNCTIONS and node.id not in parameters:
            parameters.append(node.id)
        return
    if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
        _check(node.left, parameters)
        _check(node.right, parameters)
        return
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub | ast.UAdd):
        _check(node.operand, parameters)
        return
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in FUNCTIONS
        and len(node.args) == 1
        and not node.keywords
    ):
        _check(node.args[0], parameters)
        return
    raise ExpressionError("La fórmula tiene algo que no se puede usar")


def _evaluate(node, names):
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return names[node.id]
    if isinstance(node, ast.BinOp):
        return OPERATORS[type(node.op)](_evaluate(node.left, names), _evaluate(node.right, names))
    if isinstance(node, ast.UnaryOp):
        value = _evaluate(node.operand, names)
        return -value if isinstance(node.op, ast.USub) else value
    return FUNCTIONS[node.func.id](_evaluate(node.args[0], names))
