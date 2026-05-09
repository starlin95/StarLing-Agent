# StarLing-Agent部署指南

## 系统概述

StarLing-Agent是一个基于Python的智能体系统，提供技术和营销领域的全方位策略与执行专家服务。系统采用微服务架构，支持水平扩展和独立部署。

**作者**: StarLin

## 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                     负载均衡 (Nginx)                     │
├─────────────────────────────────────────────────────────────┤
│                    API网关 (Kong)                        │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐   │
│  │ Agent服务   │ │ Memory服务  │ │ Evolution   │   │
│  └─────────────┘ └─────────────┘ └─────────────┘   │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐   │
│  │ Tech服务    │ │ Marketing   │ │ MCP服务     │   │
│  └─────────────┘ └─────────────┘ └─────────────┘   │
├─────────────────────────────────────────────────────────────┤
│                    数据层                                │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐   │
│  │  Neo4j     │ │  Redis      │ │ PostgreSQL  │   │
│  └─────────────┘ └─────────────┘ └─────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

## 环境要求

### 基础环境
- 操作系统：Linux (Ubuntu 20.04+ 或 CentOS 7+)
- Python：3.10+
- Docker：20.10+
- Docker Compose：2.0+
- 内存：至少16GB
- CPU：至少4核
- 存储：至少100GB

### 软件依赖
- 数据库：
  - Neo4j 4.4+（知识图谱）
  - Redis 6.0+（缓存和会话）
  - PostgreSQL 13+（结构化数据）
- 消息队列：RabbitMQ 3.8+（可选）
- 监控：Prometheus + Grafana（可选）

## 快速部署

### 1. 使用Docker Compose快速启动

```bash
# 克隆项目
git clone https://github.com/StarLinDev/StarLing-Agent.git
cd starling-agent

# 配置环境变量
cp .env.example .env
vi .env  # 根据需要修改配置

# 启动服务
docker-compose up -d

# 查看日志
docker-compose logs -f

# 初始化数据库
docker-compose exec agent python scripts/init_db.py
```

### 2. 使用Kubernetes部署

```bash
# 创建命名空间
kubectl create namespace starling-agent

# 部署配置
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/secrets.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/ingress.yaml

# 检查部署状态
kubectl get pods -n starling-agent
kubectl get services -n starling-agent
```

## 详细部署步骤

### 步骤1：准备环境

```bash
# 更新系统包
sudo apt-get update && sudo apt-get upgrade -y

# 安装Python 3.10
sudo apt-get install -y python3.10 python3.10-venv python3-pip

# 创建Python虚拟环境
python3.10 -m venv /opt/starling-agent
source /opt/starling-agent/bin/activate

# 安装依赖
pip install -r requirements.txt
```

### 步骤2：安装和配置数据库

#### Neo4j配置
```bash
# 拉取Neo4j Docker镜像
docker pull neo4j:4.4

# 创建数据目录
mkdir -p /data/neo4j/{data,logs,import,plugins,metrics}

# 启动Neo4j
docker run -d \
  --name neo4j \
  -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/password \
  -v /data/neo4j/data:/data \
  -v /data/neo4j/logs:/logs \
  neo4j:4.4
```

#### Redis配置
```bash
# 拉取Redis镜像
docker pull redis:6.0-alpine

# 创建数据目录
mkdir -p /data/redis

# 启动Redis
docker run -d \
  --name redis \
  -p 6379:6379 \
  -v /data/redis:/data \
  redis:6.0-alpine \
  redis-server --appendonly yes
```

#### PostgreSQL配置
```bash
# 拉取PostgreSQL镜像
docker pull postgres:13

# 创建数据目录
mkdir -p /data/postgres

# 启动PostgreSQL
docker run -d \
  --name postgres \
  -p 5432:5432 \
  -e POSTGRES_PASSWORD=yourpassword \
  -e POSTGRES_DB=starling_agent \
  -v /data/postgres:/var/lib/postgresql/data \
  postgres:13
```

### 步骤3：配置应用

```bash
# 复制配置文件
cp configs/config.example.yaml configs/config.yaml

# 编辑配置
vi configs/config.yaml
```

关键配置项：
- LLM API配置
- 数据库连接信息
- 服务端口配置
- 日志级别
- 监控配置

### 步骤4：部署应用服务

```bash
# 构建Docker镜像
docker build -t starling-agent:latest .

# 启动各服务
# Agent服务
docker run -d --name agent-service \
  -p 8000:8000 \
  --link neo4j:neo4j \
  --link redis:redis \
  --link postgres:postgres \
  -v $(pwd)/configs:/app/configs \
  starling-agent:latest python -m core.agent

# Memory服务
docker run -d --name memory-service \
  -p 8001:8001 \
  --link neo4j:neo4j \
  --link redis:redis \
  starling-agent:latest python -m core.memory

# Evolution服务
docker run -d --name evolution-service \
  -p 8002:8002 \
  --link redis:redis \
  starling-agent:latest python -m core.evolution

# MCP服务
docker run -d --name mcp-service \
  -p 8003:8003 \
  starling-agent:latest python -m interfaces.mcp
```

