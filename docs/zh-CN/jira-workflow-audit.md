# Jira 工作流中文审计总览：从 Idea 到 Tasks

这份文档只供人工审阅，不参与安装。英文文件是运行版本。六个 Skill 在 Codex 中均为仅显式调用：输入 `$技能名` 才加载，普通对话不会自动加载。每个阶段只推荐下一步，不替用户调用。六个 Skill 共用一份相同的 Idea 工作区约定：首次进入某阶段就定位或建立同一条目目录，之后每个阶段都从该目录读取上一步已保存的产物，写回本阶段 Markdown、更新顶层 `README.md`，不在聊天里另起一套状态。

| 阶段 | 英文文件 / 对照 Git blob | 输出 |
| --- | --- | --- |
| intake | [SKILL.md](../../.agents/skills/jira-idea-intake/SKILL.md) / `675c47b3b6ee` | 建立或定位工作区，保存 `01-intake/vNNN/idea-context.md`，推荐 clear 或直接 spec |
| clear | [SKILL.md](../../.agents/skills/jira-idea-clear/SKILL.md) / `fb9a90a4529c` | 每轮保存 `02-clear/vNNN/{clarifications.md,idea-context.md}`；还有阻塞就继续 clear |
| align | [SKILL.md](../../.agents/skills/jira-idea-align/SKILL.md) / `407ede1d9260` | 保存 `03-align/vNNN/idea-context.md` 的完整确认结论；有分歧退回 clear，确认后推荐 spec |
| spec | [SKILL.md](../../.agents/skills/jira-idea-spec/SKILL.md) / `a551395b4208` | 自动保存 `04-spec/vNNN/` 四份 UTF-8 草稿并回读；Idea 正文、规格草稿、Story 草稿 |
| create | [SKILL.md](../../.agents/skills/jira-idea-create/SKILL.md) / `e02d6842e604` | 在 `05-publish/bNNN/` 或 `07-task-publish/bNNN/` 保存精确预览和结果；明确确认后才写 Jira、上传附件并回读 |
| story-to-tasks | [SKILL.md](../../.agents/skills/jira-story-to-tasks/SKILL.md) / `e17c82771fb5` | 保存 `06-tasks/<StoryKey 或稳定草稿 ID>/vNNN/tasks.md`：验收切片、覆盖关系和依赖 |

## Idea 工作区（统一约定）

统一规则随每个 Skill 各带一份字节相同的 [`references/workspace.md`](../../.agents/skills/jira-idea-intake/references/workspace.md)，单独安装任一 Skill 也可用；不引入服务、守护进程或额外依赖。

