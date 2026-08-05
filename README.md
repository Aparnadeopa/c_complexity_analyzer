# C Time Complexity Analyzer

A static analysis tool that parses a C code snippet, walks its AST, and returns the time complexity of every function in Big-O notation.

---

## Project Structure

```
time_space/
├── backend/
│   ├── main.py              # FastAPI app — POST /analyze
│   ├── parser.py            # pycparser wrapper + fake libc headers
│   ├── ast_walker.py        # AST traversal & complexity signals
│   ├── complexity_engine.py # Symbolic Big-O combination rules
│   ├── stdlib_table.py      # Predefined stdlib complexity lookup
│   └── requirements.txt
└── frontend/
    ├── index.html           # Monaco editor + results panel
    ├── style.css            # Dark theme, glassmorphism
    └── app.js               # Fetch logic + result rendering
```

---

## Setup & Running

### 1. Install dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 2. Start the backend

```bash
cd backend
uvicorn main:app --reload --port 8000
```

The API will be live at `http://127.0.0.1:8000`.

### 3. Open the frontend

Open `frontend/index.html` in any modern browser.  
*(No build step required — plain HTML/CSS/JS)*

> **Tip:** If you get CORS issues opening `index.html` directly, serve it with:
> ```bash
> cd frontend
> python -m http.server 3000
> ```
> Then visit `http://localhost:3000`.

---

## API

### `POST /analyze`

**Request:**
```json
{ "code": "<C source code string>" }
```

**Response:**
```json
{
  "overall": "O(n^2)",
  "functions": [
    {
      "name": "bubbleSort",
      "complexity": "O(n^2)",
      "detected_n": "n",
      "is_recursive": false,
      "is_divide_conquer": false,
      "loops": [
        { "loop_type": "for", "bound_var": "n", "complexity": "O(n^2)", "is_logarithmic": false, "nesting_depth": 1 }
      ],
      "stdlib_calls": [],
      "unknown_calls": [],
      "warnings": []
    }
  ],
  "all_warnings": []
}
```

---

## What It Detects

| Construct | Complexity |
|---|---|
| Single `for`/`while`/`do-while` loop | `O(n)` |
| Nested loops (depth k) | `O(n^k)` |
| Loop with halving step (`i /= 2`, `i >>= 1`) | `O(log n)` |
| Naive recursion | `O(2^n)` |
| Divide-and-conquer recursion | `O(n log n)` |
| `qsort()` | `O(n log n)` |
| `bsearch()` | `O(log n)` |
| `strlen`, `strcpy`, `memcpy`, etc. | `O(n)` |
| `malloc`, `free`, `printf` | `O(1)` |

---

## Keyboard Shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl+Enter` | Run analysis |
