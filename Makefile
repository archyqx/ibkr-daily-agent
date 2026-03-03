SHELL := /bin/sh
.PHONY: bootstrap up down test lint fmt clean daily rebalance help

help:
	@echo "IBKR Daily Agent - Makefile"
	@echo ""
	@echo "Usage:"
	@echo "  make bootstrap  - 安装依赖"
	@echo "  make up         - 启动服务"
	@echo "  make down       - 停止服务"
	@echo "  make test       - 运行测试"
	@echo "  make lint       - 代码检查"
	@echo "  make fmt        - 格式化代码"
	@echo "  make clean      - 清理临时文件"
	@echo "  make daily      - 运行每日报告"
	@echo "  make rebalance  - 运行调仓（dry-run）"

bootstrap:
	@echo "Installing dependencies with uv..."
	uv sync
	@echo "Bootstrap complete."

up:
	docker compose -f docker-compose-data.yml -f docker-compose.yml up -d

down:
	docker compose -f docker-compose-data.yml -f docker-compose.yml down

test:
	uv run pytest tests/unit/ -v

lint:
	uv run ruff check libs/ services/ apps/ tests/

fmt:
	uv run ruff format libs/ services/ apps/ tests/

clean:
	rm -rf out/ .pytest_cache/ .ruff_cache/
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	@echo "Clean complete."

daily:
	uv run python -m apps.console.run_daily --date $$(date +%Y-%m-%d) --skip-ingest

rebalance:
	uv run python -m apps.console.run_rebalance --dry-run
