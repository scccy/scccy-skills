# 企业 WebHook 和统一路由

## 1. 接入前核查

只读核对企业 WebHook 的 URL、末尾斜杠、事件、组织范围、启用状态和 secret 是否已配置。不要输出 secret。企业入口模板为 `POST <WEBHOOK_BASE>/gitee-project/<JENKINS_FOLDER>/<ROUTER_JOB>/`，实际以授权配置为准。核对管理端和投递端的网络访问范围，避免通过不受信任的明文链路传输凭据。

- 确认企业事件覆盖「推送代码」和「推送分支」。若仅新建分支有投递，优先排查已有 main 分支的代码更新是否被勾选。
- 核对 `<JENKINS_FOLDER>/<ROUTER_JOB>` 的触发器、命名空间、主分支过滤、路由表及 `skipLastCommitHasBeenBuild=false`。路由 Job 允许并发。每个下游 Job 自行禁用并发。
- 企业入口未覆盖目标仓库时说明缺口，由授权管理员处理。禁止另建单仓 WebHook 或给下游增加 Gitee 直接触发器。检查残留的重复入口，按授权备份和移除，其他用途的 WebHook 不动。

## 2. 事件校验与映射

1. Gitee 触发器校验 secret，路由只接受合法 `GiteeWebHookCause` 的 Push。要求 `ACTION_TYPE=PUSH`、`PUSH_DELETED=false`、命名空间 `<GITEE_NAMESPACE>`、`ref=refs/heads/main` 和非全零的 40 位十六进制 after。忽略 master、其他分支、删除、PR、评论及非法事件。
2. 读取一次脱敏的真实投递，核实插件向路由提供的仓库名字段 `human_name` / `name`。按该值精确查白名单。克隆路径只用于固定 SSH URL。未知仓库不分派，禁止从 payload 动态构造 Job 路径、命令、凭据或服务目录。
3. 先在发布主机登记服务，确认下游 Job 的六项参数、固定仓库和上游限制。备份路由 `config.xml`，只改映射，原地 POST 后回读。禁止删除路由 Job。保留其他仓库条目、企业触发器和 secret，不改企业 WebHook 本体。
4. 路由使用受控下游 Job 和 `wait: false` 异步分派。传 `GITEE_ACTION_TYPE`、`GITEE_REF`、`GITEE_AFTER`、`GITEE_TARGET_NAMESPACE`、`GITEE_TARGET_REPO_NAME`、`GITEE_PUSH_DELETED` 六个字符串。下游独立检查唯一上游 cause、完整项目名和所有参数，见[Job 模板](job-construction.md)。

例如，校验命名空间后，按现有路由表结构表达下列映射。

| 事件仓库名 | 克隆路径 | 下游 Job |
|---|---|---|
| `sample_site_homepage` | `<GITEE_NAMESPACE>/samplesitehomepage` | `<JENKINS_FOLDER>/sample-site` |

## 3. 隔离验证和排障

- 错误 secret 应返回 401 且不排队。非 main、删除、非法 SHA、白名单外仓库不得产生下游构建。区分路由本身收到事件和下游实际入队。正确事件只派发目标 Job。
- 模拟只用独立测试 Job 和合成凭据。检查 `Content-Type: application/json`、`X-Gitee-Event: push_hooks`、`X-Gitee-Token` 是否按插件配置传入，禁止打印凭据。以下模拟值需匹配隔离白名单，不能发给真实入口。

```json
{
  "hook_name": "push_hooks",
  "ref": "refs/heads/main",
  "after": "0123456789abcdef0123456789abcdef01234567",
  "deleted": false,
  "project": {"id": 1, "name": "sample_app", "namespace": "<GITEE_NAMESPACE>", "url": "git@gitee.com:<GITEE_NAMESPACE>/sampleapp.git"},
  "repository": {"name": "sample_app", "human_name": "sample_app", "url": "git@gitee.com:<GITEE_NAMESPACE>/sampleapp.git", "git_http_url": "https://gitee.com/<GITEE_NAMESPACE>/sampleapp.git"},
  "sender": {"name": "Local CI smoke test"},
  "commits": []
}
```

- 404 先查路径、末尾斜杠和插件所需字段。路由成功却没有下游时核对事件仓库名、主分支、删除标志、目标 Job 完整路径和队列。重复或过期事件在隔离环境分别验证 unchanged 与 stale。
- 真实验收追踪获准的 main Push，记录投递 ID、时间、路由与下游构建号、cause、实际 SHA、Nexus digest、发布主机的运行实例、业务探针与飞书通知。凭单次 HTTP 200、模拟成功或路由成功不能宣布自动发布完成。禁止为验收提交空变更或绕过分支保护。
