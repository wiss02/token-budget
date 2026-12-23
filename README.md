<p align="center">
  <img src="assets/banner.svg" alt="token-budget banner" width="100%" />
</p>

<p align="center">
  <a href="https://github.com/wiss02/token-budget/actions/workflows/ci.yml">
    <img src="https://github.com/wiss02/token-budget/actions/workflows/ci.yml/badge.svg" alt="CI Status" />
  </a>
  <img src="https://img.shields.io/badge/python-3.10%2B-38BDF8?style=flat" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/dependencies-0%20(stdlib%20only)-34D399?style=flat" alt="Zero Dependencies" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT License" /></a>
</p>

<p align="center"><b>English</b> | <a href="README.es.md">Español</a></p>

---

**Know how many LLM tokens your repository burns — and auto-generate a `.cursorignore` / `.claudeignore` / `.codexignore` to cut wasted context — in under 1 second, 100% offline.**

## Features

- **Code-Aware Token Estimator:** Fast zero-dependency estimation across your entire repository without calling any API.
- **Multi-Model Cost & Context Window Comparison:** Instantly see whether your project fits in a single prompt and compare estimated input cost across **Gemini 2.5**, **GPT / Codex**, **Claude**, **DeepSeek**, and **Groq**.
- **Context Hog Detector:** Spots lockfiles (`package-lock.json`, `Cargo.lock`), minified bundles, huge SVGs, and JSON dumps that waste 80% of your coding agent's context window.
- **One-Command `.aiignore` Generator:** Outputs a ready-to-use ignore file tailored to your project.

## Quick Install & Usage

```bash
pip install git+https://github.com/wiss02/token-budget.git

# Estimate tokens, detect hogs, and compare model costs
token-budget analyze .

# Auto-generate an optimized ignore file for Cursor / Claude Code / Codex
token-budget ignore . -o .cursorignore
```

## License

MIT License — see [LICENSE](LICENSE).

## Estimation limits

Token counts are character-based heuristics rather than exact model tokenization. The built-in pricing table is illustrative and may be outdated; verify current provider prices independently. Directory scans skip symlinks and non-UTF-8/binary files. Generated ignore patterns are gitignore-style suggestions; confirm your agent supports that syntax and review before installing.

## Maintenance

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) and [CHANGELOG.md](CHANGELOG.md).
