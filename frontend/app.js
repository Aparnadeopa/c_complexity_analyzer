// app.js — C Time & Space Complexity Analyzer — Frontend Logic v2.0

const API_BASE = "http://127.0.0.1:8000";

// ── Preset Code Snippets ──────────────────────────────────────────────────────
const PRESETS = {
  bubble_sort: `// Bubble Sort — O(n²) time, O(1) space
#include <stdio.h>

void bubbleSort(int arr[], int n) {
    for (int i = 0; i < n - 1; i++) {
        for (int j = 0; j < n - i - 1; j++) {
            if (arr[j] > arr[j + 1]) {
                int temp = arr[j];
                arr[j] = arr[j + 1];
                arr[j + 1] = temp;
            }
        }
    }
}`,

  binary_search: `// Binary Search — O(log n) time, O(1) space
int binarySearch(int arr[], int n, int target) {
    int left = 0, right = n - 1;
    while (left <= right) {
        int mid = left + (right - left) / 2;
        if (arr[mid] == target) return mid;
        else if (arr[mid] < target) left = mid + 1;
        else right = mid - 1;
    }
    return -1;
}`,

  fibonacci: `// Recursive Fibonacci — O(2^n) time, O(n) stack space
int fibonacci(int n) {
    if (n <= 1) return n;
    return fibonacci(n - 1) + fibonacci(n - 2);
}`,

  merge_sort: `// Merge Sort — O(n log n) time, O(n) space
#include <stdlib.h>

void merge(int arr[], int l, int m, int r) {
    int n1 = m - l + 1, n2 = r - m;
    int *L = (int *)malloc(n1 * sizeof(int));
    int *R = (int *)malloc(n2 * sizeof(int));
    for (int i = 0; i < n1; i++) L[i] = arr[l + i];
    for (int j = 0; j < n2; j++) R[j] = arr[m + 1 + j];
    int i = 0, j = 0, k = l;
    while (i < n1 && j < n2) {
        if (L[i] <= R[j]) arr[k++] = L[i++];
        else arr[k++] = R[j++];
    }
    while (i < n1) arr[k++] = L[i++];
    while (j < n2) arr[k++] = R[j++];
    free(L); free(R);
}

void mergeSort(int arr[], int l, int r) {
    if (l < r) {
        int m = l + (r - l) / 2;
        mergeSort(arr, l, m);
        mergeSort(arr, m + 1, r);
        merge(arr, l, m, r);
    }
}`,

  triple_loop: `// Matrix Multiplication — O(n³) time, O(1) extra space
void matrixMult(int A[100][100], int B[100][100], int C[100][100], int n) {
    for (int i = 0; i < n; i++) {
        for (int j = 0; j < n; j++) {
            C[i][j] = 0;
            for (int k = 0; k < n; k++) {
                C[i][j] += A[i][k] * B[k][j];
            }
        }
    }
}`,

  dynamic_alloc: `// Dynamic Allocation — O(n) time, O(n) space
#include <stdlib.h>

int* createArray(int n) {
    int *arr = (int *)malloc(n * sizeof(int));
    for (int i = 0; i < n; i++) {
        arr[i] = i * 2;
    }
    return arr;
}`,
};

// ── Complexity Metadata ───────────────────────────────────────────────────────
const COMPLEXITY_META = {
  "O(1)":       { cls: "c-o1",      desc: "Constant Time — independent of input size" },
  "O(log n)":   { cls: "c-ologn",   desc: "Logarithmic — problem halves each step (e.g. Binary Search)" },
  "O(n)":       { cls: "c-on",      desc: "Linear — scales proportionally with input size" },
  "O(n log n)": { cls: "c-onlogn",  desc: "Linearithmic — efficient sort / divide & conquer" },
  "O(n^2)":     { cls: "c-on2",     desc: "Quadratic — nested loops over input" },
  "O(n^3)":     { cls: "c-on3",     desc: "Cubic — triple nested loops" },
  "O(2^n)":     { cls: "c-o2n",     desc: "Exponential — doubles with each element (branching recursion)" },
  "O(?)":       { cls: "c-unknown", desc: "Undetermined complexity" },
};

