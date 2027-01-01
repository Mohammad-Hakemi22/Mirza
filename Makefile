.PHONY: help setup build install test test-ui test-install lint check portable test-portable

help:
	@printf '%s\n' \
	  'make setup         Fetch pinned models and build the speech engine' \
	  'make build         Rebuild the engine offline after setup' \
	  'make install       Install to ~/.local (override with PREFIX=...)' \
	  'make test          Run engine, Python and recording tests' \
	  'make test-ui       Exercise the settings panel on a private display' \
	  'make test-install  Test a temporary installation' \
	  'make lint          Check Python, Rust and shell scripts' \
	  'make check         Run all native checks' \
	  'make portable      Build dist/Mirza-x86_64' \
	  'make test-portable Run portable distribution checks'

setup:
	./scripts/setup.sh

build:
	cargo build --release --frozen --target-dir target

install: build
	./scripts/install.sh

test: build
	cargo test --release --frozen --target-dir target
	./tests/run.sh

test-ui: build
	./tests/panel.sh

test-install: build
	./tests/install.sh

lint:
	ruff check .
	ruff format --check .
	cargo fmt --check
	rustfmt --edition 2024 --check portable/launcher.rs
	cargo clippy --release --frozen --all-targets -- -D warnings
	@for script in scripts/*.sh tests/*.sh portable/*.sh portable/helper; do bash -n "$$script" || exit 1; done

check: lint test test-ui test-install

portable:
	./portable/build.sh
	cd dist && sha256sum -c Mirza-x86_64.sha256

test-portable:
	cd dist && sha256sum -c Mirza-x86_64.sha256
	MIRZA_PORTABLE=1 MIRZA_BIN="$(CURDIR)/dist/Mirza-x86_64" ./tests/run.sh
	MIRZA_PORTABLE=1 ./tests/panel.sh
	./tests/desktops.sh
	./tests/minimal.sh /usr/share/sounds/freedesktop/stereo/audio-channel-front-left.oga
