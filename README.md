# 私云 AI 网关公开配置

想知道一个模型由谁提供？先在[模型清单](agentgateway/models.json)中找到模型名，查看 `value.provider.reference`，再到[服务商清单](agentgateway/providers.json)查找同名的 `id`，即可核对其协议和可公开的上游地址。

[计费参考价](agentgateway/model-catalog.json)含基础价和分层费率。价格表覆盖的模型范围大于私云实际开放的范围，表中价格也不等于会员最终账单。

## 这些文件如何更新

每天北京时间 10:00，私云从生产网关生成一份[脱敏快照](https://tiny.yun/static/agentgateway.json)。[GitHub Actions](https://github.com/netcat-ai/public/actions/workflows/sync.yml) 计划于 10:10 读取并校验快照，实际运行时间可能延后。只有内容发生变化时才会提交。最近一次检查时间见任务记录，最近一次内容变更见[提交历史](https://github.com/netcat-ai/public/commits/main/agentgateway)。

[导出规则](agentgateway/README.md)只允许公开模型绑定、服务商协议、经过核准的上游地址和计费参考价。内部模型、用户数据、认证配置、请求头和内部路由均不导出。配置反映快照生成时的情况，无法证明某次请求的实际路径或延迟。

更多背景见[请求架构](docs/architecture.md)和[网关透明度说明](docs/transparency.md)。
