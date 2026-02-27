# OpenClaw 对接 WorldMonitor API（最小模板）

WorldMonitor 的新接口是统一 RPC 网关：

- 路径：`POST /api/{domain}/v1/{rpc}`
- 基础地址：`https://worldmonitor.app/api`

可直接使用仓库中的示例脚本：

```bash
python examples/openclaw_worldmonitor_collector.py \
  --rpc conflict/v1/list-conflict-events \
  --interval 60 \
  --time-range 24h
```

## 可选鉴权

```bash
export WORLDMONITOR_KEY="your_key"
```

脚本会自动把它放进请求头：`X-WorldMonitor-Key`。

## 设计说明

- **轮询采集**：固定间隔循环拉取
- **增量字段预留**：尝试携带 `sinceMs`（部分 RPC 可忽略未知字段）
- **重试策略**：网络错误和 5xx 自动指数退避
- **限流处理**：429 读取 `Retry-After`
- **鉴权失败快速退出**：401/403 直接报错返回

## 注意

- 浏览器直接调用可能被 CORS 限制，建议在 OpenClaw 后端采集。
- 各 RPC 的请求/响应字段不同，实际生产中请按 proto 定义定制 payload 与解析。
