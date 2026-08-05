# complexity_engine.py
# Defines symbolic complexity classes and the rules for combining them.

from enum import IntEnum
from dataclasses import dataclass


# ---------------------------------------------------------------------------
# Complexity hierarchy — higher value = higher complexity
# ---------------------------------------------------------------------------
class ComplexityLevel(IntEnum):
    CONSTANT       = 0   # O(1)
    LOG            = 1   # O(log n)
    LINEAR         = 2   # O(n)
    LINEARITHMIC   = 3   # O(n log n)
    QUADRATIC      = 4   # O(n^2)
    CUBIC          = 5   # O(n^3)
    POLYNOMIAL     = 6   # O(n^k)  k > 3
    EXPONENTIAL    = 7   # O(2^n)
    UNKNOWN        = 8   # O(?)


# ---------------------------------------------------------------------------
# Complexity node
# ---------------------------------------------------------------------------
@dataclass
class Complexity:
    level: ComplexityLevel
    label: str          # human-readable Big-O string
    exponent: int = 1   # used only for POLYNOMIAL level

    def __repr__(self):
        return self.label


# ---------------------------------------------------------------------------
# Pre-built singletons
# ---------------------------------------------------------------------------
O1        = Complexity(ComplexityLevel.CONSTANT,     "O(1)")
OLOGN     = Complexity(ComplexityLevel.LOG,          "O(log n)")
ON        = Complexity(ComplexityLevel.LINEAR,       "O(n)")
ONLOGN    = Complexity(ComplexityLevel.LINEARITHMIC, "O(n log n)")
ON2       = Complexity(ComplexityLevel.QUADRATIC,    "O(n^2)")
ON3       = Complexity(ComplexityLevel.CUBIC,        "O(n^3)")
O2N       = Complexity(ComplexityLevel.EXPONENTIAL,  "O(2^n)")
OUNKNOWN  = Complexity(ComplexityLevel.UNKNOWN,      "O(?)")


def from_label(label: str) -> Complexity:
    """Parse a complexity label string back to a Complexity object."""
    mapping = {
        "O(1)":       O1,
        "O(log n)":   OLOGN,
        "O(n)":       ON,
        "O(n log n)": ONLOGN,
        "O(n^2)":     ON2,
        "O(n^3)":     ON3,
        "O(2^n)":     O2N,
        "O(?)":       OUNKNOWN,
    }
    return mapping.get(label, OUNKNOWN)


def polynomial(k: int) -> Complexity:
    """Return O(n^k) for arbitrary integer exponent k."""
    if k <= 0: return O1
    if k == 1: return ON
    if k == 2: return ON2
    if k == 3: return ON3
    return Complexity(ComplexityLevel.POLYNOMIAL, f"O(n^{k})", exponent=k)


# ---------------------------------------------------------------------------
# Combination rules
# ---------------------------------------------------------------------------

def combine_sequential(a: Complexity, b: Complexity) -> Complexity:
    """
    Sequential blocks: keep the dominant (higher) complexity.
    e.g. O(n) + O(n^2) → O(n^2)
    """
    # Unknown absorbs everything (we don't know, so we stay conservative)
    if a.level == ComplexityLevel.UNKNOWN or b.level == ComplexityLevel.UNKNOWN:
        return OUNKNOWN
    return a if a.level >= b.level else b


def combine_nested(outer: Complexity, inner: Complexity) -> Complexity:
    """
    Nested constructs: multiply complexities.
    e.g. O(n) * O(n) → O(n^2);  O(n) * O(log n) → O(n log n)
    """
    if outer.level == ComplexityLevel.UNKNOWN or inner.level == ComplexityLevel.UNKNOWN:
        return OUNKNOWN

    # Constant * anything = anything
    if outer.level == ComplexityLevel.CONSTANT:
        return inner
    if inner.level == ComplexityLevel.CONSTANT:
        return outer

    # Exponential absorbs everything
    if outer.level == ComplexityLevel.EXPONENTIAL or inner.level == ComplexityLevel.EXPONENTIAL:
        return O2N

    # n * log n = n log n
    if (outer.level == ComplexityLevel.LINEAR and inner.level == ComplexityLevel.LOG) or \
       (outer.level == ComplexityLevel.LOG and inner.level == ComplexityLevel.LINEAR):
        return ONLOGN

    # When LINEARITHMIC is involved, treat it as exponent 1 for multiplication
    # and add exponents. E.g. O(n) * O(n log n) → O(n^2),
    # O(n log n) * O(n log n) → O(n^2), O(n^2) * O(n log n) → O(n^3)
    # Poly * Poly (including LINEARITHMIC): add exponents
    outer_exp = outer.exponent if outer.level == ComplexityLevel.POLYNOMIAL else _default_exp(outer.level)
    inner_exp = inner.exponent if inner.level == ComplexityLevel.POLYNOMIAL else _default_exp(inner.level)
    return polynomial(outer_exp + inner_exp)


def _default_exp(level: ComplexityLevel) -> int:
    table = {
        ComplexityLevel.LOG:          0,  # treated as ~1 for poly purposes
        ComplexityLevel.LINEAR:       1,
        ComplexityLevel.LINEARITHMIC: 1,
        ComplexityLevel.QUADRATIC:    2,
        ComplexityLevel.CUBIC:        3,
    }
    return table.get(level, 1)


def dominant(complexities: list[Complexity]) -> Complexity:
    """Return the highest (worst-case) complexity from a list."""
    if not complexities:
        return O1
    result = complexities[0]
    for c in complexities[1:]:
        result = combine_sequential(result, c)
    return result
