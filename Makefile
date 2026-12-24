# Task runner (D-011). Needs uv, Rust and Node: `make setup` says so if one is missing.
.PHONY: setup setup-rust test lint format typecheck check rust-browser rust-page recorded-day demo bench docs

# The wasm-bindgen command must be the same version as the library, so read it from there.
WASM_BINDGEN := $(shell sed -n 's/^wasm-bindgen = .*"=\([0-9.]*\)".*/\1/p' rust/Cargo.toml)

setup: setup-rust
	@command -v node >/dev/null || { \
	  echo "Node is missing: it builds the website, and the tests run the browser code with it." >&2; \
	  echo "Install it from https://nodejs.org, then run make setup again." >&2; exit 1; }
	uv sync
	npm --prefix web ci --no-audit --no-fund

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
	npm --prefix web run --silent lint

format:
	uv run ruff format .
	cd rust && cargo fmt
	npm --prefix web run --silent format

typecheck:
	uv run mypy
	npm --prefix web run --silent typecheck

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

# Plays the day of the website again: needed after a change of the network, the factory or the rules.
recorded-day:
	uv run python -m bikefactory.recorded_day

# Builds the website and opens it, as a visitor gets it. Goes on until Ctrl+C.
demo:
	npm --prefix web run build
	npm --prefix web run preview -- --open

# How long a day of 200 orders takes. Close heavy programs first.
bench:
	uv run python tests/bench.py

docs:
	@echo "make docs: not built yet, E08-S02 (Explain how the AI works) adds it" >&2
	@exit 1
