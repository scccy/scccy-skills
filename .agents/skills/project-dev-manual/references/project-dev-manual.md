# amila 通用镜像构建与发布手册

> 本手册定义 `amila` 平台的目标规范。前端站点、后端微服务和其他应用都遵循 **仓库根 Dockerfile → Nexus 不可变镜像 → Jenkins 与发布主机拉取镜像并发布**。文中的目录和命令适用于完成切换后的平台。部署状态以现场核验为准。

## 1. 核心原则

- **语言无关**：平台脚本不认识 Maven/Python/Rust/Vite，只认 `Dockerfile` 和镜像 digest。语言编译、依赖安装、打包都封装在仓库 `Dockerfile`（可多阶段）或预构建的基础镜像里。
- **构建与发布解耦**：构建产出 = Nexus `docker-hosted` 中的不可变镜像（以 `@sha256:<64hex>` 固定）；发布只消费服务名、镜像 digest 与该服务的 `compose.yaml`，从 Nexus 拉镜像并单服务替换。
- **不可变 + 可回滚**：每次构建使用不可变 tag（`<service>-<buildNumber>-<sha12>-<UTC14>`），发布记录 digest；健康检查失败自动回滚到旧镜像。
- **最小权限**：Jenkins 仅通过发布主机的受限 SSH forced-command（`build`/`release`/`state`/`notify`）操作；构建隔离；凭据不落盘、不进 argv/日志。
- **安全默认**：根 `Dockerfile` + `.dockerignore` 强制存在（缺失/软链 fail-closed）；构建容器无 docker/socket；`docker build --network none` 离线构建；基础镜像从 Nexus `docker-group` 按 digest 固定；禁止 `latest`。

## 2. 通用发布链路

```
Gitee push main
  └─ 企业 Webhook
      └─ <ROUTER_JOB>（校验 PUSH / refs/heads/main / after 40位hex / ns=<GITEE_NAMESPACE> / 路由表）
          └─ 带 6 个 GITEE_* 参数触发下游 Job（wait:false）
              └─ <service> Job
                  ├─ Checkout：校验唯一上游 cause / 6 参数 / 仓库 / 分支 / SHA；stale 拒绝 exit 22；git archive 整仓
                  ├─ State：查发布主机已部署 revision（CAS + 祖先校验）
                  ├─ Build（Dockerfile → Nexus）：发布主机 build.sh 安全解包 → docker build --network none → push Nexus 不可变 tag → 记录 digest
                  └─ Release（Nexus → 发布主机）：release.sh 校验 digest → compose 拉镜像单服务重建 → healthcheck → 失败自动回滚 → 飞书通知
```

> 当前由一个 Jenkins Job 顺序执行 Build stage 和 Release stage，两者通过 Nexus 镜像 digest 交接；构建阶段本身也可以替换为仓库侧 CI（只要产出同样的 Nexus digest）。

## 3. 仓库契约（任意语言）

仓库根必须具备：

| 文件 | 要求 |
|---|---|
| `Dockerfile` | 镜像唯一真相源；构建可运行服务；必须定义 `HEALTHCHECK`；接受并可使用 `ARG REVISION`；基础镜像按 Nexus digest 固定；构建过程可离线完成 |
| `.dockerignore` | 排除 `.git`、密钥与无关大文件 |
| 其余源码 | 任意语言/框架；`git archive` 整仓（自动排除 `.git`）作为构建上下文 |

约定：

- 只发布 `main` 分支的 Push；`master` 不触发，默认分支应设为 `main`。
- 依赖需要联网下载的语言（npm/pip/cargo 等）：必须 vendor 进仓库，或预先构建并固定一个含依赖的 builder/base 镜像（digest）——平台构建阶段是 `--network none`。
- 服务容器健康检查（HTTP/进程/自定义脚本）写在 `compose.yaml` 的 `healthcheck` 中；平台只检查 Docker `State.Health.Status == healthy`，不假设容器里有 busybox 或固定 8080 端口。
- 不在仓库提交密钥；`.env` 由发布脚本维护（0600），不入库。

## 4. 平台目录与契约（发布主机）

统一根目录为 `/opt/docker/amila/`（700，root）。

