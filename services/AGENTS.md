# Services 目录指南

本目录放置服务进程（FastAPI 等）。当前仅 `data_services` 已实现。

## 哪里看
- 已实现服务：`services/data_services/`
- 编排与端口映射：`docker-compose.yml`

## 怎么做
- 服务目录负责 API 协议层与依赖注入，核心业务调用 `libs/`。
- 新服务应保持与现有 compose 约定一致（端口、健康检查、环境变量注入）。
- 明确区分“已实现服务”和“占位服务”，避免误接入不存在目录。

## 禁止做什么
- 不要在服务路由层直接拼复杂 SQL 或复制领域逻辑。
- 不要破坏现有服务健康检查路径约定（`/health`、`/healthz`、`/metrics`）。
- 不要把实验脚本放到 `services/` 根目录。

## 常用命令
```bash
make up
make down
```
