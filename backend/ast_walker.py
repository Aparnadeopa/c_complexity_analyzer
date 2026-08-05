# ast_walker.py
# Walks a pycparser AST and returns per-function complexity analysis.
# Computes both TIME complexity and SPACE complexity per function.


from __future__ import annotations
from dataclasses import dataclass, field
from pycparser import c_ast


from complexity_engine import (
    Complexity, O1, OLOGN, ON, ONLOGN, ON2, O2N, OUNKNOWN,
    from_label, combine_sequential, combine_nested, dominant, polynomial,
    ComplexityLevel,
)
from stdlib_table import lookup as stdlib_lookup


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------

@dataclass
class LoopInfo:
    """Represents a single loop construct found in the code."""
    loop_type: str        # "for" | "while" | "do-while"
    bound_var: str        # detected 'n' variable name, e.g. "size"
    complexity: Complexity
    is_logarithmic: bool = False
    nesting_depth: int = 1


@dataclass
class FunctionResult:
    """Analysis result for a single C function."""
    name: str
    complexity: Complexity          # time complexity
    space_complexity: Complexity    # space complexity
    detected_n: str                 # the main input-size variable name
    is_recursive: bool = False
    is_divide_conquer: bool = False
    loops: list[LoopInfo] = field(default_factory=list)
    stdlib_calls: list[tuple[str, str]] = field(default_factory=list)   # (func, time_complexity)
    unknown_calls: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Helpers — loop bound variable detection
# ---------------------------------------------------------------------------

def _extract_bound_var(condition) -> str:
    """
    Try to extract the bound variable from a loop condition.
    Examples:
      i < n         -> "n"
      i < size      -> "size"
      i <= limit-1  -> "limit"
      n > 0         -> "n"
    """
    if condition is None:
        return "n"

    if isinstance(condition, c_ast.BinaryOp):
        left, right = condition.left, condition.right
        # Pattern: loop_var < bound_var
        if isinstance(right, c_ast.ID):
            return right.name
        if isinstance(right, c_ast.BinaryOp):
            # e.g. n-1
            if isinstance(right.left, c_ast.ID):
                return right.left.name
        # Pattern: bound_var > loop_var
        if isinstance(left, c_ast.ID):
            # could be n > i style
            if isinstance(right, c_ast.ID):
                return right.name   # prefer right side
            return left.name

    if isinstance(condition, c_ast.ID):
        return condition.name

    return "n"


def _is_log_update(for_next) -> bool:
    """
    Detect logarithmic loop step (halving or doubling).
    Matches:
      Halving:   i /= 2, i >>= 1, i = i/2, i = i >> 1
      Doubling:  i *= 2, i <<= 1, i = i*2, i = i << 1
    """
    if for_next is None:
        return False

    # Assignment: i /= 2, i >>= 1, i *= 2, i <<= 1
    if isinstance(for_next, c_ast.Assignment):
        op = for_next.op
        if op in ("/=", ">>=", "*=", "<<="):
            return True
        # i = i / 2, i = i >> 1, i = i * 2, i = i << 1
        rval = for_next.rvalue
        if op == "=" and isinstance(rval, c_ast.BinaryOp):
            if rval.op in ("/", ">>", "*", "<<"):
                return True

    return False


def _body_has_log_update(body) -> bool:
    """
    Scan the body of a while/do-while loop for logarithmic updates.
    Detects patterns like:
      i = i / 2;   i /= 2;   i >>= 1;
      left = mid + 1;  right = mid - 1;  (binary search pattern)
    """
    if body is None:
        return False

    class _LogChecker(c_ast.NodeVisitor):
        def __init__(self):
            self.found = False

        def visit_Assignment(self, node):
            op = node.op
            # Direct compound: i /= 2, i >>= 1, i *= 2, i <<= 1
            if op in ("/=", ">>=", "*=", "<<="):
                self.found = True
                return
            # Simple assignment: i = i / 2, i = i >> 1, etc.
            if op == "=" and isinstance(node.rvalue, c_ast.BinaryOp):
                if node.rvalue.op in ("/", ">>", "*", "<<"):
                    self.found = True
                    return
                # Binary search pattern: left = mid + 1, right = mid - 1
                if node.rvalue.op in ("+", "-"):
                    if isinstance(node.rvalue.left, c_ast.ID):
                        if node.rvalue.left.name.lower() in ("mid", "m", "half", "middle"):
                            self.found = True
                            return
                    if isinstance(node.rvalue.right, c_ast.ID):
                        if node.rvalue.right.name.lower() in ("mid", "m", "half", "middle"):
                            self.found = True
                            return
            self.generic_visit(node)

    checker = _LogChecker()
    checker.visit(body)
    return checker.found


