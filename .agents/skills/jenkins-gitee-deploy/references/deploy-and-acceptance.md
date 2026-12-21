# 发布主机通用构建、发布与验收

## 1. 注册一个服务

平台目录 `/opt/docker/amila/` 属于 root，权限 0700。`services.conf` 权限 0600。每个目标恰好匹配一条记录，四列依次为 `service|compose_dir|compose_service|image_name`。以下为命名示例，执行前与现场核对。

```text
amila-auth|amila-auth|amila-auth|amila-auth
sample-site|sample-site|sample-site|sample-site
```

- `service` 对应 Job 的 TARGET、标签及状态。名称转大写、连字符改下划线并追加 `_IMAGE` 得到镜像变量名，如 `AMILA_AUTH_IMAGE`。
- `compose_dir` 指定根目录下的单服务目录，`compose_service` 用于 Compose 的 pull、up、ps 和 rm。`image_name` 指定 Nexus 仓库名。拒绝越界路径、重复映射、变量名冲突及未登记服务。
- `compose.yaml` 设置 `name: <service>`，只定义注册的服务。用实际变量名，例如 `image: ${AMILA_AUTH_IMAGE:?required}`。设置 `restart: unless-stopped`、服务专用 `healthcheck`、日志轮转和所需网络。宿主端口默认仅绑回环，核实没有冲突。按服务能力启用 `cap_drop: [ALL]` 和 `no-new-privileges:true`。
- 发布脚本维护 `<compose_dir>/.env`，要求普通文件、0600、单行 `<ENV_KEY>=<NEXUS_REGISTRY>/docker-hosted/<image_name>@sha256:<64hex>`。已有镜像先核验实际 digest。首次无镜像也无容器和状态时允许缺少文件。发现容器、状态和文件互相矛盾时停止，不能推断为首发。
- 业务配置独立保管，按服务允许的键最小化注入。必填项、类型、端口和身份先校验，可选空串不得意外覆盖默认值。禁止输出完整 env 或展开后的 Compose 配置。运行配置变化按独立授权流程记录版本，禁止空提交或重投同一 SHA 强行重建。
- 修改 SSH 强制命令前先受控备份 `authorized_keys`。构建密钥只进入 `/opt/docker/amila/dispatch.sh build`，发布密钥进入 `/opt/docker/amila/dispatch.sh release`，仅允许 release、state、notify。入口核对命令、参数、权限、目标和注册表，未注册返回 `INVALID_SERVICE` 并非零退出，禁止回退到其他入口。

## 2. 从整仓归档生成候选镜像

1. 用 `state <service>` 读取已部署的 40 位 revision 或 `NONE`，先做祖先校验。非法状态、SSH 失败和空响应都不能按 NONE 处理。
2. 使用构建凭据发送 `build <service> <buildNumber> <40hex revision> <40hex common>`。当前两个 SHA 相同。标准输入为仅含 `<service>.tar` 的外层 tar。内层是精确提交的整仓归档，见 [Checkout 模板](job-construction.md)。
3. `unpack.py` 拒绝额外包、绝对路径、路径穿越、链接、设备和超限文件。排除 `.git`、`.codegraph`、`.workspaces`。根 `Dockerfile`、`.dockerignore` 缺失或为软链即失败。输入指纹涵盖路径、内容及 `services.conf`、`build.sh`、`unpack.py` 的哈希。
4. `build.sh` 按服务加锁。禁止向构建容器暴露宿主 Docker 命令、socket 或凭据。基础镜像由 Dockerfile 固定到 `docker-group` digest，预先核实目标架构及可拉取性。离线依赖由仓库或预构建镜像提供。Java 项目可由 Dockerfile 使用预装公共模块的构建镜像执行 `mvn -B -ntp -o verify`，静态站点可直接复制文件。平台统一执行以下构建形式。

```bash
docker build --network none --build-arg "REVISION=$revision" \
  -f "$src/Dockerfile" -t "${NEXUS_REGISTRY:?}/docker-hosted/$image_name:$tag" "$src"
```