const SPACE_META = {
  "O(1)":       { desc: "Constant Space — fixed memory regardless of input size" },
  "O(log n)":   { desc: "Logarithmic Space — recursion call stack (divide & conquer)" },
  "O(n)":       { desc: "Linear Space — memory grows proportionally with input (arrays, recursion stack)" },
  "O(n log n)": { desc: "Linearithmic Space — additional buffer in recursive sorting" },
  "O(n^2)":     { desc: "Quadratic Space — 2D array or matrix of size n×n" },
  "O(n^3)":     { desc: "Cubic Space — 3D structure proportional to input" },
  "O(2^n)":     { desc: "Exponential Space — exponentially growing data structure" },
  "O(?)":       { desc: "Undetermined space complexity" },
};

function complexityClass(label) {
  return COMPLEXITY_META[label]?.cls ?? "c-unknown";
}
function complexityDesc(label) {
  return COMPLEXITY_META[label]?.desc ?? "Complexity estimate";
}
function spaceDesc(label) {
  return SPACE_META[label]?.desc ?? "Space complexity estimate";
}

// ── DOM ───────────────────────────────────────────────────────────────────────
const codeInput      = document.getElementById("code-input");
const lineNumbers    = document.getElementById("line-numbers");
const btnAnalyze     = document.getElementById("btn-analyze");
const btnClear       = document.getElementById("btn-clear");
const btnUpload      = document.getElementById("btn-upload");
const fileUpload     = document.getElementById("file-upload");
const presetSelect   = document.getElementById("preset-select");
const timeBody       = document.getElementById("time-body");
const spaceBody      = document.getElementById("space-body");
const timeBox        = document.getElementById("time-box");
const spaceBox       = document.getElementById("space-box");
const breakdownPanel = document.getElementById("breakdown-panel");
const breakdownBody  = document.getElementById("breakdown-body");
const breakdownTitle = document.getElementById("breakdown-title");
const breakdownToggle= document.getElementById("breakdown-toggle");
const warningsPanel  = document.getElementById("warnings-panel");
const warningsBody   = document.getElementById("warnings-body");
const statusDot      = document.getElementById("status-dot");
const statusText     = document.getElementById("status-text");

// ── Init ──────────────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  updateLineNumbers();

  codeInput.addEventListener("input",  updateLineNumbers);
  codeInput.addEventListener("scroll", syncLineScroll);
  codeInput.addEventListener("keydown", handleKeydown);

  btnAnalyze.addEventListener("click", runAnalysis);

  btnClear.addEventListener("click", () => {
    codeInput.value = "";
    updateLineNumbers();
    codeInput.focus();
    resetOutputs();
  });

  btnUpload.addEventListener("click", () => fileUpload.click());
  fileUpload.addEventListener("change", handleFileUpload);

  presetSelect.addEventListener("change", (e) => {
    const key = e.target.value;
    if (PRESETS[key]) {
      codeInput.value = PRESETS[key];
      updateLineNumbers();
      codeInput.focus();
    }
  });

  // Breakdown toggle
  breakdownToggle.addEventListener("click", toggleBreakdown);
  breakdownPanel.querySelector(".breakdown-header").addEventListener("click", toggleBreakdown);
});

// ── Helpers ───────────────────────────────────────────────────────────────────
function updateLineNumbers() {
  const lines = codeInput.value.split("\n").length;
  const arr = [];
  for (let i = 1; i <= Math.max(lines, 1); i++) arr.push(i);
  lineNumbers.innerText = arr.join("\n");
}

function syncLineScroll() {
  lineNumbers.scrollTop = codeInput.scrollTop;
}

function handleKeydown(e) {
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
    e.preventDefault();
    runAnalysis();
    return;
  }
  if (e.key === "Tab") {
    e.preventDefault();
    const s = codeInput.selectionStart;
    const end = codeInput.selectionEnd;
    codeInput.value = codeInput.value.substring(0, s) + "    " + codeInput.value.substring(end);
    codeInput.selectionStart = codeInput.selectionEnd = s + 4;
    updateLineNumbers();
  }
}

