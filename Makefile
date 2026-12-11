.PHONY: fmt fmt-python fmt-rust

fmt: fmt-python fmt-rust

fmt-python:
	uv run ruff format .
	uv run ruff check --fix .

fmt-rust:
	cargo fmt --manifest-path tui/Cargo.toml