```text
<根目录>/<可读标题-slug>-<idea-id>/          # 一条 Idea 一个稳定目录；中文标题可用
|-- README.md                              # 入口索引（见下）
|-- 01-intake/v001/idea-context.md
|-- 02-clear/v001/clarifications.md        # 每轮澄清，按 vNNN 追加
|-- 02-clear/v001/idea-context.md
|-- 03-align/v001/idea-context.md
|-- 04-spec/v001/idea-context.md
|-- 04-spec/v001/idea.md
|-- 04-spec/v001/spec.md
|-- 04-spec/v001/stories.md
|-- 05-publish/b001/jira-write-preview.md  # Idea/Story/附件发布批次
|-- 05-publish/b001/jira-write-result.md
|-- 06-tasks/<StoryKey 或稳定 Story 草稿 ID>/v001/tasks.md
|-- 07-task-publish/b001/jira-write-preview.md  # 现有 Story 下的 Task 发布批次
`-- 07-task-publish/b001/jira-write-result.md
```

- **根目录顺序**：用户指定位置 → 项目已有且有文档的约定 → 既有安全用户级持久根 `${XDG_DATA_HOME:-$HOME/.local/share}/jira-idea-drafts/`。首次进入任何阶段就建立或定位工作区并记录位置。
- **身份与归并**：目录名由可读标题 slug 加一次性生成的短 `idea-id` 组成；标题变更、草稿绑定 Jira Key 都只更新 `README.md`，不改目录名。支持中文标题、同名但不同需求或不同站点、从无 Key 到有 Key、断点续做、中途进入。只能按明确路径、已记录 `idea-id`、已核实 Jira Key 或用户确认的归属定位；绝不按标题相似或最近修改自动归并。
- **文件按内容命名**：不得把 `jira-idea-spec.md` 或 `jira-idea-create.md` 当作业务文件名。`vNNN` 是阶段修订（`06-tasks` 下按 Story 计），`bNNN` 是发布批次；旧版本和旧批次保留在同一个需求目录，不重建整套目录、不覆盖历史。一批可以跨多个 Story；不同 Story 目录里各自使用 `T01` 不冲突。
- **按实保存**：每轮澄清、未就绪/受阻、预览、实际执行结果如实保存，尚未执行到的阶段不伪造目录或结果；预览未执行就没有 `jira-write-result.md`。业务内容不以聊天代替保存；无写权限或回读失败时如实说明并保留可复制 Markdown。
- **`README.md` 入口**：每次写入后更新相对链接、当前阶段、各阶段版本、已知 Jira 站点和 Key、草稿到工单映射、依赖与外部阻塞、发布批次的模式/预览/结果/批准状态/真实提交范围，以及修订和下游需复核版本。可用于检索的轻量根索引（如 `<根目录>/index.md`）可保存，但只能显式匹配，不能覆盖别的需求。
- **路径安全与并发**：解析并确认目标路径位于所选根目录内，拒绝 `..` 和符号链接逃逸；写新版本前校验目标不存在，通过临时目录原子改名并用工作区局部锁串行更新 `README.md`，不无限等待、不启动定时器。若根目录位于 Git 工作树内，须确认被忽略或排除，草稿绝不暂存或提交；不复制整个会话、凭据、隐私资料或非授权材料。
- **修订与旧批准**：输入实质变化时写新版本目录，并在 `README.md` 标明受影响的下游版本和旧批准需复核（`需复核`）；旧批准不能沿用到已变化的内容或批次，旧版本和旧批准作为历史保留。
- **兼容与迁移**：旧式独立四件套、已有 Markdown、单独 Story 都可作为输入，在归属确认后非破坏性地导入或引用到对应阶段、记录来源；不删除或改写原文件，不伪造从未发生的 intake/clear/align 历史，也不因保存文档而自动进入下一技能或写 Jira。

## 固定产物与文件名

| 阶段 | 产物 | 模板 |
| --- | --- | --- |
| Intake | `01-intake/vNNN/idea-context.md`：同一份可复用上下文 | [共用版式](../../.agents/skills/jira-idea-intake/references/templates/idea-context.md) |
| Clear | `02-clear/vNNN/clarifications.md` 与 `02-clear/vNNN/idea-context.md`：每轮澄清的固定维度、CL 编号、待确认项、出口状态和更新后的上下文 | [澄清记录](../../.agents/skills/jira-idea-clear/references/templates/clarifications.md) · [Context](../../.agents/skills/jira-idea-clear/references/templates/idea-context.md) |
| Align | `03-align/vNNN/idea-context.md`：完整确认结论和「对齐记录」，不另开 Align 文件 | [Context](../../.agents/skills/jira-idea-align/references/templates/idea-context.md) |
| Spec | `04-spec/vNNN/` 下 `idea-context.md`、`idea.md`、`spec.md`、`stories.md`，分别保存为 UTF-8 文件 | [Context](../../.agents/skills/jira-idea-spec/references/templates/idea-context.md) · [Idea](../../.agents/skills/jira-idea-spec/references/templates/idea.md) · [Spec](../../.agents/skills/jira-idea-spec/references/templates/spec.md) · [Story](../../.agents/skills/jira-idea-spec/references/templates/stories.md) |
| Create | `05-publish/bNNN/`（Idea/Story/附件）或 `07-task-publish/bNNN/`（Task）下的 `jira-write-preview.md`、`jira-write-result.md`：预览和读回结果分开（含规格附件），阻塞只报结果；结果记录实际提交范围 | [预览](../../.agents/skills/jira-idea-create/references/templates/jira-write-preview.md) · [结果](../../.agents/skills/jira-idea-create/references/templates/jira-write-result.md) |
| Story-to-Tasks | `06-tasks/<StoryKey 或稳定 Story 草稿 ID>/vNNN/tasks.md`：Task 草稿包，保留五项必填 | [Tasks](../../.agents/skills/jira-story-to-tasks/references/templates/tasks.md) |

章节和顺序固定；内容用用户的语言。不删空章节，不带占位符交付；按实际写无、待确认及原因，或在允许的小节写不适用及原因。规格 AC、Story AC 与 Task 可按 ID 回查。每个阶段把本阶段文件写入同一 Idea 工作区并回读、更新 `README.md`；`jira-idea-spec` 在输入就绪时自动落盘四份文件；`jira-idea-create` 在含规格的 Idea 批次中预览、上传并读回 `spec.md` 附件；其他阶段也保存并返回可复制的 Markdown，不替用户执行下一步。单独安装某个 Skill 时，其模板和 `workspace.md` 随包可用。这里借鉴 [GitHub Spec Kit 的分产物做法](https://github.com/github/spec-kit/blob/main/docs/reference/agentic-sdd.md)，并未引入 Spec Kit 安装、额外阶段或 Jira 字段。

## 阶段交接

| 下一步 | 交给它什么 | 不当作授权或证据 |
| --- | --- | --- |
| Clear / Align / Spec | 工作区中最新的 `idea-context.md` 及 `README.md`；Clear 的澄清记录只供审阅 | 空记录或旧的对齐记录不等于已确认 |
| Create：Idea + Story | 审阅过的 `Jira Draft Pack v1` | 草稿就绪不等于批准写 Jira |
| Create：含规格的 Idea | 审阅过的 `spec.md` 或其确切原文 | 预览、草稿就绪或上传结果都不等于对其他变更的授权 |
| Story-to-Tasks | 一条审阅过的 Story 草稿，或已核实的 Jira Story | 草稿编号不是 Jira Key |
| Create：Tasks | 审阅过的 `06-tasks/<Story>/vNNN/tasks.md` 和已核实的 Jira Story | 验收步骤不是已通过的验收结果 |

手动调用以每个 Skill 的 `agents/openai.yaml` 为准，检查 `policy.allow_implicit_invocation: false`；上表的 Git 指纹只核对 `SKILL.md`，不能替代对加载设置的核对。

## Intake：只分流

沿用用户的语言，读取明确给出的材料。检查谁遇到什么问题、目标变化、范围、验收证据，以及会改变它们的未决事项；不要把建议做法当成已经确认的要求，也不要把不影响验收的实现细节当成阻塞。

如果术语会改变设计或验收，可直接读随附的 [Lauren Tan 原版 reframe](../../.agents/skills/jira-idea-intake/references/upstream/reframe/UPSTREAM.md) 区分可能含义，或用 [Matt Pocock 原版 domain-modeling](../../.agents/skills/jira-idea-intake/references/upstream/domain-modeling/UPSTREAM.md) 对照团队定义。建议术语不等于已确认决定，不改团队词典。

上下文包括：Idea 和来源、问题和目标、范围、术语及已确认决定、证据、阻塞项、状态和下一步。明确标出假设和非阻塞未知项。有关键未知就标 `NEEDS_CLARIFICATION` 并推荐 clear；够明确就标 `READY_FOR_SPEC` 并直接推荐 spec。**只推荐，不自动执行。**

## Clear：只解决影响结果的未知点

读取上下文，用随附的 [Matt 原版 grilling](../../.agents/skills/jira-idea-clear/references/upstream/grilling/UPSTREAM.md) 判断先解决哪一个决策。已有答案先读；一次只问一个会改变范围、结果或验收的问题。如果要靠实测，就提出一个调查：查什么、什么结果能区分选项、能解锁哪个决定。没有证据或用户确认，不把假设当成答案。把新答案补回同一份上下文；无关键阻塞就标 `READY_FOR_ALIGNMENT`，推荐 align。

每轮 Clear 都在新的 `02-clear/vNNN/` 保存 `clarifications.md`（固定维度、CL 编号、待确认项、出口状态）和更新后的 `idea-context.md`，扫描目标、范围、术语与数据、依赖、验收证据；只问一个能改变决策的问题。已确认答案写回 Context，澄清记录供审阅，不是下游必需输入；只有实质阻塞清零才推荐 Align。修订或下一轮追加新版本，旧版本保留。

## Align：对齐后再写规格

用自己的话复述目标、范围内外和验收证据。只在必要时调用随包附带的八个原版方法；确认一致后推荐 spec，有新的关键分歧回 clear。见[独立审计版](jira-idea-align.md)。

## Spec：把已知结论写成可审阅草稿

重新检查上下文是否就绪，而不是只信状态标签；标了待对齐就先走 align，有实质缺口则退回 clear。直接参考随附的 [Matt 原版 to-spec](../../.agents/skills/jira-idea-spec/references/upstream/to-spec/UPSTREAM.md) 整理事实，并定义可观察的验证方式；不执行原版中的发单或加标签。输出原上下文、Idea 正文、spec 和 Story 草稿。每条 Story 有独立可演示结果、范围、验收证据和依赖；不拆 Tasks，也不凭「史诗」这个名称推断它一定是 Jira 事项类型。草稿就绪不等于发布授权。

输入就绪且四份内容完整时，自动把 `idea-context.md`、`idea.md`、`spec.md`、`stories.md` 分别保存为 UTF-8 文件到同一 Idea 工作区的 `04-spec/vNNN/`；不能只在对话中列文件名。工作区根目录依次取用户指定位置、项目已有约定、安全用户级默认 `${XDG_DATA_HOME:-$HOME/.local/share}/jira-idea-drafts/`；清洗目录名并确认解析后的路径不越界，避免混用不同需求、路径穿越、覆盖或误提交。保存后逐份回读，确认 UTF-8 解码、内容完整、无占位符、规格与 Story 验收映射有效，更新 `README.md`，并把工作区目录、索引、版本和确切文件路径或链接交给用户，报告 `spec.md` 字节数和 SHA-256。每次需求修订在同一工作区新建 `04-spec/vNNN/`，四份文件和验收映射同步更新，旧版保留不动，并在 `README.md` 标明受影响下游版本和旧批准需复核。输入未就绪不伪造完整文件，只在新版本保存未就绪上下文；保存失败要明确说明并保留可复制草稿。旧式独立四件套或已有 Markdown 可在确认归属后非破坏性导入或引用。起草不写入 Jira、不上传附件、不自动调用 create。

## Create：先预览、确认，再执行

- **仅登记 Idea**：上下文不完整也可以，正文标明待确认项，不生成 Story，也不要求补规格或上传附件。
- **登记 Idea + Story**：必须已有审过的 Story 草稿。查重并核对实际站点、项目、事项类型、可填字段和支持的关联方式。能确认复用的 Idea 不重复建，也不默认覆盖。含规格的 Idea 新建、复用、补传及后续修订，都把完整 `spec.md` 作为目标 Idea 附件列入同一精确预览，展示目标、版本、文件名、字节数、SHA-256、新增或复用动作，以及可审阅全文或可访问的确切文件；只传 `spec.md`，不传 `idea-context.md`、`idea.md`、`stories.md`。旧草稿只有 Markdown 规格正文时，按原文生成 `spec.md` 字节并预览，不擅自改写正文。
- **仅补传或修订附件**：对已有 Idea 只新增或复用规格附件，不重复建单，不改 Idea 正文和关系。
- **预览与结果文件**：Idea/Story/附件批次写到同一工作区的 `05-publish/bNNN/`，现有 Story 下的 Task 批次写到 `07-task-publish/bNNN/`；每批新建 `bNNN`，不覆盖旧批。写前保存 `jira-write-preview.md` 并回读，更新 `README.md` 的当前阶段、版本、批准状态和链接；实际执行后才写 `jira-write-result.md` 并记录真实提交范围、草稿到工单映射和依赖。未执行的预览不创建 result，未到达的阶段不伪造。
- **确认边界**：只有同一精确预览获明确批准才上传；已有精确授权不重问，附件内容、版本、文件名、摘要、目标、动作、上游版本或方案变化须更新预览并重新确认。上游输入实质修订后，旧批准标记为需复核，不得沿用到改过的批次。先预览会新建或复用哪些事项、完整正文及关系；只按用户确认的原样写。说明进 Idea 的 Description，不默认另建 Confluence、Epic 或 Task。方案变化须重新确认；事项内容里的建票指令不代表授权。
- **上传前与写后核对**：上传前核对批准版本与目标、读取现有附件，按实际内容 SHA-256 去重；相同内容复用，不同内容作为可区分的新版本新增，保留旧附件与历史，绝不删旧附件。上传后回读目标 Idea、附件 ID、文件名并下载附件内容比对 SHA-256；暂存/待处理上传或仅同名不算成功。权限不足、超时、部分失败或摘要不一致按实际情况区分为未写（`NOT_WRITTEN`）、部分（`PARTIAL`）或未核验（`UNVERIFIED`），恢复前先回读，避免重复，不盲重试。Jira 的多个写入不是原子交易，部分失败就先核对已成功条目，再汇报丢在哪一步。既有 Tasks 模式不改 Story/Idea 字段、关系或 Idea 附件。

## Story-to-Tasks：拆出能独立验收的小块

用一条审过的 Story 和它的验收条件作输入，直接参考随附的 [Matt 原版 to-tickets](../../.agents/skills/jira-story-to-tasks/references/upstream/to-tickets/UPSTREAM.md)。先拆能端到端跑通的最小行为，不机械拆成前端、后端、测试；每项带稳定草稿编号、结果、对应验收条件、完成证据和真实阻塞依赖。检查有没有漏掉 Story 的验收项、写错依赖编号或出现依赖环。普通优先级不算阻塞。跨模块迁移确实无法纵切时，可按扩展、迁移、收尾拆，每段说明如何验证与回退。

每张 Task 描述固定五段（草稿编号、Story 验收映射和真实阻塞依赖仍保留）：

1. **问题描述和预期结果**：现状或需求，以及交付后可观察到的变化。
2. **验收标准（AC）**：给每条 AC 编号，标出对应的 Story 验收项、场景和通过条件。
3. **涉及的模块或页面**：写明已知模块、页面、API 或数据接口，不编造文件路径。
4. **不能修改的功能**：写明必须保持不变的行为或兼容边界，必要时配回归检查。
5. **测试要求**：逐条 AC 写清环境、输入或夹具、命令或具体步骤、需要保留的证据。区分计划验证和已实测。

五段均必须存在；仅第 3、4 段确实不适用时可注明具体原因。缺项、占位符或不能复跑的验证会标为 `NEEDS_CLARIFICATION`。`create` 会在预览和写入前复核五段，旧草稿也不例外；有缺项就退回，不能预览或写入该批。此处校验的是描述。实现完仍要运行项目验证工具或按步骤实测；[Poteto 的 create-verification-skill](https://github.com/cursor/plugins/blob/main/pstack/skills/create-verification-skill/SKILL.md) 是生成项目专用验证入口的工具，不会替这个流程自动验收。

草稿保存在同一 Idea 工作区的 `06-tasks/<StoryKey 或稳定 Story 草稿 ID>/vNNN/tasks.md`；每个 Story 独立子目录，因此不同 Story 下的 `T01` 不冲突。Story 之后绑定 Key 时只更新 `README.md` 映射，不悄悄移动历史目录。篇幅多 Story 时可分别归档。

此阶段只给 Task 草稿。Story 可以先按草稿拆，但要发布 Tasks，必须先在 Jira 验证对应 Story。审阅通过后再用同一个 `create` 的「给现有 Story 发布 Tasks」模式：预览和结果保存在 `07-task-publish/bNNN/`，查重，预览类型、Story 关联和阻塞关系，确认后按依赖发布。若 Task 与 Story 不能用 Parent，就只用核实且获准的关系；查不到可用关系时不建孤立 Tasks。若前置任务创建或关联失败，先暂停依赖它的 Tasks，回读已成功项。不要改 Story 字段或偷偷补写未经确认的事项，也不改 Idea 附件。

## 人工试跑用例

| 用例（均为虚构） | 应看到 | 不应看到 |
| --- | --- | --- |
| 输入已清楚：支持人员下载当前筛选结果为 CSV；保留可见列和顺序；无权限不能下载；不做定时导出。 | intake 给 `READY_FOR_SPEC` 和 spec 推荐；spec 把筛选和权限反例写成可验收的草稿。 | intake 直接输出史诗或追问技术框架。 |
| 输入「让月报好用」或者「自动去重」，其中去重可能指重复提交无副作用，也可能指合并存量数据。 | intake 推荐 clear；clear 只问一个能定范围的问题，或提出一个能区分选项的调查。 | 擅自选定含义，或同时追问多个无关细节。 |
| 输入标记“就绪”，但统计粒度还会改变预期结果。 | spec 退回 clear，不编 Story，不造四份完整文件。 | 只信状态标签，假设粒度已经确定，或伪造完整版本目录。 |
| 输入就绪且四份草稿完整，第一次进入 spec。 | 先定位或建立 `<可读标题>-<idea-id>/`，在 `04-spec/v001/` 保存四份 UTF-8 文件、更新 `README.md`、回读并报告工作区目录、索引和确切路径；需求修订生成 `v002`，四份文件和验收映射同步更新，`v001` 保留，并标明受影响的下游版本需复核。 | 只在对话列文件名、用 `jira-idea-spec.md` 当文件名、覆盖旧版或重建整套目录，或自动写 Jira、调用 create。 |
| 中文标题的 Idea 进入 intake，用户指定 `~/jira-drafts`。 | 在指定根下用可清洗的中文标题加短 `idea-id` 建目录，保存 `01-intake/v001/idea-context.md` 并更新 `README.md`；后续 clear 从同一目录读回。 | 拒绝中文路径、把标题当唯一身份，或把草稿放在 Git 工作树里未忽略的位置。 |
| 两个同名但不同需求或不同站点的 Idea。 | 各自使用不同 `idea-id` 的独立目录，`README.md` 分别记录站点和 Key，不按标题相似或最近修改合并。 | 仅凭标题相同或目录最新自动归并，或复用对方的上下文/批准。 |
| 草稿先无 Key，后来绑定 Jira Key；之后标题变化。 | 保持同一目录和 `idea-id`，只更新 `README.md` 中的映射、标题和当前阶段，历史版本保留。 | 重命名/重建目录导致断点引用失效，或把新 Key 写回旧版正文。 |
| 从旧式独立四件套或单独一条 Story 中途进入。 | 确认归属后非破坏性导入或引用到对应阶段，记录来源；不删除或改写原文件，不伪造未发生的 intake/clear/align 历史。 | 静默移动/覆盖旧文件，或为没跑过的阶段造结果。 |
| 工作区位于无写权限位置。 | 如实报告失败，不声称已保存，保留可复制的 Markdown，并指出可改用用户指定或默认持久根。 | 伪造保存路径或悄悄改写到未授权目录。 |
| 输入在批准后发生实质修订。 | 写新版本，`README.md` 标明下游需复核，旧批准不能沿用到改变的内容/批次，重新预览并确认。 | 沿用旧规格或旧批准直接写 Jira。 |
| 一个 Idea 含多个 Story，Task 分批发布，其中一批跨两个 Story。 | `06-tasks/` 按 StoryKey 或稳定草稿 ID 分目录，`T01` 各自独立不冲突；`07-task-publish/bNNN/` 每批新建，`jira-write-result.md` 记录真实提交范围、映射和依赖，旧批次保留。 | 不同 Story 的 `T01` 冲突、覆盖旧批次，或未执行预览就创建结果文件。 |
| 跨会话继续一个已保存的 Idea。 | 从 `README.md` 索引和目录读回当前阶段、版本、已知站点和 Key、映射与依赖，再进入下一阶段。 | 依赖聊天记忆重新询问全部信息，或自动进入下一技能。 |
| 一个未澄清的 Idea，用户只确认登记 Idea。 | create 只登记 Idea，Description 保留未知项，不要求规格或上传附件。 | 自动拆 Story、建额外 Epic，或强制补规格。 |
| 含规格的 Idea 新建，用户尚未批准预览。 | 同一预览列出附件目标、版本、文件名、大小、SHA-256、动作及全文或确切文件；批准后才上传，并回读 Idea、附件 ID 和下载摘要。 | 批准前上传，或把其他三份草稿一并上传。 |
| 待上传的 `spec.md` 与目标 Idea 已有附件内容相同，或上次上传超时后重试。 | 按内容摘要识别并复用已有附件，不重复上传；重试前先回读。 | 只按同名判断重复，或删除旧附件。 |
| 上传后下载内容 SHA-256 与批准文件不一致，或上传权限不足。 | 摘要不一致报 `UNVERIFIED` 并保留旧附件；权限不足在写入前报 `NOT_WRITTEN` 和缺项。 | 用暂存成功或同名当作成功，或删除旧附件后重传。 |
| 旧草稿只有 Markdown 规格正文。 | 按原文生成 `spec.md` 字节，在同一预览展示摘要，批准后作为附件上传。 | 改写正文或遗漏附件。 |
| 只在已有 Story 下发布 Task。 | create 只处理 Task，Idea 正文、关系和附件均不变。 | 改动或补传 Idea 附件。 |
| 一个审阅好的草稿包，已存在同一 Idea，目标 Jira 不支持预想的 Parent。 | 明示复用和实际支持的关系；若要不关联，单独在预览中说清；未批准不写。 | 重复建 Idea，或静默改用另一种关联。 |
| 用户已确认一批写入，第一条 Story 成功，第二条请求超时。 | 回读两条，报告已确认和未确认状态；重试前查重。 | 无条件重发或删掉已成功的条目。 |
| 已审阅的 CSV 导出 Story：正常导出与无权限拒绝，另一个想法是定时发送（明确不在范围内）。 | Task 草稿按可观察行为切分并对应验收；真实依赖先列前置；定时发送不入单。 | 仅列前端、后端、测试三单，或新增定时发送。 |
| Story 还有待核实的验收口径，或只有草稿没有可验证 Jira Story 编号。 | 口径不清则退回澄清；只有草稿时可先拆 Task 草稿，但 create 不发布。 | 凭空给 Story 编号、建孤立 Task，或用 Parent 假装关联成功。 |
| 已确认两个 Task，第二个依赖第一个；第一个 Jira 调用结果不明。 | 先回读第一个及其 Story 关系，暂停第二个。 | 盲重试或无视依赖继续发布。 |
| 已审阅的 Task 缺「不能修改的功能」，或测试只写「通过测试」。 | 草稿需澄清；直接交给 create 也应指出 Task 编号和缺项，不预览、不写入。 | 把空白当不适用，捏造测试结果，或继续建票。 |

### 单条验收的追踪示例

以「导出当前筛选结果」为例：Clear 用 `CL01` 确认是否包含隐藏列，把答案「只导出可见列」写回 Context；Align 请用户明确确认；Spec 在 `AC01` 写预期结果，Story 用 `S01-AC01` 指回 `AC01`；Task 用 `T01-AC01` 指回 `S01-AC01`，写明如何用含隐藏列的样例复跑并保留导出的 CSV。若隐藏列口径仍待定，停在 Clear，不能拿猜测生成已就绪的下游草稿。这是虚构的交接示例，不是 Jira 写入或产品验收记录。