```
/opt/docker/amila/
├── services.conf         # 服务注册表（600）：service|compose_dir|compose_service|image_name
├── dispatch.sh           # 校验 SSH 命令权限和服务注册信息，拒绝未注册的服务
├── build.sh              # 通用构建：解包 → docker build --network none → push Nexus → meta/env
├── unpack.py             # 安全解包 + 校验根 Dockerfile/.dockerignore + 输入指纹
├── release.sh            # 通用发布/state/notify：CAS、拉 digest、compose 单服务重建、健康检查、回滚
├── notify.py             # 飞书通知（notify <target> <status> <number> <sha>）
├── state/ releases/ inputs/ backups/
└── <service>/            # 每服务目录：compose.yaml + .env（0600）
```

`services.conf` 每行 4 列，`|` 分隔：

```
service|compose_dir|compose_service|image_name
```

- `service`：CI/状态/tag/镜像环境变量前缀（`-` 转 `_` 大写 + `_IMAGE`）
- `compose_dir`：`/opt/docker/amila/<compose_dir>/` 下的 `compose.yaml` 与 `.env`
- `compose_service`：compose 内的服务名（同时用于 `--wait`、`ps`、`rm`）
- `image_name`：Nexus `docker-hosted` 仓库名；镜像地址为 `<NEXUS_REGISTRY>/docker-hosted/<image_name>@sha256:<digest>`

`compose.yaml` 要求：`name: <service>`；单服务；`image: ${<ENV_KEY>:?required}`；`restart: unless-stopped`；端口绑定宿主回环；`networks` 按需；必须有 `healthcheck`；日志轮转；建议 `cap_drop: [ALL]`、`security_opt: [no-new-privileges:true]`。

## 5. 构建契约（build.sh）

- 命令：`build <service> <buildNumber> <40hex revision> <40hex common>`（common 目前等于 revision），严格正则校验。
- 解包：`unpack.py` 只接受 stdin tar bundle 里唯一 `<service>.tar`；拒绝绝对路径/`..`/软链/设备/超限；排除 `.git`、`.codegraph`、`.workspaces`；要求根 `Dockerfile`、`.dockerignore` 存在；输出输入指纹（文件路径+内容 + `services.conf`/`build.sh`/`unpack.py` 哈希）。
- 构建：per-service flock；`chmod -R u+rwX,go+rX`；`docker build --network none --build-arg REVISION=<sha> -f <src>/Dockerfile -t <NEXUS_REGISTRY>/docker-hosted/<image_name>:<tag> <src>`。**不传语言参数、不传基础镜像参数、不区分 static/Maven/其他**（基础镜像由仓库 Dockerfile 决定）。
- 推送：`docker push`，必须解析出 `digest: sha256:...`；写 `releases/<tag>.env`（1 行 `${ENV_KEY}=...@sha256:...`）与 `releases/<tag>.meta`（6 行：REPO=<GITEE_NAMESPACE>/<image_name>、TARGET=<service>、ENVIRONMENT=dev、REVISION、COMMON、IMAGE）；stdout 输出该环境变量行与 `RELEASE=<tag>`。
- 输入指纹命中且 `.env` 仍包含旧镜像行时可复用（exit 10 unchanged 路径）。

## 6. 发布契约（release.sh / dispatch.sh / notify.py）

- `state <service>`：校验 state 文件（6 行 meta + digest 格式）后打印已部署 `REVISION` 或 `NONE`。
- `release <service> <tag> <base_revision|NONE>`：
  1. 校验注册表、tag 格式、`<compose_dir>/compose.yaml`、候选 `releases/<tag>.env` 与 `.meta`、`.env` 权限（0600/1 行/合法镜像）。
  2. CAS：`state/<service>.env` 的 REVISION 必须等于 `base_revision`（首次为 NONE），否则 `STALE_RELEASE` exit 22。
  3. 候选镜像已在 `.env` 且 healthy → 写 state，`Unchanged` exit 10。
  4. 否则写 `<compose_dir>/.next`（替换/追加该镜像变量行）→ `docker compose ... config -q` → `pull <compose_service>` → 备份旧 `.env` 到 `previous-<service>.env` → 覆盖 `.env` → `docker compose up -d --no-deps --force-recreate --no-build --pull never --wait --wait-timeout 120 <compose_service>` + `healthy`。
  5. `healthy` 定义：容器存在、`Health.Status == healthy`、运行中 Image ID 等于该 digest 对应的本地镜像 ID。
  6. 失败回滚：非首次发布恢复 `previous-<service>.env` 并 activate（成功 exit 20，失败 exit 21）；首次发布失败清理临时 `.env` 并 exit 20。
  7. 成功写 `state/<service>.env`（0600），打印 `Healthy: <tag>`，exit 0。
  - 退出码：`0 healthy / 10 unchanged / 20 restored / 21 rollback_failed / 22 stale_rejected / 23 env_or_image_invalid`。
