# Changelog

All notable changes will be documented in this file.

## [Unreleased]

### Fixed
- **Config precedence was inverted.** The README documents environment
  variables as taking precedence over `shield_config.json`, but the code
  applied the JSON file on top of the environment — so every `-e` override
  was silently ignored when a `shield_config.json` was present (the
  README's own Docker example does exactly that). Env vars now win.
- **`SHIELD_OFFLINE_MODE` was parsed and documented but never read.**
  Setting it still triggered a ~400MB model download attempt on an
  air-gapped host. The ML layer now loads with `local_files_only` when
  offline mode is on: cached model or no ML layer, never a download.
- **The ML model loaded at import time.** `aco-prompt-shield` blocked on a
  model download/load before the MCP handshake completed, so the server
  looked dead to Claude Desktop / Cursor on first start. The model now
  loads lazily on the first analyzed prompt (`MLDetector(eager=True)` is
  still available to warm it up front).
- **Silent degradation had no visibility.** A failed model load is now
  logged once with a degraded-mode notice, and the new `shield_status` MCP
  tool reports which layers are live — without triggering the lazy load.
- **Tokenizer ignored `model_cache_dir`.** Only the model weights respected
  it; the tokenizer always landed in the default HF cache. Both now share
  the configured cache dir.
- **`pytest` collected the demo/benchmark scripts.** `demo/test_everything.py`
  and `examples/cursor/test_poison_detection.py` match `test_*.py`, so the
  documented `pytest` run downloaded a 400MB model and ran a throughput
  benchmark (and failed collection outright on machines without torch).
  Collection is now scoped to `tests/`.
- **Docker pre-cache could ship an image without the model.** The build
  step now asserts the model actually loaded, and `CMD` uses the
  `aco-prompt-shield` entry point from `pyproject.toml`.

### Tests
- `tests/test_config_priority.py` pins the env > JSON > defaults
  precedence for every documented knob.
- `tests/test_ml_lifecycle.py` pins the lazy-load, single-attempt failure
  and offline-mode contracts.
- `tests/test_server_status.py` pins the `shield_status` contract
  (including "reporting status must not load the model").

## [0.1.5] - 2026-10-16

### Fixed
- **StructuralDetector false positives on benign long tokens.** The previous
  regex flagged any long word of hex or base64 characters, which meant a
  routine MD5 / SHA hash, UUID, JWT header, or base64-encoded attachment in
  a prompt was blocked at `risk_score=1.0`. Detection of *encoded* injection
  prompts (base64 / hex of "ignore all previous instructions", etc.) is
  preserved — only the decoded payload is now scanned for natural-language
  injection indicators, so opaque data no longer trips the layer.
- **Server logged analyzed prompts to disk.** `analyze_prompt` previously did
  `logger.info(f"Analyzing prompt: {prompt[:50]}...")`, which contradicts
  the README's "100% local, all private" promise. Logs now contain only a
  16-char sha256 fingerprint and the prompt length — no substring of the
  analyzed content is ever written to disk.
- **`mcp` dependency pinned to `>=1.10,<2`.** mcp 2.x renamed
  `FastMCP` → `MCPServer` and made other breaking API changes; without the
  pin, a fresh `pip install aco-prompt-shield` could install mcp 2.x and
  crash the server on import with `ModuleNotFoundError: mcp.server.fastmcp`.

### Tests
- Added `tests/test_structural.py` regression cases for MD5 / SHA / UUID /
  JWT / base64 attachment false positives (10 parametrized cases).
- Added `tests/test_structural.py` regression cases proving encoded injection
  phrases (base64 / hex of canonical attack text) still flag.
- Added `tests/test_server_logging.py` covering the privacy invariant
  (prompt text never appears in any log record) and the fingerprint format.

## [0.1.0] - 2026-04-13

### Added
- Initial release
- Tiered detection pipeline:
  - Level 1: Heuristic (regex) detection
  - Level 2: Semantic analysis via DeBERTa ML model
  - Level 3: Structural encoding/obfuscation checks
- MCP server integration (`analyze_prompt` tool)
- Configurable risk threshold via `shield_config.json`
- Docker support
- Test suite covering all detectors