def _contains_dc_pattern(node) -> bool:
    """
    Recursively search an AST expression for divide-and-conquer indicators:
      - Division by 2 or right-shift by 1 anywhere in sub-expressions
      - References to variables named mid, m, half, middle
    """
    if node is None:
        return False

    if isinstance(node, c_ast.ID):
        return node.name.lower() in ("mid", "m", "half", "middle")

    if isinstance(node, c_ast.BinaryOp):
        if node.op in ("/", ">>"):
            return True
        # Also check if either side contains the pattern
        return _contains_dc_pattern(node.left) or _contains_dc_pattern(node.right)

    if isinstance(node, c_ast.UnaryOp):
        return _contains_dc_pattern(node.expr)

    return False


def _is_divide_conquer_recursive(func_name: str, body: c_ast.Node) -> bool:
    """
    Heuristic: a recursive function is divide-and-conquer if:
      - it recurses on a halved subproblem (e.g., mid, n/2, high-low)
      - commonly seen as bsearch-style or merge-sort-style recursion
    Recursively searches argument sub-expressions for D&C indicators.
    """
    class _Checker(c_ast.NodeVisitor):
        def __init__(self):
            self.found = False

        def visit_FuncCall(self, node):
            if isinstance(node.name, c_ast.ID) and node.name.name == func_name:
                # Check if any argument involves division, bit-shift, or mid
                if node.args:
                    for expr in node.args.exprs:
                        if _contains_dc_pattern(expr):
                            self.found = True
            self.generic_visit(node)

    checker = _Checker()
    checker.visit(body)
    return checker.found


def _arg_references_var(node) -> bool:
    """
    Check if an AST expression references any variable (non-constant).
    Used to determine if malloc/calloc arguments are variable-sized -> O(n) space.
    e.g.  malloc(n * sizeof(int))  -> True (references 'n')
          malloc(sizeof(Foo))      -> False (constant sizeof)
    """
    if node is None:
        return False
    if isinstance(node, c_ast.ID):
        return True   # any variable reference
    if isinstance(node, c_ast.BinaryOp):
        return _arg_references_var(node.left) or _arg_references_var(node.right)
    if isinstance(node, c_ast.UnaryOp):
        return _arg_references_var(node.expr)
    if isinstance(node, c_ast.Cast):
        return _arg_references_var(node.expr)
    # FuncCall (e.g. sizeof), Constant -> False
    return False


# ---------------------------------------------------------------------------
# Main walker
# ---------------------------------------------------------------------------

