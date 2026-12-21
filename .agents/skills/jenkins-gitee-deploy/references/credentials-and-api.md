# Token、凭据清单与 Jenkins REST 操作

本文约束新仓库接入时所有凭据的归属、使用方式与 Jenkins 管理 API 调用。**任何真实密码、API Token、Webhook secret、私钥都不得写入本文档、Git、Job XML、日志、通知或聊天。**

## 1. 凭据清单与安全红线

| 凭据 | 归属/权限 | 存放与注入 | 红线 |
| --- | --- | --- | --- |
| Jenkins 管理 API Token | 专用最小权限账号；仅需目标 Folder 的 Job 创建/配置/读取/构建等权限，禁止管理员、系统配置、`/scriptText` | 密码管理器或受控环境变量注入，经 `curl -K -` 标准输入访问受信任的 `JENKINS_URL` | Token 不落盘明文、不进命令行 argv/命令历史/Git/日志；安全组收敛管理端口来源，不暴露入站代理端口 |
| Gitee 只读部署 SSH 公钥 | 绑定目标仓库只读部署公钥；Jenkins Folder 凭据域保存对应私钥，Job 只引用凭据 ID | Jenkins Credentials（Folder 级）；`sshagent` 注入 | 只读、不用于管理 Webhook；与个人 SSH 分离；不在日志打印私钥；须在 Jenkins 实际执行环境验证权限 |
| 发布主机构建 SSH 凭据 | 仅允许固定 `build` forced-command 入口 | Jenkins Credentials + `sshagent` | 不给通用 shell；与部署凭据分离；`StrictHostKeyChecking=yes` 固定主机指纹 |
| 发布主机的发布 SSH 凭据 | 仅允许 `release`、`state`、`notify` 等受控入口 | Jenkins Credentials + `sshagent` | 服务/参数白名单由远端入口校验；不给任意命令或 Docker 组 shell；不共享管理员/root 私钥 |
| Nexus 镜像仓凭据 | 只授予目标 `docker-hosted` 推送及部署所需的按 digest 拉取、`docker-group` 基础镜像拉取 | 发布主机/CI 受控凭据库或 `docker login --password-stdin` | 不写进 Dockerfile、构建参数、仓库、命令行参数历史或日志 |
| Gitee Webhook secret | 企业 WebHook 与接收 Job 的 Gitee 触发器共享同一高熵独立 secret | 仅 Gitee 后台与 Jenkins 触发器配置 | 不放 URL/JSON/日志/聊天；与 SSH 部署公钥分开；泄露后立即轮换 |
| 可选通知凭据 | 仅发布主机受限 `notify` 入口使用 | 发布主机本机 `0600` 受限文件，权限最小 | 不进 Job XML/Pipeline；通知失败只告警，不输出 secret |

通用红线：

- 全链路禁止明文落盘：临时目录用 `umask 077`、文件 `0600`、`trap` 清理；不把 Token/私钥写进 `.netrc`、脚本、`/tmp` 长期文件或版本库。
- 禁止 `set -x`、禁止 `echo` 变量、禁止打印完整 `config.xml`/展开后的 Compose 配置/环境文件/请求头；排障输出先脱敏。
- 管理入口占位符为 `<JENKINS_URL>`。限定管理端口的可信来源，不暴露入站代理端口。管理 API 使用已核实的受保护连接，避免将 Token 经公网明文传输。Webhook secret 与管理 Token 分开。
- Gitee 拉码和发布主机构建、发布的 SSH 连接均固定主机指纹并使用 `StrictHostKeyChecking=yes`。
- 凭据按项目/Folder 隔离，权限按用途最小化；普通发布流程不得创建全局 SSH 凭据，也不得调用 Jenkins `/scriptText` 或关闭 CSRF。
- 发现凭据可能泄露时：停止重试、记录范围、轮换凭据/secret、清理受影响 Job/日志并报告负责人。

## 2. Jenkins REST 管理

先确定受信任的管理地址和目标 Folder。以下 Bash 示例适用于有授权的下游 Job 变更。使用专用工作区，外部注入 `JENKINS_USER`、`JENKINS_API_TOKEN`、`JENKINS_URL`、`JENKINS_FOLDER`、`ROUTER_JOB`，以及已审阅的 Job 名与 XML 文件。示例不自动提交变更。不得把未审阅的 WebHook 字段作为命令参数。使用会话认证的环境按现场要求处理 CSRF 和 Cookie，禁止关闭 CSRF。

```bash
set -euo pipefail
set +x
umask 077
: "${JENKINS_URL:?}" "${JENKINS_USER:?}" "${JENKINS_API_TOKEN:?}" "${JOB_NAME:?}"
[[ "$JOB_NAME" =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ && "$JOB_NAME" != "${ROUTER_JOB:?}" ]] || exit 2
[[ "$JENKINS_USER" =~ ^[a-zA-Z0-9@._+-]+$ && "$JENKINS_API_TOKEN" =~ ^[a-zA-Z0-9._~-]+$ ]] || exit 2
J=${JENKINS_URL%/}
[[ "${JENKINS_FOLDER:?}" =~ ^[a-zA-Z0-9_-]+$ && "$ROUTER_JOB" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 2
folder="$J/job/$JENKINS_FOLDER"
job="$folder/job/$JOB_NAME"
W=$(mktemp -d)
trap 'rm -rf -- "$W"' EXIT
jenkins_api() {
  printf 'user = "%s:%s"\n' "$JENKINS_USER" "$JENKINS_API_TOKEN" |
    curl -q -g -sS --max-time 30 -K - "$@"
}
read_jenkins() {
  local code
  code=$(jenkins_api -o "$2" -w '%{http_code}' "$1") || return 1
  [[ "$code" == 200 ]]
}
```

