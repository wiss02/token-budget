"""Fast local code-aware token estimator, model cost table, and .aiignore generator."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

SKIP_DIRS = {".git", ".hg", ".svn", "__pycache__", ".venv", "venv", "node_modules", ".gradle", "build", "dist", "target"}

BINARY_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz", ".tar",
    ".apk", ".jar", ".so", ".dll", ".exe", ".woff", ".woff2", ".ttf", ".mp3", ".mp4", ".db", ".sqlite",
}

HOG_PATTERNS = {
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "poetry.lock",
    "Cargo.lock",
    "composer.lock",
    "Pipfile.lock",
}

CODE_EXTS = {".py", ".kt", ".kts", ".java", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".c", ".cpp", ".h", ".cs", ".swift", ".sh"}


@dataclass(frozen=True)
class ModelTier:
    name: str
    provider: str
    input_per_1m_usd: float
    context_window: int


DEFAULT_MODELS: List[ModelTier] = [
    ModelTier("Gemini 2.5 Flash", "Google", 0.15, 1_000_000),
    ModelTier("Gemini 2.5 Pro", "Google", 1.25, 1_000_000),
    ModelTier("GPT-4o mini / Codex Lite", "OpenAI", 0.15, 128_000),
    ModelTier("GPT-5 / Codex", "OpenAI", 1.25, 400_000),
    ModelTier("Claude Sonnet", "Anthropic", 3.00, 200_000),
    ModelTier("Claude Haiku", "Anthropic", 0.80, 200_000),
    ModelTier("DeepSeek V3", "DeepSeek", 0.27, 128_000),
    ModelTier("Llama 3.3 70B (Groq)", "Groq", 0.59, 128_000),
]


@dataclass
class FileTokens:
    path: str
    tokens: int
    bytes_size: int
    is_hog: bool = False
    hog_reason: str = ""


@dataclass
class BudgetReport:
    root_name: str
    total_files: int
    total_tokens: int
    total_bytes: int
    dir_tokens: Dict[str, int]
    top_files: List[FileTokens]
    hogs: List[FileTokens] = field(default_factory=list)


def estimate_text_tokens(text: str, ext: str = "") -> int:
    """Fast heuristic token estimator (~3.4 chars/token for dense code/JSON, ~4.1 for prose)."""
    if not text:
        return 0
    ext_l = ext.lower()
    if ext_l in {".json", ".xml", ".svg", ".lock"}:
        divisor = 3.1
    elif ext_l in CODE_EXTS:
        divisor = 3.5
    else:
        divisor = 4.1
    return max(1, int(round(len(text) / divisor)))


def _detect_hog(path: Path, tokens: int) -> tuple[bool, str]:
    name = path.name
    lower = name.lower()
    if name in HOG_PATTERNS or lower.endswith(".lock"):
        return True, "lockfile"
    if lower.endswith(".min.js") or lower.endswith(".min.css") or lower.endswith(".map"):
        return True, "minified/sourcemap"
    if lower.endswith(".svg") and tokens > 1500:
        return True, "large-svg"
    if lower.endswith(".json") and tokens > 5000:
        return True, "large-json-data"
    if tokens > 15_000:
        return True, "very-large-file"
    return False, ""


def analyze_budget(target: Path, max_file_bytes: int = 3_000_000) -> BudgetReport:
    if max_file_bytes <= 0:
        raise ValueError("max_file_bytes must be positive")
    root = target.resolve()
    if not root.exists():
        raise FileNotFoundError(f"Path not found: {root}")

    if root.is_file():
        if root.stat().st_size > max_file_bytes or root.suffix.lower() in BINARY_EXTS:
            raise ValueError("File exceeds scan limit or is a recognized binary type")
        with root.open("rb") as stream:
            raw = stream.read(max_file_bytes + 1)
        if len(raw) > max_file_bytes or b"\x00" in raw:
            raise ValueError("File exceeds scan limit or contains binary data")
        text = raw.decode("utf-8")
        tok = estimate_text_tokens(text, root.suffix)
        is_hog, reason = _detect_hog(root, tok)
        ft = FileTokens(root.name, tok, root.stat().st_size, is_hog, reason)
        return BudgetReport(
            root_name=root.name,
            total_files=1,
            total_tokens=tok,
            total_bytes=ft.bytes_size,
            dir_tokens={"(file)": tok},
            top_files=[ft],
            hogs=[ft] if is_hog else [],
        )

    files: List[FileTokens] = []
    dir_tokens: Counter[str] = Counter()
    total_tokens = 0
    total_bytes = 0

    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        rel_parts = path.relative_to(root).parts
        if any(part in SKIP_DIRS for part in rel_parts[:-1]):
            continue
        if path.suffix.lower() in BINARY_EXTS:
            continue
        try:
            size = path.stat().st_size
            if size > max_file_bytes:
                continue
            with path.open("rb") as stream:
                raw = stream.read(max_file_bytes + 1)
            if len(raw) > max_file_bytes or b"\x00" in raw:
                continue
            text = raw.decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue

        tok = estimate_text_tokens(text, path.suffix)
        is_hog, reason = _detect_hog(path, tok)
        rel_str = "/".join(rel_parts)
        ft = FileTokens(rel_str, tok, size, is_hog, reason)
        files.append(ft)

        total_tokens += tok
        total_bytes += size
        top_dir = rel_parts[0] if len(rel_parts) > 1 else "(root)"
        dir_tokens[top_dir] += tok

    top_files = sorted(files, key=lambda x: x.tokens, reverse=True)[:15]
    hogs = sorted([f for f in files if f.is_hog], key=lambda x: x.tokens, reverse=True)

    return BudgetReport(
        root_name=root.name,
        total_files=len(files),
        total_tokens=total_tokens,
        total_bytes=total_bytes,
        dir_tokens=dict(dir_tokens.most_common(12)),
        top_files=top_files,
        hogs=hogs,
    )


def estimate_costs(total_tokens: int, models: List[ModelTier] = DEFAULT_MODELS) -> List[Dict[str, object]]:
    rows = []
    for m in models:
        cost = round((total_tokens / 1_000_000) * m.input_per_1m_usd, 6)
        fits = total_tokens <= m.context_window
        pct = round((total_tokens / m.context_window) * 100, 1)
        rows.append(
            {
                "model": m.name,
                "provider": m.provider,
                "estimated_input_usd": cost,
                "context_window": m.context_window,
                "window_usage_pct": pct,
                "fits_single_prompt": fits,
            }
        )
    return rows


def generate_aiignore(report: BudgetReport) -> str:
    lines = [
        "# Generated by token-budget (https://github.com/wiss02/token-budget)",
        "# Drop this into .cursorignore, .claudeignore, or .codexignore to save LLM tokens.",
        "",
        "# Standard build & dependency folders",
        "node_modules/",
        ".venv/",
        "venv/",
        "dist/",
        "build/",
        "target/",
        ".gradle/",
        "__pycache__/",
        "",
        "# Lockfiles & minified bundles",
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "*.min.js",
        "*.min.css",
        "*.map",
    ]
    if report.hogs:
        lines.append("")
        lines.append("# Detected context hogs in this repository")
        for hog in report.hogs[:25]:
            if any(c in hog.path for c in "\r\n"):
                continue
            # Ignore syntax has no inline comments; escape pattern metacharacters.
            escaped = "".join("\\" + c if c in "[]*?#!\\ " else c for c in hog.path)
            lines.append(f"# ~{hog.tokens:,} tokens ({hog.hog_reason})")
            lines.append("/" + escaped)
    return "\n".join(lines) + "\n"