function handleFileUpload(event) {
  const file = event.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = (e) => {
    codeInput.value = e.target.result;
    updateLineNumbers();
  };
  reader.readAsText(file);
  event.target.value = "";
}

function resetOutputs() {
  timeBox.classList.remove("has-result");
  spaceBox.classList.remove("has-result");
  timeBody.innerHTML = `
    <div class="idle-state" id="time-idle">
      <div class="idle-icon">⏱</div>
      <div class="idle-text">Awaiting analysis…</div>
      <div class="idle-sub">Enter C code and click <strong>Analyze</strong></div>
    </div>`;
  spaceBody.innerHTML = `
    <div class="idle-state" id="space-idle">
      <div class="idle-icon">📦</div>
      <div class="idle-text">Awaiting analysis…</div>
      <div class="idle-sub">Enter C code and click <strong>Analyze</strong></div>
    </div>`;
  breakdownPanel.style.display = "none";
  warningsPanel.style.display = "none";
}

function setStatus(state, text) {
  statusDot.className = "status-dot" + (state !== "ready" ? ` ${state}` : "");
  statusText.textContent = text;
}

function toggleBreakdown() {
  const body = breakdownPanel.querySelector(".breakdown-body");
  const isOpen = body.classList.toggle("open");
  breakdownToggle.textContent = isOpen ? "▾ Hide" : "▸ Show";
  breakdownPanel.querySelector(".breakdown-header").style.borderBottomColor =
    isOpen ? "var(--border)" : "transparent";
}

// ── Loading States ────────────────────────────────────────────────────────────
function showLoading() {
  timeBox.classList.remove("has-result");
  spaceBox.classList.remove("has-result");
  const skel = `
    <div style="display:flex;flex-direction:column;gap:8px;padding:4px 0">
      <div class="skeleton" style="height:52px;border-radius:10px;"></div>
      <div class="skeleton" style="height:14px;width:70%;"></div>
      <div class="skeleton" style="height:14px;width:50%;"></div>
    </div>`;
  timeBody.innerHTML = skel;
  spaceBody.innerHTML = skel;
  breakdownPanel.style.display = "none";
  warningsPanel.style.display = "none";
}

function showError(msg) {
  const errHtml = `
    <div class="error-state">
      <div class="error-title">❌ Analysis Error</div>
      <div class="error-msg">${escHtml(msg)}</div>
    </div>`;
  timeBody.innerHTML = errHtml;
  spaceBody.innerHTML = `<div class="idle-state"><div class="idle-icon">📦</div><div class="idle-text">Not available</div></div>`;
  timeBox.classList.remove("has-result");
  spaceBox.classList.remove("has-result");
}