`curl -g` 防止查询字段中的方括号被展开。不要使用 `-u` 传明文凭据，不向外部重定向转发认证。仅在已核验的 Folder 可见、有创建权限且目标确实不存在时处理 404。401、403、重定向、网络错误或结果不明时停止。

## 3. 互斥的新建与更新

在同一受控 Bash 会话使用上述函数。以下操作需要 jq。先读配置，再按人工审阅的意图选择 `create` 或 `update`。候选文件放在私有目录，权限 0600。更新时基于备份做最小修改，保留无关属性、凭据引用与历史，移除本服务的直接 Gitee 触发器。按保留策略在受控位置保存回退副本，不依赖会话退出即删除的临时文件。

```bash
prepare_downstream() {
  local code
  code=$(jenkins_api -o /dev/null -w '%{http_code}' "$job/api/json") || return 1
  case "$code" in
    404)
      [[ "$1" == create ]] || return 1
      read_jenkins "$folder/api/json?tree=fullName" "$W/folder.json" || return 1
      jq -e --arg folder "$JENKINS_FOLDER" '.fullName == $folder' "$W/folder.json" >/dev/null || return 1
      ;;
    200)
      [[ "$1" == update ]] || return 1
      read_jenkins "$job/api/json?tree=inQueue,builds[building]" "$W/activity.json" || return 1
      jq -e '.inQueue == false and (.builds | type == "array" and all(.[]; .building == false))' "$W/activity.json" >/dev/null || return 1
      read_jenkins "$job/config.xml" "$W/before.xml" || return 1
      ;;
    *) return 1 ;;
  esac
}
apply_downstream() {
  local target code
  [[ -f "$W/reviewed.xml" && ! -L "$W/reviewed.xml" ]] || return 1
  case "$1" in
    create)
      prepare_downstream create || return 1
      target="$folder/createItem?name=$JOB_NAME"
      ;;
    update)
      [[ -s "$W/before.xml" ]] || return 1
      cp "$W/before.xml" "$W/review-base.xml" || return 1
      prepare_downstream update || return 1
      cmp -s "$W/review-base.xml" "$W/before.xml" || return 1
      target="$job/config.xml"
      ;;
    *) return 1 ;;
  esac
  code=$(jenkins_api -o /dev/null -w '%{http_code}' \
    -H 'Content-Type: application/xml; charset=utf-8' \
    --data-binary "@$W/reviewed.xml" "$target") || return 1
  [[ "$code" == 2[0-9][0-9] ]] || return 1
  read_jenkins "$job/config.xml" "$W/after.xml"
}
```

- 先调用 `prepare_downstream`，审查并生成 `$W/reviewed.xml` 后，明确执行同一意图的 `apply_downstream`。只在成功时继续。任何失败都重新只读核查当前状态，禁止盲目重试 POST。回读 XML 逐字段核对脚本、六个参数、sandbox、禁用状态和触发器，不打印 XML。
- **路由 Job 单独处理**。保持既有企业触发器、secret、并发策略和历史。确认无在途变更，备份 `config.xml` 后只更新白名单，用相同 UTF-8 Content-Type 原地 POST 再回读。禁止删除或重建路由 Job。仅在有独立退役授权时停用下游并移除对应白名单。

## 4. 追踪编号与权限

- 从企业真实投递追踪路由和下游队列。使用可信 Jenkins 地址查询 `/queue/item/<queue-id>/api/json` 的 `executable.number`，再查询 `/job/<JENKINS_FOLDER>/job/<job>/<number>/api/json?tree=number,result,building,queueId,actions[causes[*]]`。队列清理后用 queueId 关联。禁止以 lastBuild 代替本次验收或在真实下游直接手动触发。
- 目标仓库若已有账户级 Gitee 只读部署公钥但尚未启用，获授权后用 `PUT /repos/<GITEE_NAMESPACE>/<REPO_PATH>/keys/enable/<id>` 启用。仅引用受控的 Folder 级凭据，验证执行节点已固定正确主机指纹。

权限验证必须在 Jenkins 实际执行环境、使用 Job 将引用的凭据 ID 进行，不以个人 SSH 或仅 `ssh -T` 代替：

```groovy
sshagent(credentials: ['<gitee-read-credential-id>']) {
  sh '''#!/bin/bash
set -euo pipefail
export GIT_SSH_COMMAND='ssh -o BatchMode=yes -o StrictHostKeyChecking=yes'
git ls-remote --exit-code "git@gitee.com:<GITEE_NAMESPACE>/<REPO_PATH>.git" "refs/heads/main"
'''
}
```

- 若仓库是 Gitee 私有仓，必须确认该只读公钥已加入**目标仓库**（不是仅加入个人账号或旧仓库）。
- 同时确认 Jenkins Credentials 的权限域覆盖目标 Folder；凭据 ID 只写在 Job 配置中，不在日志打印。