- `dispatch.sh` 是受限 SSH 入口。先备份发布主机的 `/root/.ssh/authorized_keys`，将 Jenkins 构建和发布密钥的强制命令分别设为 `/opt/docker/amila/dispatch.sh build` 和 `/opt/docker/amila/dispatch.sh release`。校验命令权限、参数和 `services.conf` 注册信息后，只允许调用同目录的通用脚本。未注册的服务返回 `INVALID_SERVICE` 并以非零状态退出，禁止转发到其他入口。
- `notify.py`：`notify <target> <status> <number> <sha>`，使用 `notify.chat`/`notify.env` 发飞书；Jenkins post 的 warnError 中调用，通知失败不影响构建结果。

## 7. Jenkins Job 规范

- 每个服务一个下游 Job（folder `<JENKINS_FOLDER>`），由 `<ROUTER_JOB>` 上游触发；下游 Job 不配置 Gitee Webhook 触发器。
- 必选：`CpsFlowDefinition` + `sandbox=true`；options：`disableConcurrentBuilds`、`skipDefaultCheckout(true)`、`quietPeriod(0)`、`disableRestartFromStage`、timeout、buildDiscarder(25)、timestamps；6 个 `GITEE_*` String 参数；无密钥。
- 流程：唯一 cause 为 `BuildUpstreamCause`/`UpstreamCause` 且 `upstreamProject == '<JENKINS_FOLDER>/<ROUTER_JOB>'` → 校验 PUSH/main/pushDeleted=false/ns=<GITEE_NAMESPACE>/repo/ssh URL/40hex → `ls-remote refs/heads/main == giteeAfter` 否则 STALE exit22 → clone main + checkout detach `giteeAfter` → `git archive` 整仓为 `.ci-input/<TARGET>.tar` → `state` 检查 CAS/祖先（`STALE_REVISION` exit22；相同则 `OUTCOME=unchanged`）→ `build`（<BUILD_CREDENTIAL_ID>）→ 校验 tag 正则与 `${ENV_KEY}=<NEXUS_REGISTRY>/docker-hosted/<image_name>@sha256:<64hex>` → `release`（<RELEASE_CREDENTIAL_ID>，rc 映射 0/10/20/21/22/23）→ post warnError notify（unchanged 跳过）→ cleanup `deleteDir`。
- 新服务模板化参数：`TARGET`（service 名）、`REPOSITORY`（Gitee 仓库名/human_name）、`REPO_PATH`（Gitee 路径名）、SSH URL、镜像环境变量名与 Nexus 仓库名。
- 创建：先 GET 确认 404，再用 `POST /job/<JENKINS_FOLDER>/createItem?name=<service>`（XML）；更新已有 config：`POST .../config.xml`，**必须带 `Content-Type: application/xml; charset=utf-8`**（否则中文注释会触发 `SAXParseException: invalid XML character`）。Jenkins API 凭据经 `curl -K -` stdin 传入，URL 需引号或 `curl -g`。
- 路由 Job（禁止删除）：只能备份 `config.xml` 后原地 POST 更新；新增仓库路由 key 用 **Gitee webhook payload 的仓库名**（`human_name`/`name`，如 `sample_site_homepage`，不是路径 `samplesitehomepage`），value 为下游 Job 名；保留 `secretToken`、main 分支过滤；不添加 `disableConcurrentBuilds`。

## 8. 新服务接入步骤（任意语言）

