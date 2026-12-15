# Agent Gateway 配置快照

| 文件 | 公开范围 |
| --- | --- |
| [models.json](models.json) | 对外模型名或通配规则，以及对应的服务商引用 |
| [providers.json](providers.json) | 被公开模型引用的服务商名称及协议，不含地址和认证参数 |
| [model-catalog.json](model-catalog.json) | 官方目录的费率与阶梯条件，以及已公开的 UCloud 1017 渠道价。价格表条目不表示该模型已开放 |

[导出脚本](../scripts/export-public-gateway-config.py)只从允许的字段生成新对象。内部模型、认证信息、请求头、日志、流量路由和网关策略均不在公开范围内。公开仓库不连接生产管理接口。

## 复核快照

在仓库根目录执行以下命令即可比较当前[公开快照](https://tiny.yun/static/agentgateway.json)与仓库内容。

```sh
curl -fsS https://tiny.yun/static/agentgateway.json -o snapshot.json
python3 scripts/export-public-gateway-config.py --snapshot snapshot.json --out check
for file in models.json providers.json model-catalog.json; do
  diff -u "agentgateway/$file" "check/$file"
done
```

每天北京时间 17:15 刷新价格，成功后生成快照。17:30 计划启动校验和提交，跳过本轮刷新前的旧快照。快照的 `publishedAt` 为发布时的 Unix 秒数，不写入三个配置文件。可查看[任务记录](https://github.com/netcat-ai/public/actions/workflows/sync.yml)。
