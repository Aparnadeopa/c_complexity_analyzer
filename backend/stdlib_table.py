# stdlib_table.py
# Predefined complexity lookup table for known C standard library functions.
# Source of truth for all external calls — no parsing of stdlib source is attempted.

STDLIB_COMPLEXITY = {
    # <stdio.h>
    "printf":   "O(1)",
    "scanf":    "O(1)",
    "fprintf":  "O(1)",
    "fscanf":   "O(1)",
    "sprintf":  "O(1)",
    "sscanf":   "O(1)",
    "fgets":    "O(n)",
    "fputs":    "O(n)",
    "puts":     "O(n)",
    "gets":     "O(n)",
    "fopen":    "O(1)",
    "fclose":   "O(1)",
    "fread":    "O(n)",
    "fwrite":   "O(n)",

    # <string.h>
    "strlen":   "O(n)",
    "strcpy":   "O(n)",
    "strncpy":  "O(n)",
    "strcat":   "O(n)",
    "strncat":  "O(n)",
    "strcmp":   "O(n)",
    "strncmp":  "O(n)",
    "strchr":   "O(n)",
    "strstr":   "O(n)",
    "memset":   "O(n)",
    "memcpy":   "O(n)",
    "memmove":  "O(n)",
    "memcmp":   "O(n)",

    # <stdlib.h>
    "qsort":    "O(n log n)",
    "bsearch":  "O(log n)",
    "malloc":   "O(1)",
    "calloc":   "O(n)",   # calloc zero-initialises — O(n)
    "realloc":  "O(n)",
    "free":     "O(1)",
    "atoi":     "O(n)",
    "atof":     "O(n)",
    "atol":     "O(n)",
    "rand":     "O(1)",
    "srand":    "O(1)",
    "exit":     "O(1)",
    "abs":      "O(1)",

    # <math.h>
    "sqrt":     "O(1)",
    "pow":      "O(1)",
    "log":      "O(1)",
    "log2":     "O(1)",
    "log10":    "O(1)",
    "ceil":     "O(1)",
    "floor":    "O(1)",
    "fabs":     "O(1)",
    "exp":      "O(1)",
    "sin":      "O(1)",
    "cos":      "O(1)",
    "tan":      "O(1)",
}


def lookup(func_name: str) -> str | None:
    """
    Return the known complexity string for a stdlib function, or None if unknown.
    """
    return STDLIB_COMPLEXITY.get(func_name, None)
