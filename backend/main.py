# main.py
# FastAPI application exposing the C Time & Space Complexity Analyzer endpoint.
# Supports full C AST analysis with graceful static fallback for modern C/C++ idioms.

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from parser import parse_c_code, ParseError
from ast_walker import analyze_ast, FunctionResult
from complexity_engine import dominant
from fallback_analyzer import fallback_analyze

# ---------------------------------------------------------------------------
# App initialization
# ---------------------------------------------------------------------------

app = FastAPI(
    title="C Time & Space Complexity Analyzer API",
    description="Analyzes Big-O time and space complexity of C / C++ code snippets.",
    version="2.0.0",
)

# ---------------------------------------------------------------------------
# CORS setup — allow all origins for local file:/// and http dev servers
# ---------------------------------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_origin_regex=".*",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------

class AnalyzeRequest(BaseModel):
    code: str


class LoopDetail(BaseModel):
    loop_type: str
    bound_var: str
    complexity: str
    is_logarithmic: bool
    nesting_depth: int


class StdlibCallDetail(BaseModel):
    function: str
    complexity: str


class FunctionAnalysis(BaseModel):
    name: str
    complexity: str           # time complexity
    space_complexity: str     # space complexity
    detected_n: str
    is_recursive: bool
    is_divide_conquer: bool
    loops: list[LoopDetail]
    stdlib_calls: list[StdlibCallDetail]
    unknown_calls: list[str]
    warnings: list[str]


class AnalyzeResponse(BaseModel):
    overall: str              # overall time complexity
    overall_space: str        # overall space complexity
    functions: list[FunctionAnalysis]
    all_warnings: list[str]


# ---------------------------------------------------------------------------
# Helper: serialize a FunctionResult to our response schema
# ---------------------------------------------------------------------------

def _get_label(c) -> str:
    """Safely extract the label string from a Complexity object or string."""
    if hasattr(c, 'label'):
        return c.label
    return str(c)


def _serialize_function(result: FunctionResult) -> FunctionAnalysis:
    return FunctionAnalysis(
        name=result.name,
        complexity=_get_label(result.complexity),
        space_complexity=_get_label(result.space_complexity),
        detected_n=result.detected_n,
        is_recursive=result.is_recursive,
        is_divide_conquer=result.is_divide_conquer,
        loops=[
            LoopDetail(
                loop_type=l.loop_type,
                bound_var=l.bound_var,
                complexity=_get_label(l.complexity),
                is_logarithmic=l.is_logarithmic,
                nesting_depth=l.nesting_depth,
            )
            for l in result.loops
        ],
        stdlib_calls=[
            StdlibCallDetail(
                function=s[0] if isinstance(s, (tuple, list)) else s.function,
                complexity=s[1] if isinstance(s, (tuple, list)) else s.complexity
            )
            for s in result.stdlib_calls
        ],
        unknown_calls=result.unknown_calls,
        warnings=result.warnings,
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/")
def root():
    return {"message": "C Time & Space Complexity Analyzer API v2.0 — POST /analyze to use it."}


@app.post("/analyze", response_model=AnalyzeResponse)
def analyze(request: AnalyzeRequest):
    """
    Accepts a C or C-like code snippet (full file OR bare function/snippet) and returns:
    - Overall worst-case time complexity
    - Overall worst-case space complexity
    - Per-function breakdown with both time and space
    - Warnings & notes
    """
    raw_code = request.code.strip()
    if not raw_code:
        raise HTTPException(status_code=400, detail="Code snippet cannot be empty.")

    # Strategy 1: AST-based parsing & analysis
    try:
        ast = parse_c_code(raw_code)
        func_results: list[FunctionResult] = analyze_ast(ast)
        if func_results:
            all_time = [r.complexity for r in func_results]
            all_space = [r.space_complexity for r in func_results]
            overall_time = dominant(all_time)
            overall_space = dominant(all_space)

            all_warnings: list[str] = []
            for r in func_results:
                all_warnings.extend(r.warnings)

            return AnalyzeResponse(
                overall=overall_time.label,
                overall_space=overall_space.label,
                functions=[_serialize_function(r) for r in func_results],
                all_warnings=all_warnings,
            )
    except Exception:
        pass

    # Strategy 2: Heuristic static structural complexity analysis (fallback)
    fb_overall_time, fb_overall_space, fb_funcs, fb_warns = fallback_analyze(raw_code)
    if fb_funcs:
        return AnalyzeResponse(
            overall=fb_overall_time.label,
            overall_space=fb_overall_space.label,
            functions=[_serialize_function(f) for f in fb_funcs],
            all_warnings=fb_warns,
        )

    # Default fallback if no constructs found
    return AnalyzeResponse(
        overall="O(1)",
        overall_space="O(1)",
        functions=[],
        all_warnings=["No complex loop or recursive structures detected; evaluated as constant time O(1)."],
    )