// ── Analyze ───────────────────────────────────────────────────────────────────
async function runAnalysis() {
  const code = codeInput.value.trim();
  if (!code) {
    showError("Please enter some C code before clicking Analyze.");
    return;
  }

  setStatus("loading", "Analyzing…");
  btnAnalyze.classList.add("loading");
  btnAnalyze.disabled = true;
  showLoading();

  try {
    const resp = await fetch(`${API_BASE}/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code }),
    });

    const data = await resp.json();

    if (!resp.ok) {
      const detail = data.detail ?? "Unknown server error.";
      showError(detail);
      setStatus("error", "Error");
      return;
    }

    renderResults(data);
    setStatus("ready", "Done");
  } catch (err) {
    showError(
      `Could not connect to backend at ${API_BASE}\n\n` +
      `Start the backend with:\n  cd D:\\time_space\\backend\n  python -m uvicorn main:app --reload --port 8000\n\n` +
      `Or run start.ps1 to launch both servers.\n\nError: ${err.message}`
    );
    setStatus("error", "Offline");
  } finally {
    btnAnalyze.classList.remove("loading");
    btnAnalyze.disabled = false;
  }
}

// ── Render Results ────────────────────────────────────────────────────────────
function renderResults(data) {
  const { overall, overall_space, functions, all_warnings } = data;

  // ── Time Complexity Box ──────────────────────────────────────────
  const timeCls  = complexityClass(overall);
  const timeDesc = complexityDesc(overall);
  const ns = [...new Set(functions.map(f => f.detected_n))].filter(Boolean);
  const nHint = ns.length
    ? `<div class="result-n-hint">n = <code>${escHtml(ns.join(", "))}</code></div>`
    : "";

  let timeFnRows = "";
  if (functions.length > 1) {
    timeFnRows = `<div class="mini-fn-list">`;
    functions.forEach(fn => {
      timeFnRows += `
        <div class="mini-fn-row">
          <span class="mini-fn-name">${escHtml(fn.name)}()</span>
          ${fn.is_divide_conquer
            ? `<span class="tag tag-dc">D&amp;C</span>`
            : fn.is_recursive
              ? `<span class="tag tag-recursive">recursive</span>`
              : ""}
          <span class="mini-badge ${complexityClass(fn.complexity)}">${escHtml(fn.complexity)}</span>
        </div>`;
    });
    timeFnRows += `</div>`;
  }

  timeBody.innerHTML = `
    <div class="result-main">
      <div class="result-badge-row">
        <span class="result-badge ${timeCls}">${escHtml(overall)}</span>
      </div>
      <div class="result-desc">${escHtml(timeDesc)}</div>
      ${nHint}
      ${timeFnRows}
    </div>`;
  timeBox.classList.add("has-result");

  // ── Space Complexity Box ─────────────────────────────────────────
  const spaceCls  = complexityClass(overall_space);
  const spaceDescTxt = spaceDesc(overall_space);

  let spaceFnRows = "";
  if (functions.length > 1) {
    spaceFnRows = `<div class="mini-fn-list">`;
    functions.forEach(fn => {
      spaceFnRows += `
        <div class="mini-fn-row">
          <span class="mini-fn-name">${escHtml(fn.name)}()</span>
          <span class="mini-badge ${complexityClass(fn.space_complexity)}">${escHtml(fn.space_complexity)}</span>
        </div>`;
    });
    spaceFnRows += `</div>`;
  }

  spaceBody.innerHTML = `
    <div class="result-main">
      <div class="result-badge-row">
        <span class="result-badge ${spaceCls}">${escHtml(overall_space)}</span>
      </div>
      <div class="result-desc">${escHtml(spaceDescTxt)}</div>
      ${spaceFnRows}
    </div>`;
  spaceBox.classList.add("has-result");

  // ── Function Breakdown ───────────────────────────────────────────
  if (functions.length > 0) {
    breakdownTitle.textContent = `Function Breakdown (${functions.length})`;
    breakdownBody.innerHTML = functions.map(fn => `
      <div class="fn-row">
        <span class="fn-name">${escHtml(fn.name)}()</span>
        <span class="fn-tags">
          ${fn.is_divide_conquer
            ? `<span class="tag tag-dc">D&amp;C</span>`
            : fn.is_recursive
              ? `<span class="tag tag-recursive">recursive</span>`
              : ""}
        </span>
        <span class="fn-complexities">
          <span class="mini-badge ${complexityClass(fn.complexity)}" title="Time">${escHtml(fn.complexity)}</span>
          <span class="mini-badge ${complexityClass(fn.space_complexity)}" title="Space">${escHtml(fn.space_complexity)}</span>
        </span>
      </div>
    `).join("");

    // Open breakdown by default if >1 function
    const body = breakdownPanel.querySelector(".breakdown-body");
    if (functions.length > 1 && !body.classList.contains("open")) {
      body.classList.add("open");
      breakdownToggle.textContent = "▾ Hide";
      breakdownPanel.querySelector(".breakdown-header").style.borderBottomColor = "var(--border)";
    }
    breakdownPanel.style.display = "block";
  } else {
    breakdownPanel.style.display = "none";
  }

  // ── Warnings ─────────────────────────────────────────────────────
  if (all_warnings.length > 0) {
    warningsBody.innerHTML = all_warnings.map(w => `
      <div class="warn-item">
        <span class="warn-dot"></span>
        <span>${escHtml(w)}</span>
      </div>
    `).join("");
    warningsPanel.style.display = "block";
  } else {
    warningsPanel.style.display = "none";
  }
}

// ── Utilities ─────────────────────────────────────────────────────────────────
function escHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
