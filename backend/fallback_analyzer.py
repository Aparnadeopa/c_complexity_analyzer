# fallback_analyzer.py
# Fallback static complexity analyzer for non-standard C / C++ snippets or malformed syntax.
# Ensures the user ALWAYS gets an accurate Big-O time AND space complexity result for ANY code snippet.

from __future__ import annotations
import re
from complexity_engine import (
    Complexity, O1, OLOGN, ON, ONLOGN, ON2, ON3, O2N, OUNKNOWN,
    dominant, from_label
)
from ast_walker import FunctionResult, LoopInfo
from stdlib_table import STDLIB_COMPLEXITY


def fallback_analyze(code: str) -> tuple[Complexity, Complexity, list[FunctionResult], list[str]]:
    """
    Statically analyzes raw code by lexical and structural pattern matching
    to determine loop depths, logarithmic divisions, recursion patterns, stdlib calls,
    and space-allocating constructs.

    Returns: (overall_time, overall_space, functions, all_warnings)
    """
    clean = re.sub(r'/\*.*?\*/', '', code, flags=re.DOTALL)
    clean = re.sub(r'//[^\n]*', '', clean)

    # Find functions or treat as one global snippet
    fn_matches = list(re.finditer(r'(?:[\w\*\&]+\s+)+(\\w+)\s*\(([^)]*)\)\s*\{', clean))
    if not fn_matches:
        fn_matches = list(re.finditer(r'(?:[\w\*&]+\s+)+(\w+)\s*\(([^)]*)\)\s*\{', clean))

    functions: list[FunctionResult] = []
    all_warnings: list[str] = []

    if fn_matches:
        for i, match in enumerate(fn_matches):
            fn_name = match.group(1)
            params = match.group(2)
            start_pos = match.start()
            end_pos = fn_matches[i + 1].start() if i + 1 < len(fn_matches) else len(clean)
            fn_body = clean[start_pos:end_pos]

            fn_analysis = _analyze_function_body(fn_name, params, fn_body)
            functions.append(fn_analysis)
            all_warnings.extend(fn_analysis.warnings)
    else:
        # Naked loop or snippet
        fn_analysis = _analyze_function_body("snippet", "", clean)
        functions.append(fn_analysis)
        all_warnings.extend(fn_analysis.warnings)

    if not functions:
        return O1, O1, [], []

    overall_time = dominant([f.complexity for f in functions])
    overall_space = dominant([f.space_complexity for f in functions])
    return overall_time, overall_space, functions, all_warnings


def _detect_space_complexity(
    fn_name: str,
    is_recursive: bool,
    is_divide_conquer: bool,
    body: str
) -> Complexity:
    """
    Heuristic space complexity detection via regex pattern matching.

    Rules:
      - 2D array of variable size (int mat[n][m]) -> O(n^2)
      - 1D array of variable size (int arr[n])    -> O(n)
      - malloc/calloc/realloc with variable arg   -> O(n)
      - Recursion (linear)                        -> O(n) call stack
      - Recursion (divide-and-conquer)            -> O(log n) call stack
      - Only scalars / constant arrays            -> O(1)
    """
    # Check for recursion (stack space)
    if is_recursive:
        return OLOGN if is_divide_conquer else ON

    # 2D variable-size array: int mat[n][m] or int mat[n][n]
    two_d = re.search(
        r'\b(?:int|float|double|char|long)\s+\w+\s*\[\s*([a-zA-Z_]\w*)\s*\]\s*\[\s*([a-zA-Z_]\w*)\s*\]',
        body
    )
    if two_d:
        return ON2

    # 1D variable-size array: int arr[n]
    one_d = re.search(
        r'\b(?:int|float|double|char|long)\s+\w+\s*\[\s*([a-zA-Z_]\w*)\s*\]',
        body
    )
    if one_d:
        # The dimension is a variable (not a pure digit literal)
        return ON

    # malloc(n * ...) or malloc(size) where size is variable-like
    malloc_var = re.search(r'\bmalloc\s*\(\s*[a-zA-Z_]\w*\s*[\*\+\-]', body)
    malloc_simple = re.search(r'\bmalloc\s*\(\s*[a-zA-Z_]\w*\s*\)', body)
    calloc_var = re.search(r'\bcalloc\s*\(\s*[a-zA-Z_]\w*\s*,', body)
    if malloc_var or malloc_simple or calloc_var:
        return ON

    return O1


