#!/bin/bash
# deploy.sh - IBKR Daily Agent 一键部署脚本

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 日志函数
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查依赖
check_dependencies() {
    log_info "检查依赖..."
    
    command -v docker >/dev/null 2>&1 || { log_error "需要安装 Docker"; exit 1; }
    command -v docker-compose >/dev/null 2>&1 || { log_error "需要安装 Docker Compose"; exit 1; }
    
    log_success "依赖检查通过"
}

# 检查配置文件
check_config() {
    log_info "检查配置文件..."
    
    if [ ! -f ".env" ]; then
        log_warn ".env 文件不存在，从模板创建..."
        cp .env.example .env
        log_warn "请编辑 .env 文件配置你的 API Keys"
    fi
    
    if [ ! -f "configs/account_dna.yaml" ]; then
        log_warn "account_dna.yaml 不存在，从模板创建..."
        mkdir -p configs
        cp configs/account_dna.yaml.example configs/account_dna.yaml 2>/dev/null || true
    fi
    
    # 检查关键配置
    source .env
    
    if [ -z "$OPENAI_API_KEY" ] && [ -z "$ANTHROPIC_API_KEY" ]; then
        log_warn "未配置 LLM API Key，AI 分析功能将不可用"
    fi
    
    log_success "配置检查完成"
}

# 创建必要目录
setup_directories() {
    log_info "创建数据目录..."
    
    mkdir -p out
    mkdir -p logs
    mkdir -p data/postgres
    mkdir -p data/redis
    
    log_success "目录创建完成"
}

# 拉取镜像
pull_images() {
    log_info "拉取 Docker 镜像..."
    docker-compose -f docker-compose.full.yml pull
    log_success "镜像拉取完成"
}

# 启动基础设施（Postgres + Redis）
start_infrastructure() {
    log_info "启动基础设施（PostgreSQL + Redis）..."
    docker-compose -f docker-compose-data.yml up -d
    
    log_info "等待数据库初始化（30秒）..."
    sleep 30
    
    # 运行迁移
    log_info "运行数据库迁移..."
    python -m apps.console.migrate_db || {
        log_warn "迁移失败，可能是 Python 环境未激活"
        log_info "尝试使用 Docker 运行迁移..."
        docker-compose -f docker-compose-data.yml exec postgres psql -U root -d ibkr_agent -f /docker-entrypoint-initdb.d/*.sql
    }
    
    log_success "基础设施启动完成"
}

# 构建应用镜像
build_images() {
    log_info "构建应用镜像..."
    docker-compose -f docker-compose.full.yml build
    log_success "镜像构建完成"
}

# 启动完整服务
start_services() {
    log_info "启动所有服务..."
    docker-compose -f docker-compose.full.yml up -d
    
    log_info "等待服务就绪（60秒）..."
    sleep 60
    
    log_success "所有服务已启动"
}

# 健康检查
health_check() {
    log_info "执行健康检查..."
    
    # 检查 PostgreSQL
    if docker-compose -f docker-compose-data.yml exec -T postgres pg_isready -U root -d ibkr_agent >/dev/null 2>&1; then
        log_success "PostgreSQL 健康"
    else
        log_error "PostgreSQL 不健康"
        return 1
    fi
    
    # 检查 Redis
    if docker-compose -f docker-compose-data.yml exec -T redis redis-cli ping | grep -q PONG; then
        log_success "Redis 健康"
    else
        log_error "Redis 不健康"
        return 1
    fi
    
    # 检查 Data Services
    if curl -s http://localhost:8001/health | grep -q "ok"; then
        log_success "Data Services 健康"
    else
        log_warn "Data Services 可能还未完全就绪"
    fi
    
    # 检查 Dashboard
    if curl -s http://localhost:8501/_stcore/health >/dev/null 2>&1; then
        log_success "Dashboard 健康"
    else
        log_warn "Dashboard 可能还未完全就绪"
    fi
    
    log_success "健康检查完成"
}

# 显示访问信息
show_access_info() {
    echo ""
    echo "=========================================="
    echo "  IBKR Daily Agent 部署成功！"
    echo "=========================================="
    echo ""
    echo "访问地址："
    echo "  📊 Dashboard:    http://localhost:8501"
    echo "  🔌 Data Services: http://localhost:8001"
    echo "  🐘 PostgreSQL:   localhost:5432"
    echo "  🔴 Redis:        localhost:6379"
    echo ""
    echo "默认账户："
    echo "  用户名: root"
    echo "  密码:   root (请在生产环境修改)"
    echo ""
    echo "下一步操作："
    echo "  1. 访问 http://localhost:8501"
    echo "  2. 进入 '⚙️ 账户配置' 连接 IBKR Gateway"
    echo "  3. 测试连接成功后开始使用"
    echo ""
    echo "常用命令："
    echo "  查看日志:   docker-compose -f docker-compose.full.yml logs -f"
    echo "  停止服务:   ./scripts/stop.sh"
    echo "  重启服务:   ./scripts/restart.sh"
    echo "=========================================="
}

# 主函数
main() {
    echo "=========================================="
    echo "  IBKR Daily Agent 一键部署"
    echo "=========================================="
    echo ""
    
    check_dependencies
    check_config
    setup_directories
    start_infrastructure
    build_images
    start_services
    health_check
    show_access_info
}

# 根据参数执行不同操作
case "${1:-deploy}" in
    deploy)
        main
        ;;
    infra)
        check_dependencies
        check_config
        setup_directories
        start_infrastructure
        log_success "基础设施已启动"
        ;;
    build)
        build_images
        ;;
    start)
        start_services
        health_check
        show_access_info
        ;;
    stop)
        log_info "停止所有服务..."
        docker-compose -f docker-compose.full.yml down
        docker-compose -f docker-compose-data.yml down
        log_success "所有服务已停止"
        ;;
    restart)
        log_info "重启服务..."
        docker-compose -f docker-compose.full.yml restart
        log_success "服务已重启"
        ;;
    status)
        log_info "服务状态："
        docker-compose -f docker-compose.full.yml ps
        docker-compose -f docker-compose-data.yml ps
        ;;
    logs)
        docker-compose -f docker-compose.full.yml logs -f
        ;;
    *)
        echo "用法: $0 [deploy|infra|build|start|stop|restart|status|logs]"
        echo ""
        echo "命令说明："
        echo "  deploy - 完整部署（默认）"
        echo "  infra  - 仅启动基础设施（Postgres + Redis）"
        echo "  build  - 仅构建镜像"
        echo "  start  - 启动应用服务"
        echo "  stop   - 停止所有服务"
        echo "  restart- 重启服务"
        echo "  status - 查看服务状态"
        echo "  logs   - 查看日志"
        exit 1
        ;;
esac
