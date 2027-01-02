# Task runner (D-011). Needs uv, Rust and Node: `make setup` says so if one is missing.
.PHONY: setup setup-rust test test-all test-page test-floor test-stock test-learn test-views test-rest test-half-1 test-half-2 lint format typecheck check rust-browser rust-page website-files demo studio bench docs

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

# `test` is about the rules of the factory, and for every change. `test-all` also trains, and compares
# the website with Python for minutes: CI plays it for a release only (D-016).
# Six parts, at the same time. What all of them need is built before, so
# that no part changes it while another one reads it.
PAGE := tests/test_web_page.py
FLOOR := tests/test_simulated_day.py tests/test_website_visit.py
# The other slow ones of a full factory, in three lists that take about as long.
STOCK := $(addprefix tests/test_,stock.py surprises.py absence.py comparison.py)
LEARN := $(addprefix tests/test_,everything.py buying.py years.py)
VIEWS := $(addprefix tests/test_,new_orders.py seasons.py mega_factory.py hiring.py live_lists.py \
  warehouse_on_page.py made_up_runs.py network.py)

WHICH := -m "not long"

test-all:
	@$(MAKE) --no-print-directory test WHICH=

test: PARTS = test-page test-floor test-stock test-learn test-views test-rest

# Both together are `test`. CI plays each half on another version of Python.
test-half-1: PARTS = test-page test-stock test-learn
test-half-2: PARTS = test-floor test-views test-rest

test test-half-1 test-half-2: rust-browser
	cd rust && cargo test --locked --quiet
	uv sync --locked --quiet
	@BROWSER_VERSION_IS_BUILT=1 $(MAKE) --no-print-directory -j4 $(PARTS)

test-page:
	uv run --no-sync pytest -q $(WHICH) $(PAGE)

test-floor:
	uv run --no-sync pytest -q $(WHICH) $(FLOOR)

test-stock:
	uv run --no-sync pytest -q $(WHICH) $(STOCK)

test-learn:
	uv run --no-sync pytest -q $(WHICH) $(LEARN)

test-views:
	uv run --no-sync pytest -q $(WHICH) $(VIEWS)

test-rest:
	uv run --no-sync pytest -q $(WHICH) $(addprefix --ignore=,$(PAGE) $(FLOOR) $(STOCK) $(LEARN) $(VIEWS))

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

# The website uses the types that come with the Rust code.
typecheck: rust-browser
	uv run mypy
	npm --prefix web run --silent typecheck

check: lint typecheck test

# Builds the Rust code for the browser, into rust/web/pkg/.
rust-browser:
	@found="$$(wasm-bindgen --version 2>/dev/null || echo none)"; \
	[ "$$found" = "wasm-bindgen $(WASM_BINDGEN)" ] || { \
	  echo "Needs the wasm-bindgen command, version $(WASM_BINDGEN); found: $$found." >&2; \
	  echo "Run make setup. If that changes nothing, add ~/.cargo/bin to your PATH." >&2; exit 1; }
	cd rust && cargo build --locked --quiet --profile browser --features browser --target wasm32-unknown-unknown
	wasm-bindgen --target web --remove-name-section --out-dir rust/web/pkg \
	  rust/target/wasm32-unknown-unknown/browser/bikefactory_core.wasm

# Opens a small page that asks the Rust code for a number.
rust-page: rust-browser
	uv run python rust/web/serve.py

# The factory and the methods for the website: needed after a change of one of them,
# like a newly trained network.
website-files:
	uv run python -m bikefactory.website_files

# Builds the website and opens it, as a visitor gets it. Goes on until Ctrl+C.
demo: rust-browser
	npm --prefix web run build
	npm --prefix web run preview -- --open

# Builds the pages and opens the one to train networks. Later `uv run bikefactory studio` is enough.
studio: rust-browser
	npm --prefix web run build
	uv run bikefactory studio

# How long a day of orders takes. Close heavy programs first.
bench:
	uv run python tests/bench.py

docs:
	@echo "make docs: not built yet, E08-S02 (Explain how the AI works) adds it" >&2
	@exit 1