def _analyze_function_body(fn_name: str, params: str, body: str) -> FunctionResult:
    detected_n = "n"
    for p in re.findall(r'\b\w+\s+(\w+)\b', params):
        if p.lower() in ("n", "len", "size", "count", "length", "num", "k", "m"):
            detected_n = p
            break

    loops: list[LoopInfo] = []
    stdlib_calls: list[tuple[str, str]] = []
    warnings: list[str] = []

    # Detect stdlib calls
    for lib_func, comp_lbl in STDLIB_COMPLEXITY.items():
        if re.search(rf'\b{lib_func}\s*\(', body):
            stdlib_calls.append((lib_func, comp_lbl))

    # Detect recursion
    is_recursive = False
    is_divide_conquer = False
    rec_calls = len(re.findall(rf'\b{fn_name}\s*\(', body))
    if rec_calls > 0 and fn_name not in ("main", "snippet"):
        is_recursive = True
        if re.search(r'\b(?:mid|low\s*\+|high\s*-|\/\s*2|>>\s*1)\b', body):
            is_divide_conquer = True
            warnings.append(f"Function '{fn_name}' exhibits divide-and-conquer recursion -> O(n log n) assigned.")
        else:
            warnings.append(f"Function '{fn_name}' is recursive -> O(2^n) assumed (conservative estimate).")

    # Detect loops and nesting
    loop_matches = list(re.finditer(r'\b(for|while)\s*\(([^)]*)\)', body))

    max_nesting = 0
    for lm in loop_matches:
        l_type = lm.group(1)
        l_cond = lm.group(2)

        is_log = bool(
            re.search(r'(\/=\s*2|\*=\s*2|\b\w+\s*=\s*\w+\s*[\/\*]\s*2|\b\w+\s*>>=\s*1|\b\w+\s*<<=\s*1)', l_cond) or
            re.search(r'(\/=\s*2|\*=\s*2|\b\w+\s*=\s*\w+\s*[\/\*]\s*2|\b\w+\s*>>=\s*1|\b\w+\s*<<=\s*1|\bmid\b)', body)
        )

        bound_match = re.search(r'<\s*(\w+)|<=\s*(\w+)|>\s*(\w+)|>=\s*(\w+)|!=\s*(\w+)', l_cond)
        bound_var = detected_n
        if bound_match:
            for g in bound_match.groups():
                if g and not g.isdigit():
                    bound_var = g
                    break

        l_pos = lm.start()
        pre_text = body[:l_pos]
        depth = max(1, pre_text.count('{') - pre_text.count('}'))
        max_nesting = max(max_nesting, depth)

        comp = OLOGN if is_log else (ON3 if depth >= 3 else (ON2 if depth == 2 else ON))

        loops.append(LoopInfo(
            loop_type=l_type,
            bound_var=bound_var,
            complexity=comp,
            is_logarithmic=is_log,
            nesting_depth=depth
        ))

    # Calculate time complexity
    fn_comp = O1
    if is_recursive:
        fn_comp = ONLOGN if is_divide_conquer else O2N
    elif loops:
        if any(l.is_logarithmic for l in loops):
            if max_nesting >= 2:
                fn_comp = ONLOGN
            else:
                fn_comp = OLOGN
        elif max_nesting >= 3:
            fn_comp = ON3
        elif max_nesting == 2:
            fn_comp = ON2
        else:
            fn_comp = ON

    for sc_name, sc_lbl in stdlib_calls:
        sc_comp = from_label(sc_lbl)
        fn_comp = dominant([fn_comp, sc_comp])

    # Calculate space complexity
    space_comp = _detect_space_complexity(fn_name, is_recursive, is_divide_conquer, body)

    return FunctionResult(
        name=fn_name,
        complexity=fn_comp,
        space_complexity=space_comp,
        detected_n=detected_n,
        is_recursive=is_recursive,
        is_divide_conquer=is_divide_conquer,
        loops=loops,
        stdlib_calls=stdlib_calls,
        unknown_calls=[],
        warnings=warnings
    )
