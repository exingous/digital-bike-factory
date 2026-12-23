# Task runner (D-011). Needs uv, Rust and Node: `make setup` says so if one is missing.
.PHONY: setup setup-rust test lint format typecheck check rust-browser rust-page demo bench docs

# The wasm-bindgen command must be the same version as the library, so read it from there.
WASM_BINDGEN := $(shell sed -n 's/^wasm-bindgen = .*"=\([0-9.]*\)".*/\1/p' rust/Cargo.toml)

setup: setup-rust
	@command -v node >/dev/null || { \
	  echo "Node is missing: the tests run the browser version of the Rust code with it." >&2; \
	  echo "Install it from https://nodejs.org, then run make setup again." >&2; exit 1; }
	uv sync

# The Rust version is in rust/rust-toolchain.toml.
setup-rust:
	@command -v rustup >/dev/null && command -v cargo >/dev/null || { \
	  echo "Rust is missing. Install it with rustup (https://rustup.rs):" >&2; \
	  echo "  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh" >&2; \
	  echo "Then open a new terminal and run make setup again." >&2; exit 1; }
	cd rust && rustup toolchain install
	@echo "Getting the wasm-bindgen command (compiles for about a minute the first time)"
	@cd rust && cargo install --quiet wasm-bindgen-cli --version $(WASM_BINDGEN) --locked

test:
	cd rust && cargo test --locked --quiet
	uv run pytest -q $(PYTEST_ARGS)

lint:
	uv run ruff check .
	uv run ruff format --check .
	cd rust && cargo fmt --check
	cd rust && cargo clippy --locked --quiet --features python -- -D warnings
	cd rust && cargo clippy --locked --quiet --features browser --target wasm32-unknown-unknown -- -D warnings

format:
	uv run ruff format .
	cd rust && cargo fmt

typecheck:
	uv run mypy

check: lint typecheck test

# Builds the Rust code for the browser, into rust/web/pkg/.
rust-browser:
	@found="$$(wasm-bindgen --version 2>/dev/null || echo none)"; \
	[ "$$found" = "wasm-bindgen $(WASM_BINDGEN)" ] || { \
	  echo "Needs the wasm-bindgen command, version $(WASM_BINDGEN); found: $$found." >&2; \
	  echo "Run make setup. If that changes nothing, add ~/.cargo/bin to your PATH." >&2; exit 1; }
	cd rust && cargo build --locked --quiet --release --features browser --target wasm32-unknown-unknown
	wasm-bindgen --target web --out-dir rust/web/pkg \
	  rust/target/wasm32-unknown-unknown/release/bikefactory_core.wasm

# Opens a small page that asks the Rust code for a number.
rust-page: rust-browser
	uv run python rust/web/serve.py

demo:
	@echo "make demo: not built yet, E06-S03 (Put a first page online) adds it" >&2
	@exit 1

# How long a day of 200 orders takes. Close heavy programs first.
bench:
	uv run python tests/bench.py

docs:
	@echo "make docs: not built yet, E08-S02 (Explain how the AI works) adds it" >&2
	@exit 1