1. 仓库根加入 `Dockerfile` + `.dockerignore`（HEALTHCHECK 写在 Dockerfile 内；基础镜像 digest 固定；离线可构建；如需依赖先 vendor 或用 builder 镜像）。
2. 推送/确认分支 `main` 并设为 Gitee 默认分支。
3. 在发布主机创建 `/opt/docker/amila/<compose_dir>/compose.yaml`。已有运行镜像时，按实际 digest 初始化单行 `.env`（0600）。首次发布无历史镜像时按首发流程校验，禁止填入占位镜像。
4. 在 `services.conf` 增加一行 `service|compose_dir|compose_service|image_name`。
5. 核对目标仓库的 Gitee 只读部署密钥。若公钥已存在于账户下但尚未对该仓库启用，使用 `PUT /repos/<GITEE_NAMESPACE>/<repo>/keys/enable/<id>` 启用对应的密钥。
6. 按模板生成 Jenkins 下游 Job；备份后更新路由白名单。
7. 真实 Push main 验收：路由构建成功 → 下游构建成功（cause 正确）→ Nexus 新 tag/digest → 发布主机容器被替换且 healthy → 探针/端口正常 → 飞书通知；验证重复事件 unchanged(exit10)、覆盖旧版本 stale(exit22)。
8. 手册与 `MEMORY.md` 更新记录（不写密钥）。

## 9. 回滚与故障处理

- 发布健康检查失败：`release.sh` 自动回滚上一版镜像并返回 exit20（或 21 表示回滚失败）；Jenkins 构建失败但容器保持可用。
- 手动回滚到历史版本：在发布主机确认 `releases/<old-tag>.env` 与 `.meta` 存在，且当前 `state/<service>.env` 的 REVISION 为当前版本；用 `base_revision=当前 state revision` 执行 `release <service> <old-tag> <current_revision>`（经受限入口或 root 本地 `SSH_ORIGINAL_COMMAND=... dispatch.sh release`），等待返回 0/10。
- 常见错误：`STALE_EVENT`（推送不是最新）、`STALE_REVISION`（已部署版本不是当前提交祖先/重复发布）、`INVALID_SERVICE`（未注册）、`INVALID_IMAGE`/`INVALID_CANDIDATE`、`IMAGE_PULL_FAILED`（Nexus 不可达或 digest 不存在）、`COMPOSE_CONFIG_INVALID`、`INVALID_SERVICE_ENV`。

## 10. 前后端接入示例

### Java 后端服务

- 以 `amila-auth` 为例，根 `Dockerfile` 在按 digest 固定的构建镜像中离线执行 `mvn -B -ntp -o verify`，将可执行 JAR 复制到运行镜像。公共模块、依赖及插件由构建镜像提供。
- 服务目录示例为 `/opt/docker/amila/amila-auth/`，`.env` 只记录 `AMILA_AUTH_IMAGE` 对应的镜像 digest。业务配置按服务隔离注入，健康检查验证应用就绪。

### 静态站点 sample-site

- 仓库：`<GITEE_NAMESPACE>/samplesitehomepage`（网页名 `sample_site_homepage`，路径 `samplesitehomepage`，默认分支 `main`）；根 `Dockerfile` 基于 Nexus busybox digest，`httpd.conf` + 站点复制到 `/srv/sample-site/`，8080 端口，健康检查 `/sample-site/`。
- 服务：`/opt/docker/amila/sample-site/{compose.yaml,.env}`；映射 `127.0.0.1:18080:8080`；容器名 `sample-site`；`.env` 键 `SAMPLE_SITE_IMAGE`。
- Jenkins 下游 Job：`<JENKINS_URL>/job/<JENKINS_FOLDER>/job/sample-site/`；路由 Job `<ROUTER_JOB>` 中 key `sample_site_homepage -> sample-site`。
- 切换后可在发布主机通过 `SSH_ORIGINAL_COMMAND='state sample-site' /opt/docker/amila/dispatch.sh release` 查询版本，并核对容器健康状态、HTTP 响应和 Jenkins 构建历史。
- 发布脚本负责维护 `.env` 和 `state/`，禁止手动改写镜像引用。
