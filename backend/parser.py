# parser.py
# Wraps pycparser to parse raw C and C-like snippets.
# Sanitizes C++ idioms and injects minimal fake libc headers.

import os
import re
import tempfile
# pyrefly: ignore [missing-import]
from pycparser import c_parser, c_ast


def strip_comments(code: str) -> str:
    """
    Remove C-style comments without disturbing string literals.
    Handles:
      - Block comments:  /* ... */
      - Line comments:   // ...
    """
    pattern = r'("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|//[^\n]*|/\*.*?\*/)'
    def replacer(m):
        s = m.group(0)
        if s.startswith('/'):
            # Replace comment with whitespace to keep line numbers intact
            return ' ' * len(s) if s.startswith('/*') else ''
        return s  # keep string literals as-is
    return re.sub(pattern, replacer, code, flags=re.DOTALL)


def strip_preprocessor(code: str) -> str:
    """
    Remove C preprocessor directives that pycparser cannot handle.
    Strips: #include, #define, #undef, #ifdef, #ifndef, #if, #elif,
            #else, #endif, #pragma, #error, #warning, #line
    Preserves line count by replacing with blank lines.
    """
    return re.sub(
        r'^\s*#\s*(?:include|define|undef|ifdef|ifndef|if|elif|else|endif|pragma|error|warning|line)\b[^\n]*',
        '',
        code,
        flags=re.MULTILINE,
    )


def sanitize_c_code(code: str) -> str:
    """
    Sanitize code to handle modern C99/C11 and common C++ constructs seamlessly:
    - namespace declarations (`using namespace std;`)
    - C++ STL containers (`vector<int>& arr` -> `int* arr`, `vector<int> arr = {..}` -> `int arr[] = {..}`)
    - size / length methods (`arr.size()`, `v.size()`, `s.length()`) -> `n`
    - booleans (`bool` -> `int`, `true` -> `1`, `false` -> `0`, `nullptr` -> `0`)
    - stream I/O (`cout << ...;` -> `printf("");`, `cin >> ...;` -> `scanf("");`)
    - C++ reference parameters (`int& x` -> `int x`)
    - empty blocks `{}` -> `{ ; }`
    """
    c = code
    # Remove C++ namespaces
    c = re.sub(r'\busing\s+namespace\s+\w+\s*;', '', c)
    # Remove std:: prefixes
    c = re.sub(r'\bstd::', '', c)

    # Convert vector and string declarations
    c = re.sub(r'\bvector\s*<[^>]+>\s*&\s*', 'int* ', c)
    c = re.sub(r'\bvector\s*<[^>]+>\s+(\w+)\s*=\s*\{', r'int \1[] = {', c)
    c = re.sub(r'\bvector\s*<[^>]+>\s*', 'int* ', c)
    c = re.sub(r'\bstring\s*&\s*', 'char* ', c)
    c = re.sub(r'\bstring\s*', 'char* ', c)

    # Convert .size() and .length() to bound variable 'n'
    c = re.sub(r'\b\w+\.(?:size|length)\(\)', 'n', c)

    # Convert bool, true, false, nullptr
    c = re.sub(r'\bbool\b', 'int', c)
    c = re.sub(r'\btrue\b', '1', c)
    c = re.sub(r'\bfalse\b', '0', c)
    c = re.sub(r'\bnullptr\b', '0', c)

    # Convert stream I/O
    c = re.sub(r'\bcout\s*<<[^;]+;', 'printf("");', c)
    c = re.sub(r'\bcin\s*>>[^;]+;', 'scanf("");', c)

    # Remove reference & in parameter lists
    c = re.sub(r'(\b(?:int|char|float|double|long|void)\s*)\&\s*(\w+)', r'\1 \2', c)

    # Normalize empty blocks { } -> { ; }
    c = re.sub(r'\{\s*\}', '{\n ; \n}', c)

    return c