class FunctionComplexityWalker(c_ast.NodeVisitor):
    """
    Visits a single function definition and computes its time AND space complexity.
    """

    def __init__(self, func_name: str, all_func_names: set[str],
                 resolved_complexities: dict[str, Complexity] | None = None):
        self.func_name = func_name
        self.all_func_names = all_func_names  # for user-defined call resolution
        self._resolved = resolved_complexities or {}

        # State tracking — time complexity
        self._nesting_depth = 0              # current loop nesting depth
        self._detected_n: str = "n"
        self._loops: list[LoopInfo] = []
        self._stdlib_calls: list[tuple[str, str]] = []
        self._unknown_calls: list[str] = []
        self._is_recursive = False
        self._is_divide_conquer = False
        self._warnings: list[str] = []
        self._body_complexities: list[Complexity] = []

        # State tracking — space complexity
        self._space_complexities: list[Complexity] = []

    # ------------------------------------------------------------------ loops

    def _visit_loop(self, node, loop_type: str, condition=None, update=None):
        """Common handler for all three loop types."""
        bound_var = _extract_bound_var(condition)
        self._detected_n = bound_var

        is_log = _is_log_update(update)
        base_complexity = OLOGN if is_log else ON

        self._nesting_depth += 1
        inner_complexities: list[Complexity] = []

        # Walk the loop body
        old_body_store = self._body_complexities
        self._body_complexities = []
        self.generic_visit(node)
        inner_complexities = list(self._body_complexities)
        self._body_complexities = old_body_store

        self._nesting_depth -= 1

        # Combine: loop_complexity * max(inner)
        inner = dominant(inner_complexities) if inner_complexities else O1
        loop_complexity = combine_nested(base_complexity, inner)

        self._loops.append(LoopInfo(
            loop_type=loop_type,
            bound_var=bound_var,
            complexity=loop_complexity,
            is_logarithmic=is_log,
            nesting_depth=self._nesting_depth + 1,
        ))
        self._body_complexities.append(loop_complexity)

    def visit_For(self, node):
        self._visit_loop(
            node, "for",
            condition=node.cond,
            update=node.next,
        )

    def visit_While(self, node):
        # For while loops, check the body for logarithmic updates
        is_log_body = _body_has_log_update(node.stmt)
        if is_log_body:
            # Pass a synthetic update to signal logarithmic
            self._visit_loop(node, "while", condition=node.cond,
                             update=_SyntheticLogUpdate())
        else:
            self._visit_loop(node, "while", condition=node.cond)

    def visit_DoWhile(self, node):
        # For do-while loops, check the body for logarithmic updates
        is_log_body = _body_has_log_update(node.stmt)
        if is_log_body:
            self._visit_loop(node, "do-while", condition=node.cond,
                             update=_SyntheticLogUpdate())
        else:
            self._visit_loop(node, "do-while", condition=node.cond)

    # ------------------------------------------------------------------ if/else

    def visit_If(self, node):
        """Take the max (worst-case) of both branches."""
        branch_complexities = []
        for branch in (node.iftrue, node.iffalse):
            if branch is not None:
                saved = self._body_complexities
                self._body_complexities = []
                self.generic_visit(branch)
                branch_c = dominant(self._body_complexities) if self._body_complexities else O1
                self._body_complexities = saved
                branch_complexities.append(branch_c)

        if branch_complexities:
            self._body_complexities.append(dominant(branch_complexities))

    # ------------------------------------------------------------------ declarations (space)

    def visit_Decl(self, node):
        """
        Detect space-allocating declarations:
          - int arr[n]       -> O(n) space
          - int mat[n][m]    -> O(n^2) space (assumed n == m for square matrices)
          - int arr[100]     -> O(1) space (constant, ignore)
          - int *ptr         -> O(1) (just a pointer, ignore)
        """
        arr_type = node.type
        # Peel through pointer declarations to find the base type
        while isinstance(arr_type, c_ast.PtrDecl):
            arr_type = arr_type.type

        if isinstance(arr_type, c_ast.ArrayDecl):
            dim = arr_type.dim
            if dim is None or isinstance(dim, c_ast.ID):
                # VLA (int arr[n]) or no explicit size -> O(n) space
                self._space_complexities.append(ON)
            elif isinstance(dim, c_ast.BinaryOp):
                if dim.op == '*':
                    # int arr[n*m] -> treat as O(n^2) if both are variables
                    if isinstance(dim.left, c_ast.ID) and isinstance(dim.right, c_ast.ID):
                        self._space_complexities.append(ON2)
                    else:
                        self._space_complexities.append(ON)
                else:
                    # e.g. int arr[n-1] -> still O(n)
                    if _arg_references_var(dim):
                        self._space_complexities.append(ON)
            # else: Constant(e.g. int arr[100]) -> O(1), nothing added

            # Check for 2D: if base type is also an ArrayDecl
            inner_type = arr_type.type
            while isinstance(inner_type, (c_ast.PtrDecl,)):
                inner_type = inner_type.type
            if isinstance(inner_type, c_ast.ArrayDecl):
                # Found a 2D array like int mat[n][m]
                inner_dim = inner_type.dim
                if inner_dim is None or isinstance(inner_dim, c_ast.ID) or _arg_references_var(inner_dim):
                    # Upgrade to O(n^2)
                    self._space_complexities.append(ON2)

        self.generic_visit(node)

    # ------------------------------------------------------------------ calls

    def visit_FuncCall(self, node):
        if not isinstance(node.name, c_ast.ID):
            self.generic_visit(node)
            return

        fname = node.name.name

        # --- Recursion detection ---
        if fname == self.func_name:
            self._is_recursive = True
            self._is_divide_conquer = _is_divide_conquer_recursive(
                self.func_name, node
            )
            return  # Don't recurse into the call node itself

        # --- Space: malloc/calloc/realloc with variable-sized argument ---
        if fname in ('malloc', 'realloc'):
            if node.args and node.args.exprs:
                if _arg_references_var(node.args.exprs[0]):
                    self._space_complexities.append(ON)
        elif fname == 'calloc':
            if node.args and node.args.exprs:
                # calloc(count, size) — count arg
                if _arg_references_var(node.args.exprs[0]):
                    self._space_complexities.append(ON)

        # --- Stdlib lookup ---
        stdlib_c = stdlib_lookup(fname)
        if stdlib_c is not None:
            self._stdlib_calls.append((fname, stdlib_c))
            self._body_complexities.append(from_label(stdlib_c))
            return

        # --- User-defined call (already resolved) ---
        if fname in self._resolved:
            self._body_complexities.append(self._resolved[fname])
            return

        # --- User-defined call (not yet resolved) ---
        if fname in self.all_func_names:
            self._unknown_calls.append(fname)
        else:
            # Completely unknown -- flag it
            self._unknown_calls.append(fname)
            self._warnings.append(
                f"Unknown function '{fname}' -- its body is not in the snippet. Treating as O(?)."
            )
            self._body_complexities.append(OUNKNOWN)

        self.generic_visit(node)

    # ------------------------------------------------------------------ result

    def build_result(self) -> FunctionResult:
        """
        Assemble the final time and space complexity from everything collected.
        """
        # --- Time complexity ---
        complexities = list(self._body_complexities)

        if self._is_recursive:
            if self._is_divide_conquer:
                complexities.append(ONLOGN)
                self._warnings.append(
                    f"'{self.func_name}' is recursive with divide-and-conquer pattern -> O(n log n) assigned."
                )
            else:
                complexities.append(O2N)
                self._warnings.append(
                    f"'{self.func_name}' is recursive -> O(2^n) assumed (conservative estimate; exact recurrence not solved)."
                )

        final_time = dominant(complexities) if complexities else O1

        # --- Space complexity ---
        space_items = list(self._space_complexities)
        if self._is_recursive:
            # Recursion uses O(n) call stack, or O(log n) for divide-and-conquer
            space_items.append(OLOGN if self._is_divide_conquer else ON)

        final_space = dominant(space_items) if space_items else O1

        return FunctionResult(
            name=self.func_name,
            complexity=final_time,
            space_complexity=final_space,
            detected_n=self._detected_n,
            is_recursive=self._is_recursive,
            is_divide_conquer=self._is_divide_conquer,
            loops=self._loops,
            stdlib_calls=self._stdlib_calls,
            unknown_calls=self._unknown_calls,
            warnings=self._warnings,
        )