5. tag 固定为 `<service>-<buildNumber>-<sha12>-<UTC14>`，禁止覆盖或使用 `latest`。从 push 结果取得 digest。校验 stdout 中唯一的镜像变量行和 `RELEASE=<tag>`，不可用 shell 执行返回内容。拒绝域名、仓库名、服务、构建号、SHA 前缀或 digest 不符的结果。
6. `releases/<tag>.env` 保存单行镜像引用，`releases/<tag>.meta` 含六行 `REPO=<GITEE_NAMESPACE>/<image_name>`、`TARGET`、`ENVIRONMENT=dev`、`REVISION`、`COMMON`、`IMAGE`。指纹命中且在用镜像行匹配时可返回 10。记录复用证据，单独核对实际健康和运行镜像，不能只凭指纹宣告健康。

## 3. 只替换一个服务

`release <service> <tag> <base_revision|NONE>` 使用 State 阶段的原始读数。不能在遇到冲突后自动重取基线强行发布。

1. 校验注册表、tag、候选两份文件、Compose 和当前镜像文件。比较当前 `state/<service>.env` 的 REVISION 与基线（CAS）。不一致返回 22，不动容器。
2. 候选镜像已生效且健康时更新相应状态并返回 10。否则写候选 `.next`，用它执行 `docker compose ... config -q` 和 `pull <compose_service>`。确认目标 digest 的本地镜像 ID 后再切换。
3. 更新发布先将原镜像文件备份为 `previous-<service>.env`（0600），再用候选替换 `.env`。按注册目录和项目执行下列单服务命令，避免整栈 down、删除数据卷或清理其他镜像。

```bash
docker compose --project-directory "$dir" -f "$dir/compose.yaml" --env-file "$dir/.env" \
  up -d --no-deps --force-recreate --no-build --pull never --wait --wait-timeout 120 "$compose_service"
```

4. 核对容器存在、Docker `State.Health.Status == healthy` 且运行 Image ID 与目标 digest 对应的本地镜像 ID 相同。服务可定义 HTTP、进程或自定义检查。平台不假设容器安装特定工具，也不写死端口。通过后写 `state/<service>.env`（0600，六行元数据）并返回 0。
5. 更新失败则恢复原镜像文件、重新激活并复验。首次失败只清理本次创建的容器、临时镜像文件和候选覆盖，不拉占位镜像，不写成功状态。若清理或恢复未完成，保留现场，停止重复发布。

| 返回码 | 结论 | Jenkins 处理 |
|---|---|---|
| 0 | healthy | 记录部署版本及健康证据 |
| 10 | unchanged | 不重复 pull/up，不通知 |
| 20 | restored | 记录已恢复或首发清理，本次仍失败 |
| 21 | rollback_failed | 保留证据，停止重试并报告 |
| 22 | stale_rejected | 核对事件顺序、祖先关系和 CAS |
| 23 | env_or_image_invalid | 检查配置、镜像及权限，修正后再发布 |

其他非零码、超时和无法解析的响应均按失败处理。手动回滚先确认授权、历史 tag 的 env 与 meta、当前 state，再执行 `release <service> <old-tag> <current_revision>` 并复验。镜像回滚不恢复数据库，涉及不可逆迁移时单列数据恢复方案。

## 4. 区分平台验收与业务验收

- 记录真实 Push 的投递 ID、时间、路由与下游队列号、构建号、cause、checkout SHA、tag、digest、部署前后容器 ID、镜像 ID、端口和通知结果。核对旧容器已替换，无关容器 ID 与启动时间未变。
- HTTP 服务按各自契约做有限重试。静态站点可验指定页面，Java 后端可验健康端点 HTTP 200 与顶层 `status=UP`。启用 Nacos 时查目标命名空间、分组与健康实例。补业务断言，未通过时报告并按已授权的回滚方案处理。业务验收未完成时不能只报 healthy。
- 仅在隔离环境用合成数据验证未注册服务、错误凭据、非 main、删除事件、重复与乱序、无效配置、镜像不符、健康失败回滚、首发清理和回滚失败。各项记录实际结果及跳过原因，禁止向共享服务注入故障。
