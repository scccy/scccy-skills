# Jenkins 下游 Job 和路由模板

先读回现有 Job 和路由白名单。以下为受控模板片段。替换尖括号中的字段，按现场受限 SSH 入口接线并在隔离 Job 验证后方可启用。不要把缺少实现的片段直接作为可发布 Job。

## 1. 固定映射

下游固定一个仓库和服务。将下列值写入受审阅的 Job 配置，禁止从事件动态选择主机、路径、凭据或命令。

| 字段 | 来源 |
|---|---|
| `REPOSITORY` | WebHook 中的仓库名 `human_name` / `name`，用于路由和参数比较 |
| `REPO_PATH`、`EXPECTED_REPO_URL` | 真实路径及固定的 `git@gitee.com:<GITEE_NAMESPACE>/<REPO_PATH>.git` |
| `TARGET` | 注册表 service 列 |
| `ENV_KEY`、`IMAGE_NAME` | 从 service 生成的镜像变量名、注册表 image_name 列 |
| SSH 凭据 | Gitee 只读密钥、发布主机构建和发布密钥分别管理。后两者示例为 `<BUILD_CREDENTIAL_ID>` 与 `<RELEASE_CREDENTIAL_ID>` |

例如事件名 `sample_site_homepage` 映射到 Job `sample-site`，克隆路径为 `samplesitehomepage`。命名空间已单独校验，沿用现有路由表的结构。

## 2. 声明式 Pipeline 片段

下游 Job 在受控执行节点运行，使用 `CpsFlowDefinition` 和 `sandbox=true`。以下 options 和六项 String 参数置于 pipeline 内。XML 与 Groovy 两处定义保持一致。

```groovy
  options {
    disableConcurrentBuilds()
    skipDefaultCheckout(true)
    quietPeriod(0)
    disableRestartFromStage()
    timeout(time: 40, unit: 'MINUTES')
    buildDiscarder(logRotator(numToKeepStr: '25'))
    timestamps()
  }
  parameters {
    string(name: 'GITEE_ACTION_TYPE', defaultValue: '', description: 'router pass-through')
    string(name: 'GITEE_REF', defaultValue: '', description: 'router pass-through')
    string(name: 'GITEE_AFTER', defaultValue: '', description: 'router pass-through')
    string(name: 'GITEE_TARGET_NAMESPACE', defaultValue: '', description: 'router pass-through')
    string(name: 'GITEE_TARGET_REPO_NAME', defaultValue: '', description: 'router pass-through')
    string(name: 'GITEE_PUSH_DELETED', defaultValue: '', description: 'router pass-through')
  }
```

### Checkout

在任何拉码、凭据使用和远程操作前执行以下 `script` 校验。两种合法 cause 类名任选其一，整次构建只能有一个 cause。

```groovy
def causes = currentBuild.getBuildCauses()
def allowed = ['hudson.model.Cause$UpstreamCause',
               'org.jenkinsci.plugins.workflow.support.steps.build.BuildUpstreamCause']
if (causes.size() != 1 || !allowed.contains(causes[0]._class) ||
    causes[0].upstreamProject != '<JENKINS_FOLDER>/<ROUTER_JOB>') {
    error('Unexpected upstream')
}
if (params.GITEE_ACTION_TYPE != 'PUSH' ||
    params.GITEE_REF != 'refs/heads/main' ||
    params.GITEE_PUSH_DELETED != 'false' ||
    params.GITEE_TARGET_NAMESPACE != '<GITEE_NAMESPACE>' ||
    params.GITEE_TARGET_REPO_NAME != env.REPOSITORY ||
    !(params.GITEE_AFTER ==~ /[0-9a-f]{40}/) ||
    (params.GITEE_AFTER ==~ /0{40}/) ||
    env.EXPECTED_REPO_URL != ('git@gitee.com:<GITEE_NAMESPACE>/' + env.REPO_PATH + '.git')) {
    error('Invalid router parameters')
}
```

先清理本次专用 Jenkins 工作区，再在 Gitee 只读 `sshagent` 范围内执行。以下 Bash 使用已验证的参数。归档目录与检出目录分开。若在 Jenkins 用 `sh(returnStatus: true, ...)` 取码，要显式处理 22 和其他非零值。

```bash
set -euo pipefail
export GIT_SSH_COMMAND='ssh -o BatchMode=yes -o StrictHostKeyChecking=yes'
remote=$(git ls-remote --exit-code "$EXPECTED_REPO_URL" refs/heads/main)
[[ "${remote%%[[:space:]]*}" == "$GITEE_AFTER" ]] || exit 22
git -c core.hooksPath=/dev/null clone --no-tags --single-branch --branch main --no-checkout "$EXPECTED_REPO_URL" src
[[ "$(git -C src rev-parse refs/remotes/origin/main)" == "$GITEE_AFTER" ]] || exit 22
git -C src -c core.hooksPath=/dev/null checkout --detach --quiet "$GITEE_AFTER"
[[ "$(git -C src rev-parse HEAD)" == "$GITEE_AFTER" ]] || exit 22
mkdir -m 700 .ci-input
git -C src archive --format=tar "$GITEE_AFTER" > ".ci-input/$TARGET.tar"
tar -C .ci-input -cf bundle.tar "$TARGET.tar"
```

归档包含整仓受跟踪源码。不得额外打包父仓、工作区缓存或凭据。先核对受跟踪文件无敏感内容，`.dockerignore` 无法阻止敏感文件进入 Git 归档。

### State

通过发布密钥读取 `state <service>`。只接受 `NONE` 或已验证的非零 40 位 SHA。以下 Bash 假定已将结果放入 `BASE_REVISION`，应由 Jenkins 跨阶段保留首次读数。