# ---------------------------------------------------------------------------
# Fake libc type definitions
# Pycparser cannot handle comments, so this header must be comment-free.
# ---------------------------------------------------------------------------
FAKE_LIBC_HEADER = """\
typedef unsigned long size_t;
typedef long          ssize_t;
typedef int           bool;
typedef void*         FILE;
typedef unsigned int  uint;
typedef long long     int64_t;
typedef unsigned long long uint64_t;

int    printf(const char *fmt, ...);
int    scanf(const char *fmt, ...);
int    fprintf(void *stream, const char *fmt, ...);
int    fscanf(void *stream, const char *fmt, ...);
int    sprintf(char *s, const char *fmt, ...);
int    puts(const char *s);
char  *fgets(char *s, int n, void *stream);
void  *fopen(const char *path, const char *mode);
int    fclose(void *fp);

void  *malloc(size_t size);
void  *calloc(size_t n, size_t size);
void  *realloc(void *ptr, size_t size);
void   free(void *ptr);
void   qsort(void *base, size_t n, size_t size, int (*cmp)(const void*, const void*));
void  *bsearch(const void *key, const void *base, size_t n, size_t size, int (*cmp)(const void*, const void*));
int    abs(int x);
int    rand(void);
void   srand(unsigned int seed);
void   exit(int status);
int    atoi(const char *s);
double atof(const char *s);
long   atol(const char *s);

size_t strlen(const char *s);
char  *strcpy(char *dst, const char *src);
char  *strncpy(char *dst, const char *src, size_t n);
char  *strcat(char *dst, const char *src);
char  *strncat(char *dst, const char *src, size_t n);
int    strcmp(const char *s1, const char *s2);
int    strncmp(const char *s1, const char *s2, size_t n);
char  *strchr(const char *s, int c);
char  *strstr(const char *haystack, const char *needle);
void  *memset(void *s, int c, size_t n);
void  *memcpy(void *dst, const void *src, size_t n);
void  *memmove(void *dst, const void *src, size_t n);
int    memcmp(const void *s1, const void *s2, size_t n);

double sqrt(double x);
double pow(double base, double exp);
double log(double x);
double log2(double x);
double log10(double x);
double ceil(double x);
double floor(double x);
double fabs(double x);
double exp(double x);
double sin(double x);
double cos(double x);
double tan(double x);
"""


class ParseError(Exception):
    """Raised when the C snippet cannot be parsed."""
    pass


def parse_c_code(code: str) -> c_ast.FileAST:
    """
    Parse a C code snippet and return the pycparser AST root.

    Strategy:
      1. Strip C comments.
      2. Strip preprocessor directives.
      3. Sanitize C++ constructs (vectors, cout, bool, etc.).
      4. Prepend fake libc header.
      5. Try direct parse.
      6. If that fails, try wrapping inside a synthetic function.
    """
    clean_code = strip_comments(code).strip()
    clean_code = strip_preprocessor(clean_code).strip()
    clean_code = sanitize_c_code(clean_code).strip()

    if not clean_code:
        clean_code = "void noop() { ; }"

    parser = c_parser.CParser()

    # Attempt 1: Direct parse
    combined = FAKE_LIBC_HEADER + "\n" + clean_code
    try:
        return parser.parse(combined, filename="<input>")
    except Exception as first_exc:
        # Attempt 2: Auto-wrap inside synthetic function if user gave a bare statement/loop
        wrapped = (
            FAKE_LIBC_HEADER + "\n"
            "void snippet() {\n"
            "int n = 0, m = 0, k = 0, size = 0, len = 0, i = 0, j = 0, left = 0, right = 0;\n"
            + clean_code + "\n}"
        )
        try:
            return parser.parse(wrapped, filename="<input>")
        except Exception:
            msg = str(first_exc)
            if "<input>" in msg:
                msg = msg.split("<input>")[-1].strip()
            raise ParseError(f"Syntax error in C code: {msg}") from first_exc