class _SyntheticLogUpdate:
    """
    A synthetic AST node that _is_log_update() recognises as logarithmic.
    Used when we detect a log-step pattern inside a while/do-while body
    and need to pass it through the standard _visit_loop path.
    """
    op = "/="
    rvalue = None

    def __init__(self):
        pass


# Make _is_log_update recognise this as an Assignment with op "/="
# by duck-typing — _is_log_update checks isinstance(for_next, c_ast.Assignment)
# so we register it:
c_ast.Assignment.__subclasshook__ = None  # ensure no interference

# We'll handle it differently — just make _is_log_update accept it
# by updating _is_log_update to also check for our sentinel.
# Actually, the cleaner approach: just make _SyntheticLogUpdate work with
# the existing check. Let's patch _is_log_update to also accept it.

# Override: update _is_log_update to handle _SyntheticLogUpdate
_original_is_log_update = _is_log_update

def _is_log_update_patched(for_next) -> bool:
    if isinstance(for_next, _SyntheticLogUpdate):
        return True
    return _original_is_log_update(for_next)

_is_log_update = _is_log_update_patched


# ---------------------------------------------------------------------------
# Top-level entry point
# ---------------------------------------------------------------------------

def analyze_ast(ast) -> list[FunctionResult]:
    """
    Walk the entire AST, analyze every function definition found,
    and return a list of FunctionResult objects.

    Uses a two-pass approach:
      Pass 1: Collect all function names.
      Pass 2: Analyze each function. Already-resolved function complexities
              are passed to subsequent walkers so user-defined calls
              inside loops correctly compound complexity.
    """
    # First pass: collect all function names (for cross-reference)
    all_func_names: set[str] = set()
    for node in ast.ext:
        if isinstance(node, c_ast.FuncDef):
            all_func_names.add(node.decl.name)

    results: list[FunctionResult] = []
    resolved: dict[str, Complexity] = {}

    # Second pass: analyze each function
    for node in ast.ext:
        if not isinstance(node, c_ast.FuncDef):
            continue

        func_name = node.decl.name
        walker = FunctionComplexityWalker(func_name, all_func_names, resolved)
        walker.visit(node.body)
        result = walker.build_result()

        # Resolve any remaining user-defined calls that were analyzed earlier
        resolved_unknown = []
        for called in result.unknown_calls:
            if called in resolved:
                # Replace O(?) with the real complexity of that function
                result.complexity = combine_sequential(result.complexity, resolved[called])
            else:
                resolved_unknown.append(called)
        result.unknown_calls = resolved_unknown

        # Store this function's complexity for later callers
        resolved[func_name] = result.complexity
        results.append(result)

    return results