### 步骤5：配置负载均衡和API网关

```bash
# 安装Nginx
sudo apt-get install -y nginx

# 配置Nginx
cat > /etc/nginx/sites-available/starling-agent <<EOF
upstream backend {
    least_conn;
    server agent-service:8000;
    server memory-service:8001;
    server evolution-service:8002;
}

server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /ws {
        proxy_pass http://backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
EOF

# 启用配置
sudo ln -s /etc/nginx/sites-available/starling-agent /etc/nginx/sites-enabled/
sudo systemctl restart nginx
```

## 健康检查

```bash
# 检查服务状态
curl http://localhost:8000/health
curl http://localhost:8001/health
curl http://localhost:8002/health
curl http://localhost:8003/health

# 检查数据库连接
docker exec neo4j cypher-shell -u neo4j -p password "MATCH (n) RETURN count(n) as count"
docker exec redis redis-cli ping
docker exec postgres psql -U postgres -d starling_agent -c "SELECT 1;"
```

## 监控和日志

### 日志查看
```bash
# Docker日志
docker-compose logs -f agent
docker-compose logs -f memory
docker-compose logs -f evolution

# 应用日志
tail -f logs/starling_agent.log
```

### 监控配置
部署Prometheus和Grafana进行系统监控：

```bash
# 启动Prometheus
docker run -d --name prometheus \
  -p 9090:9090 \
  -v $(pwd)/configs/prometheus.yml:/etc/prometheus/prometheus.yml \
  prom/prometheus

# 启动Grafana
docker run -d --name grafana \
  -p 3000:3000 \
  grafana/grafana
```

## 故障排查

### 常见问题

1. **服务启动失败**
   - 检查配置文件是否正确
   - 查看日志文件
   - 验证数据库连接

2. **数据库连接失败**
   - 确认数据库服务运行中
   - 检查网络连接
   - 验证连接参数

3. **性能问题**
   - 检查系统资源使用
   - 调整并发参数
   - 启用缓存

### 日志分析
```bash
# 查看错误日志
grep ERROR logs/starling_agent.log | tail -20

# 分析性能日志
grep "execution_time" logs/starling_agent.log | awk '{sum+=$2; count++} END {print "平均:", sum/count}'
```

## 升级和维护

### 滚动升级
```bash
# 拉取新镜像
docker pull starling-agent:latest

# 逐个重启服务
docker stop agent-service
docker rm agent-service
docker run -d --name agent-service \
  -p 8000:8000 \
  --link neo4j:neo4j \
  --link redis:redis \
  starling-agent:latest python -m core.agent

# 重复其他服务...
```

### 数据备份
```bash
# Neo4j备份
docker exec neo4j neo4j-admin dump \
  --database=neo4j \
  --to=/backup/neo4j/backup.dump

# Redis备份
docker exec redis redis-cli BGSAVE

# PostgreSQL备份
docker exec postgres pg_dump -U postgres starling_agent > /backup/postgres/backup.sql
```

## 安全建议

1. **网络安全**
   - 使用HTTPS加密通信
   - 配置防火墙规则
   - 限制网络访问

2. **应用安全**
   - 启用身份认证
   - 实施访问控制
   - 加密敏感数据

3. **数据安全**
   - 定期备份数据
   - 加密存储数据
   - 实施审计日志

## 性能优化

1. **数据库优化**
   - 配置适当的缓存大小
   - 优化查询语句
   - 使用索引

2. **应用优化**
   - 调整并发参数
   - 启用连接池
   - 优化内存使用

3. **系统优化**
   - 调整内核参数
   - 优化文件描述符限制
   - 配置swap空间

## 生产环境检查清单

- [ ] 所有服务正常运行
- [ ] 数据库连接稳定
- [ ] 负载均衡配置正确
- [ ] 监控系统正常工作
- [ ] 日志记录完整
- [ ] 备份计划已实施
- [ ] 安全策略已配置
- [ ] 性能测试通过
- [ ] 灾难恢复计划就绪

## 扩展策略

### 水平扩展
- 增加服务实例数量
- 使用负载均衡分发请求
- 配置会话亲和性

### 垂直扩展
- 增加服务器资源
- 优化数据库配置
- 使用更快的存储

## 支持和维护

- 技术文档：/docs
- API文档：/docs/api
- 问题报告：https://github.com/StarLinDev/StarLing-Agent/issues
- 邮件支持：support@starling-agent.com

## 许可证

MIT License