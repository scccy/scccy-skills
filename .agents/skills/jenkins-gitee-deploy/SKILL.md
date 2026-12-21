---
name: jenkins-gitee-deploy
description: 接入、核查或维护 Amila 前后端应用的 Gitee 企业 WebHook、Jenkins 路由和下游 Job，按明确授权执行离线镜像构建、Nexus 推送、单服务发布、验收与回滚。适用于新仓库接入和已有 Job 原地更新。纯规范设计与静态审查使用 project-dev-manual，不适用于 Gitee Go。
---

# amila 通用镜像构建与发布

按技能名定位 `project-dev-manual`，从其目录读取 `references/project-dev-manual.md`（同级安装时为 `../project-dev-manual/references/project-dev-manual.md`）。单独安装时可按本技能四份指南核对。若缺少决定执行安全的规范或现场信息，列出缺口并暂停相关操作。

**技能匹配不授予执行权限。** 咨询、设计、审查或编辑技能时仅检查已有材料，不构建、不推送、不改配置、不触发 Job、不部署。执行任务先在授权范围内只读核对实际配置，列明与目标规范的差异和影响。建改 Job、构建、推送 main 或镜像、切换服务、回滚和退役分别核对本次授权，明确仓库、服务、环境和预期连带动作。推送 main 可能自动发布，授权未覆盖该后果时停止。缺少真实 Push 证据时不得报告自动发布已验通。

地址、命名空间、Folder、路由 Job、镜像仓地址（含端口）和凭据 ID 均从已核验的受控配置取得。文中的占位符和示例须先替换并固定，禁止从事件动态选取或放宽匹配。Bash 示例中的 `JENKINS_FOLDER`、`ROUTER_JOB` 和 `NEXUS_REGISTRY` 同样适用。

`Gitee Push main → 企业 WebHook → <ROUTER_JOB> → 下游 Job → Checkout → State → Build → Nexus digest → Release → 发布主机单服务验收 → 飞书通知`

## 1. 核对接入信息和凭据

- 核对 Gitee 默认及受保护发布分支 `main`、命名空间 `<GITEE_NAMESPACE>`、事件仓库名 `REPOSITORY`、克隆路径 `REPO_PATH`、固定 SSH URL，以及 Jenkins 目录、路由、下游 Job、授权范围和在途构建。事件仓库名取实际 payload 的 `human_name` / `name`，克隆路径单列。
- 确认 `TARGET`、镜像变量名、Nexus 仓库名、服务目录、Compose 服务名、端口和健康检查。记录 `state <service>`、现有容器 ID、启动时间和运行镜像。首次接入尚未注册时先登记，再查 state。
- Jenkins 管理 API 用最小权限账号和 `JENKINS_API_TOKEN`，经 `curl -K -` 标准输入传入。构建与发布使用不同的受限 SSH 凭据，固定主机指纹。不得输出或归档密钥、完整 XML、业务环境文件和原始请求头。详见[凭据与 Jenkins API](references/credentials-and-api.md)。

## 2. 准备仓库与服务

- 根 `Dockerfile` 和 `.dockerignore` 必须存在且为普通文件。Dockerfile 定义 `ARG REVISION`、`HEALTHCHECK`，基础镜像由仓库固定到 Nexus `docker-group` 的 digest。依赖随源码提供或预装到固定版本的构建镜像。平台不执行语言专用编译、依赖下载或产物筛选。
- 发布主机唯一平台根目录为 `/opt/docker/amila/`。先准备独立的 `<compose_dir>/compose.yaml`，再按 `service|compose_dir|compose_service|image_name` 写入 `services.conf`，核对无冲突。每服务 `.env`（0600）仅存一行镜像 digest 引用，业务配置按服务隔离。首次发布尚无镜像时不造占位值。
- `dispatch.sh` 只接受授权命令和注册目标。未注册返回 `INVALID_SERVICE` 并以非零状态退出，禁止转发到其他脚本。验证 Gitee 目标仓库已启用只读部署密钥。

## 3. 配置下游 Job 和统一路由

- 每个服务一个下游 Job。查询确认 404 才新建，403 停止写入。已有 Job 先检查队列并备份 `config.xml`，再以 `Content-Type: application/xml; charset=utf-8` 原地更新并回读，保留构建历史。下游禁用并发，禁止单仓 WebHook 和直接触发器。
- 仅接受来自 `<JENKINS_FOLDER>/<ROUTER_JOB>` 的唯一合法上游 cause，校验六个 `GITEE_*` 字符串参数。下游使用受控的仓库、服务、镜像和凭据映射。见[Job 模板和校验规则](references/job-construction.md)。
- 下游就绪后再原地更新路由白名单。只处理 `refs/heads/main` 的非删除 Push，保持路由并发、`skipLastCommitHasBeenBuild=false` 和 `wait: false`。保留企业 WebHook、触发器和 secret，禁止删除路由 Job。详见[事件与路由](references/webhook-routing.md)。

## 4. 执行同一 Job 的四个阶段

| 阶段 | 必须核对的结果 |
|---|---|
| Checkout | 远端 main 头与事件 SHA 相同，精确检出并用 `git archive` 归档该提交整仓，外层 tar 只有 `<service>.tar`。 |
| State | 读取已部署版本或 `NONE`。相同则 unchanged。已部署版本必须是候选祖先，否则拒绝旧版本。 |
| Build | `build <service> <buildNumber> <revision> <common>`，其中 `common == revision`。通过 `docker build --network none` 构建，唯一构建参数为 `REVISION`。校验不可变 tag 和 Nexus `docker-hosted` 返回的完整 digest。 |
| Release | `release <service> <tag> <base_revision或NONE>`，以 State 读数做 CAS，预检配置并按 digest 拉取，单服务重建。健康检查通过且实际镜像 ID 匹配后写状态。 |

构建和发布通过 digest 交接。失败按[单服务发布与验收](references/deploy-and-acceptance.md)处理。退出码为 `0` 成功、`10` 未变、`20` 已恢复或首发清理、`21` 回滚失败、`22` 拒绝旧版本、`23` 配置或镜像无效。仅 0 和 10 为正常结果。未变时跳过通知，其余通过受限 `notify` 入口发飞书，通知失败单列告警。最终清理 Jenkins 工作区。

## 5. 验收并汇报

用获准的真实 main Push 核对投递、路由和下游编号、实际 SHA、Nexus tag 与 digest、容器健康、镜像 ID、未受影响的其他服务及通知。HTTP 服务按契约检查响应并短暂重试，启用 Nacos 的服务核对命名空间、分组和健康实例。分别说明平台发布结果、业务验收和未验项。重复、乱序、首次失败和回滚演练仅在隔离环境执行。