```bash
set -euo pipefail
if [[ "$BASE_REVISION" != NONE ]]; then
  [[ "$BASE_REVISION" =~ ^[0-9a-f]{40}$ && ! "$BASE_REVISION" =~ ^0{40}$ ]] || exit 23
  [[ "$BASE_REVISION" != "$GITEE_AFTER" ]] || exit 10
  git -C src merge-base --is-ancestor "$BASE_REVISION" "$GITEE_AFTER" || exit 22
fi
```

若返回 10，设置 `OUTCOME=unchanged` 并跳过 Build、Release 及通知。若读取失败，禁止当成首次发布。

### Build

- 仅使用构建凭据，SSH 设置 `BatchMode=yes` 和 `StrictHostKeyChecking=yes`。向受限 `build <TARGET> <BUILD_NUMBER> <GITEE_AFTER> <GITEE_AFTER>` 的 stdin 发送 `bundle.tar`。服务名取注册表固定值，构建号须为十进制正整数。
- 平台执行 `docker build --network none`，只传 `--build-arg REVISION=<sha>`。仓库 Dockerfile 决定基础镜像、工具链和打包方式。
- 单独处理 10，跳过发布和通知。成功时严格解析两行响应。镜像行必须匹配固定 `<ENV_KEY>=<NEXUS_REGISTRY>/docker-hosted/<IMAGE_NAME>@sha256:<64hex>`，标签行必须匹配 `RELEASE=<TARGET>-<BUILD_NUMBER>-<sha12>-<UTC14>`。固定文本逐字比较，拒绝多行、未知键、错仓、错 SHA 和非法时间。禁止 eval 或 source。
- Build 与 Release 之间仅传递通过校验的候选标识和元数据，禁止通过 Jenkins 工作区传递构建凭据或业务配置。

### Release 与 post

- 使用发布凭据调用 `release <TARGET> <tag> <BASE_REVISION>`。通过 `returnStatus` 捕获退出码，按[发布返回码](deploy-and-acceptance.md)处理 0、10、20、21、22、23，其他情况按失败处理。不得拿新的状态值覆盖 CAS 基线重试。
- `post` 中对已校验可信事件且结果非 unchanged 的构建，经发布凭据执行 `notify <target> <status> <number> <sha>`，仅传受限入口认可的状态值。通知用 `warnError` 包裹并单独记录，不掩盖原结果。无效来源不能进入通知 SSH 步骤。`cleanup { deleteDir() }` 仅清理该次专用工作区。
- 拒绝人工直触。若沙箱无法获得必需 cause 字段，停止并由管理员核实可用的只读接口，禁止关闭脚本安全。

## 3. XML 模板

创建和原地更新都使用 `Content-Type: application/xml; charset=utf-8`。按[凭据与 API 指南](credentials-and-api.md)区分两种操作。下游无 Gitee 直接触发器。以下模板默认禁用，填入完整受审阅脚本后再按接入流程启用。

```xml
<flow-definition plugin="workflow-job">
  <description>Automated release job for one approved repository/service</description>
  <keepDependencies>false</keepDependencies>
  <properties>
    <hudson.model.ParametersDefinitionProperty>
      <parameterDefinitions>
        <hudson.model.StringParameterDefinition>
          <name>GITEE_ACTION_TYPE</name>
          <description>router pass-through</description>
          <defaultValue></defaultValue>
          <trim>false</trim>
        </hudson.model.StringParameterDefinition>
        <hudson.model.StringParameterDefinition>
          <name>GITEE_REF</name>
          <description>router pass-through</description>
          <defaultValue></defaultValue>
          <trim>false</trim>
        </hudson.model.StringParameterDefinition>
        <hudson.model.StringParameterDefinition>
          <name>GITEE_AFTER</name>
          <description>router pass-through</description>
          <defaultValue></defaultValue>
          <trim>false</trim>
        </hudson.model.StringParameterDefinition>
        <hudson.model.StringParameterDefinition>
          <name>GITEE_TARGET_NAMESPACE</name>
          <description>router pass-through</description>
          <defaultValue></defaultValue>
          <trim>false</trim>
        </hudson.model.StringParameterDefinition>
        <hudson.model.StringParameterDefinition>
          <name>GITEE_TARGET_REPO_NAME</name>
          <description>router pass-through</description>
          <defaultValue></defaultValue>
          <trim>false</trim>
        </hudson.model.StringParameterDefinition>
        <hudson.model.StringParameterDefinition>
          <name>GITEE_PUSH_DELETED</name>
          <description>router pass-through</description>
          <defaultValue></defaultValue>
          <trim>false</trim>
        </hudson.model.StringParameterDefinition>
      </parameterDefinitions>
    </hudson.model.ParametersDefinitionProperty>
  </properties>
  <definition class="org.jenkinsci.plugins.workflow.cps.CpsFlowDefinition" plugin="workflow-cps">
    <script><![CDATA[
pipeline { /* 替换为受审阅的发布 Pipeline；不得包含密钥 */ }
]]></script>
    <sandbox>true</sandbox>
  </definition>
  <disabled>true</disabled>
</flow-definition>
```

## 4. 路由登记

先确认服务已注册、下游已就绪。在 `<JENKINS_FOLDER>/<ROUTER_JOB>` 中原地添加经核实的仓库名到下游 Job 映射，保留企业 WebHook、secret、并发策略和已有白名单。用 `build job: ...` 传递上述六项字符串，指定 `wait: false`。详见[路由校验与排障](webhook-routing.md)。
