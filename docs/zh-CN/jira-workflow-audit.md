# Jira 工作流中文审计总览：从 Idea 到 Tasks

这份文档只供人工审阅，不参与安装。英文文件是运行版本。六个 Skill 在 Codex 中均为仅显式调用：输入 `$技能名` 才加载，普通对话不会自动加载。每个阶段只推荐下一步，不替用户调用。六个 Skill 共用一份相同的 Idea 工作区约定：首次进入某阶段就定位或建立同一条目目录，之后每个阶段都从该目录读取上一步已保存的产物，原位更新本阶段唯一的 Markdown 文件，并更新顶层 `README.md`；业务内容不以聊天代替保存。

| 阶段 | 英文文件 / 对照 Git blob | 输出 |
| --- | --- | --- |
| intake | [SKILL.md](../../.agents/skills/jira-idea-intake/SKILL.md) / `aca7ee230328` | 建立或定位工作区，把初始问题、来源、范围、证据和未决项写入唯一 `clear.md`；推荐 clear 或直接 spec |
| clear | [SKILL.md](../../.agents/skills/jira-idea-clear/SKILL.md) / `3821172c1eca` | 在同一 `clear.md` 用稳定 `CL` 标识串联多来源、多轮问答、证据、决策、被取代结论和未决项；有阻塞就继续 clear |
| align | [SKILL.md](../../.agents/skills/jira-idea-align/SKILL.md) / `852bd8cd1ac7` | 在唯一 `align.md` 维护当前对齐目标、受众、边界、关键决定和可观察结果，引用 `CL`/`G` 标识；确认后推荐 spec |
| spec | [SKILL.md](../../.agents/skills/jira-idea-spec/SKILL.md) / `7084e10d092e` | 以已确认的 `align.md` 为唯一基线，原位保存唯一 `spec.md`（参考 Spec Kit 结构）和 `stories.md`；自动回读并报告 SHA-256 |
| create | [SKILL.md](../../.agents/skills/jira-idea-create/SKILL.md) / `37e5d27d9f08` | 在同一 `jira/preview.md`、`jira/result.md` 按 `bNNN` 追加精确预览和真实结果；明确批准后才写 Jira，附齐已完成阶段上下文并逐份回读（含规格 Idea 必须同时附 `clear.md`、`align.md`、`spec.md`） |
| story-to-tasks | [SKILL.md](../../.agents/skills/jira-story-to-tasks/SKILL.md) / `7f06ae7b5a69` | 每条 Story 保存唯一 `tasks/<StoryKey 或稳定草稿 ID>.md`：验收切片、覆盖关系、依赖和五项必填 |

## Idea 工作区（统一约定）

统一规则随每个 Skill 各带一份字节相同的 [`references/workspace.md`](../../.agents/skills/jira-idea-intake/references/workspace.md)，单独安装任一 Skill 也可用；不引入服务、守护进程或额外依赖。

```text
<根目录>/<可读标题-slug>-<idea-id>/          # 一条 Idea 一个稳定目录；中文标题可用
|-- README.md                              # 全局索引：链接、当前阶段、修订、站点和 Key、映射、依赖、批次、复核
|-- clear.md                               # 唯一澄清记录：intake 初始问题与来源 + 所有 CL 线程和多轮
|-- align.md                               # 唯一对齐目标：只保留当前对齐目标、边界、决定与可观察结果
|-- spec.md                                # 唯一本地规格：仅由已确认的 align.md 基线推导
|-- stories.md                             # 唯一 Story 交付映射与发布记录，不重复维护需求正文
|-- tasks/
|   `-- <StoryKey 或稳定 Story 草稿 ID>.md   # 每条 Story 一份，T01 等编号按文件作用域独立
`-- jira/
    |-- preview.md                         # 所有发布批次的精确预览，按 bNNN 追加
    `-- result.md                          # 所有发布批次的真实结果与附件回读，按 bNNN 追加
```

- **单一文件原则**：每条 Idea 只有一份 `clear.md`、一份 `align.md`、一份 `spec.md`。禁止同一 Idea 每轮另建 `v001`、`v002`、带日期的重复文件、`01-intake/` 至 `07-task-publish/` 目录、额外 `idea-context.md`、独立 `idea.md` 或多份同义副本。修订在原位更新并递增 `R1`、`R2` 等修订号，保留简短修订记录、历史来源和上游版本；不要每次重建整套目录或复制一堆 Markdown。
- **clear 串联多轮**：`clear.md` 是唯一澄清文件。`intake` 把初始问题、来源、范围、假设和证据写入其中；`clear` 用稳定 `CL` 标识（如 `CL01`）在同一文件内串联多个来源链接、连续多轮问答、证据、决策、被取代结论和未决事项。不删除或重编旧 `CL`，新答案在同一 `CL` 下追加轮次，或明确标记取代旧结论。
- **align 只保留当前目标**：`align.md` 是唯一对齐目标文件，只维护当前已对齐的目标、受众、边界、关键决定和可观察结果，可引用 `CL` 和稳定目标 ID（如 `G01`）；不混入旧讨论、旧方案或未确认假设。目标或范围修订时原位更新并递增修订，在修订记录说明旧目标处置和下游需复核项。
- **spec 唯一基线**：`spec.md` 是唯一本地规格，只由已确认的 `align.md` 推导，可按需引用 `clear.md` 证据，不得引入未确认范围。明确提供且实质等同于对齐结论的输入可走原直接路径，但必须先把确认基线和来源记入唯一的 `align.md`；未知、未确认、假设或旧草稿不得擅自确认。`stories.md` 保存 Story 交付映射与发布内容，不重复维护同一需求正文。
- **`README.md` 全局索引**：每次写入后更新相对链接、当前阶段和状态、各文件当前修订、已知 Jira 站点和 Idea/Story/Task Key、草稿到工单映射、依赖与外部阻塞、发布批次（`bNNN`、模式、批准状态、批准内容指纹、预览/结果链接、真实提交范围）、修订与受影响下游/旧批准需复核信息，以及非当前的历史来源。可用轻量根索引（如 `<根目录>/index.md`）辅助查找，但只能显式匹配，不得按相似度归并。
- **根目录顺序与身份**：根目录依次取用户指定位置 → 项目已有且有文档的约定 → 既有安全用户级持久根 `${XDG_DATA_HOME:-$HOME/.local/share}/jira-idea-drafts/`。目录名为可读标题 slug 加一次性生成的短 `idea-id`；支持中文标题、同名但不同需求或站点、从无 Key 到绑定 Key、标题变更、断点续做、中途进入。标题或 Key 变化不重命名目录，仅在 `README.md`（及必要映射）更新；只能按明确路径、已记录 `idea-id`、已核实 Jira Key 或用户确认的归属定位，绝不按标题相似或最近修改自动归并。
- **修订与旧批准失效**：上游实质修订时在原位递增修订号，在 `README.md` 标明受影响的下游文件、批次和需复核（`需复核`/`已失效`）状态；下游文件必须从新基线原位更新后才恢复为当前。审批按有效范围和内容核对：`jira/preview.md` 记录批准内容指纹（含所需上下文附件的集合、逻辑文件名、目标、修订、字节数和 SHA-256）、目标、动作、上游修订和批准状态；附件集合或任一附件的内容、修订、文件名、摘要、目标、动作、上游或范围变化后，旧批准不可重放，必须追加新 `bNNN` 预览并重新获批。内容完全未变的既有精确批准不必重复询问。
- **按实保存**：每轮澄清、未就绪或受阻结果、预览、实际执行结果都按实保存；尚未执行的阶段不伪造文件或结果，预览未执行就没有对应 result 记录，阻塞可在 result 记录 `NOT_WRITTEN` 且没有 preview。无写权限或回读失败时如实说明，保留可复制 Markdown，不声称已保存。
- **路径安全与并发**：解析并确认目标路径位于所选根目录内，拒绝 `..` 和符号链接逃逸。写前读取 `README.md` 和目标文件、记录 `idea-id`/修订/字节指纹；通过工作区局部互斥锁（如原子创建的 `.workspace.lock` 目录）串行检查是否被他人改动，有冲突就停止报告，不混写、不无限等待。单文件用临时同级文件加重命名原子替换，批次日志校验旧内容不变后追加新段。若根目录位于 Git 工作树内，须确认被忽略或排除；草稿绝不暂存或提交，不复制整个会话、凭据、隐私资料或非授权材料。
- **兼容旧格式与迁移**：旧式独立四件套、旧版 `01–07/vNNN` 工作区、已有 Markdown 或单独 Story 只作为只读旧输入；确认归属并获用户同意继续后，才把选定内容非破坏性合并到固定单文件并记录原路径和历史批次（原旧批次冲突时以新 `bNNN` 记录并注明旧 ID），不批量搬动、覆盖或删除旧用户文件，不伪造未发生的 intake/clear/align 历史。单独安装某个 Skill 时仍可导入或引用对应旧输入。
- **Jira 可读上下文与附件边界**：`clear.md`、`align.md`、`spec.md` 是仅有的三份可上传上下文文件，三者必须自包含：`clear.md` 归并初始问题、来源和多轮澄清，`align.md` 归并当前确认目标及依据，`spec.md` 基于确认基线保留完整需求和 Spec Kit 结构；旧版 intake 等上游文档要完整归入对应文件，关键信息不得只靠本机路径或私有链接，不得上传原始隐私素材或整段会话。含规格的 Idea 发布（新建、更新、补传或修订）必须在同一 Idea 上附齐三份并逐份验证，禁止以正文代替、漏传、降级或绕过；缺文件、内容过期或彼此不一致时先原位补齐和对齐，再发布。尚未产生规格的早期 Idea 只按已完成阶段上传上下文：至少 `clear.md`，仅在对齐已完成且获明确确认时附 `align.md`，不得伪造 `spec.md` 或后续阶段。`stories.md`、`tasks/`、`jira/`、`README.md`、原始素材和整个目录永不作为附件。本地文件是当前工作副本，Jira 附件是获批批次上传的不可变快照；保留全部旧附件及历史，绝不删除或覆盖旧附件，也不为每轮修订新建本地副本。

## 固定产物与文件名

| 阶段 | 产物 | 模板 |
| --- | --- | --- |
| Intake | `clear.md`：初始问题与来源、范围、证据、假设、状态、未决项 | [Clear](../../.agents/skills/jira-idea-intake/references/templates/clear.md) |
| Clear | 同一 `clear.md`：`CL` 线程、多轮问答、来源、证据、决策、被取代结论、待确认项和出口状态 | [Clear](../../.agents/skills/jira-idea-clear/references/templates/clear.md) |
| Align | 唯一 `align.md`：当前对齐目标（`G` ID）、受众、边界、关键决定、可观察结果、确认结论和修订记录 | [Align](../../.agents/skills/jira-idea-align/references/templates/align.md) |
| Spec | 唯一 `spec.md` 与 `stories.md`：规格正文和 Story 交付映射/发布记录；不再生成 `idea-context.md`、`idea.md` 或 `draft-pack.md` | [Spec](../../.agents/skills/jira-idea-spec/references/templates/spec.md) · [Stories](../../.agents/skills/jira-idea-spec/references/templates/stories.md) |
| Create | `jira/preview.md`、`jira/result.md` 中的 `## 批次 bNNN` 段：所有模式共用批次序列；预览记录批准范围，结果记录实际提交范围与回读 | [Preview](../../.agents/skills/jira-idea-create/references/templates/preview.md) · [Result](../../.agents/skills/jira-idea-create/references/templates/result.md) |
| Story-to-Tasks | 每条 Story 唯一 `tasks/<StoryKey 或稳定 Story 草稿 ID>.md`：Task 五项必填、覆盖、依赖和状态 | [Tasks](../../.agents/skills/jira-story-to-tasks/references/templates/tasks.md) |

章节和顺序固定；内容用用户的语言。不删空章节，不带占位符交付；按实际写无、待确认及原因，或在允许的小节写不适用及原因。规格 AC、Story AC 与 Task 可按 ID 回查；增加 `FR`/`SC` 不丢失既有 Story 和规格 AC 编号及映射。每个阶段把本阶段文件原位写入同一 Idea 工作区并回读、更新 `README.md`；`jira-idea-spec` 在输入就绪时自动落盘 `spec.md` 和 `stories.md`；`jira-idea-create` 在含规格的 Idea 批次中逐份预览、上传并回读 `clear.md`、`align.md`、`spec.md` 三份上下文附件，早期 Idea 只处理已完成阶段上下文；其他阶段也保存并返回可复制的 Markdown，不替用户执行下一步。

### Spec 模板来源与结构

`spec.md` 模板参考 [GitHub Spec Kit 的 spec-template.md](https://github.com/github/spec-kit/blob/main/templates/spec-template.md)（本次固定参考版本：[commit 756d632](https://github.com/github/spec-kit/blob/756d63212987152564ed0a52ddfd7f8e9b504e09/templates/spec-template.md)）的组织思路，用中文等项目自身语言写成自有模板，并在模板中注明来源；不安装 Spec Kit、不引入其运行依赖、不要求建分支或额外流程。模板固定包含：

- 标题、日期、状态、`align.md` 输入修订与范围；
- 按用户价值排序的独立可测试故事（`S01` 等），每项含优先级及理由、独立验证方式、Given/When/Then 验收场景（保留 `AC` 编号及 `Sxx-ACxx → ACxx` 映射）；未确认的优先级标明「建议」，不编造门槛或测试结果，故事数不固定；
- 异常和边界场景；
- 编号功能需求（`FR-001` 起）；
- 适用时的关键实体与关系；
- 编号成功标准（`SC-001` 起），必须可验证；
- 假设与依赖；
- 按需的技术实现建议附录，不能反向扩大 `align.md` 范围。

## 阶段交接

| 下一步 | 交给它什么 | 不当作授权或证据 |
| --- | --- | --- |
| Clear / Align / Spec | 工作区唯一 `clear.md`、`align.md`、`spec.md`、`stories.md` 的当前修订及 `README.md` 索引；Clear 的 `CL` 线程是证据来源 | 空记录、旧草稿或未确认假设不等于已确认 |
| Create：Idea + Story | 已确认 `align.md` 基线、当前 `spec.md`、`stories.md` 的 Story 草稿和 `README.md` | 草稿就绪不等于批准写 Jira |
| Create：含规格的 Idea | `clear.md`、`align.md`、`spec.md` 三份固定上下文文件的确切文件、集合和修订指纹；早期 Idea 只交已完成阶段上下文 | 预览、草稿就绪或上传结果都不等于对其他变更的授权 |
| Story-to-Tasks | 一条审阅过的 Story（源自 `spec.md`/`stories.md`）或已核实的 Jira Story | 草稿编号不是 Jira Key |
| Create：Tasks | 审阅过的 `tasks/<Story>.md`、已核实 Jira Story 与支持的关系 | 验收步骤不是已通过的验收结果 |

手动调用以每个 Skill 的 `agents/openai.yaml` 为准，检查 `policy.allow_implicit_invocation: false`；上表的 Git 指纹只核对 `SKILL.md`，不能替代对加载设置的核对。

## Intake：只分流并建立入口

沿用用户的语言，读取明确给出的材料。检查谁遇到什么问题、目标变化、范围、验收证据，以及会改变它们的未决事项；不要把建议做法当成已经确认的要求，也不要把不影响验收的实现细节当成阻塞。

如果术语会改变设计或验收，可直接读随附的 [Lauren Tan 原版 reframe](../../.agents/skills/jira-idea-intake/references/upstream/reframe/UPSTREAM.md) 区分可能含义，或用 [Matt Pocock 原版 domain-modeling](../../.agents/skills/jira-idea-intake/references/upstream/domain-modeling/UPSTREAM.md) 对照团队定义。建议术语不等于已确认决定，不改团队词典。

首次进入时定位或建立稳定 Idea 目录并记录位置，把初始问题与来源、范围、术语及已确认决定、证据、假设、阻塞项、状态和下一步写入唯一 `clear.md`（更新修订并回读），同时更新 `README.md`。明确标出假设和非阻塞未知项。有关键未知就标 `NEEDS_CLARIFICATION` 并推荐 clear；够明确就标 `READY_FOR_SPEC` 并直接推荐 spec（直接 spec 时按 align 规则把确认基线和来源记入唯一 `align.md`）。**只推荐，不自动执行。**

## Clear：只解决影响结果的未知点，并在同一文件串联多轮

读取 `clear.md` 和 `README.md`，用随附的 [Matt 原版 grilling](../../.agents/skills/jira-idea-clear/references/upstream/grilling/UPSTREAM.md) 判断先解决哪一个决策。已有答案先读；一次只问一个会改变范围、结果或验收的问题。如果要靠实测，就提出一个调查：查什么、什么结果能区分选项、能解锁哪个决定。没有证据或用户确认，不把假设当成答案。

每轮都在同一 `clear.md` 增加内容并递增修订：为每个决策使用稳定 `CL` 标识，串联多个来源链接、连续问答轮次、证据、决策、被取代结论和未决项；不另建 `v001`/`v002`、日期文件或 `clarifications.md`。扫描目标、范围、术语与数据、依赖、验收证据；只问一个能改变决策的问题。已确认答案写回同一 `CL` 线程和当前结论。只有实质阻塞清零才标 `READY_FOR_ALIGNMENT` 并推荐 align；有阻塞继续标 `NEEDS_CLARIFICATION`。不写入 Jira，也不自动调用 align。

## Align：对齐后再写规格

用自己的话复述当前目标、范围内外和验收证据。只在必要时调用随包附带的八个原版方法；确认一致后推荐 spec，有新的关键分歧回 clear。见[独立审计版](jira-idea-align.md)。

唯一 `align.md` 只保留当前对齐目标（可带 `G01` 等稳定 ID）、受众、边界、关键决定和可观察结果，引用 `CL` 证明来源，不混入旧讨论或方案假设；目标修改时原位更新、递增修订并在修订记录说明旧目标处置与下游需复核。用户或明确的审阅者确认之前不得写「已确认」，用户沉默不等于同意。确认后标 `READY_FOR_SPEC`，更新 `README.md`，只推荐 spec。

## Spec：从已确认的 align 推导唯一规格

以已确认的 `align.md` 为唯一有效需求基线，重新检查其当前修订与有效范围；不是只信状态标签。未知或未对齐时退回 align（有实质缺口退回 clear），不自行确认；明确提供且实质等同于对齐的输入，应先把确认基线和来源记录到唯一 `align.md`。参考随附的 [Matt 原版 to-spec](../../.agents/skills/jira-idea-spec/references/upstream/to-spec/UPSTREAM.md) 整理事实，但规格组织采用上述 Spec Kit 思路的自有模板，不执行原版中的发单或加标签。

输入就绪时，把 `spec.md` 和 `stories.md` 原位保存为 UTF-8 文件（不生成 `idea-context.md`、`idea.md`、`draft-pack.md` 或版本目录），逐份回读确认内容完整、无占位符、AC/Story 映射有效，更新 `README.md`，报告工作区目录、索引、当前修订、文件路径及 `spec.md` 字节数和 SHA-256。每条 Story 有独立可演示结果、优先级及理由（未确认则标明建议）、范围、独立验证、验收证据和依赖；不拆 Tasks，也不凭「史诗」名称推断 Jira 事项类型。需求实质修订时原位更新 `spec.md`/`stories.md` 并递增修订，在 `README.md` 标明受影响的下游文件、批次和旧批准需复核，旧批准不可重用。输入未就绪不伪造完整文件，只原位保存未就绪状态与缺口；保存失败要明确说明并保留可复制草稿。旧式四件套或已有 Markdown 可在确认归属后非破坏性导入或引用。起草不写入 Jira、不上传附件、不自动调用 create。

## Create：先预览、确认，再执行

- **仅登记 Idea**：`clear.md` 或已有上下文不完整也可以，正文标明待确认项，不生成 Story，也不要求补规格；但须上传已完成阶段上下文：至少 `clear.md`，只有对齐已完成且获明确确认时才附 `align.md`，不伪造 `spec.md` 或后续阶段。
- **登记 Idea + Story**：必须已有审阅过的 `spec.md`/`stories.md` Story 草稿。查重并核对实际站点、项目、事项类型、可填字段和支持的关联方式。能确认复用的 Idea 不重复建，也不默认覆盖。含规格的 Idea 新建、复用、补传及后续修订，必须在同一精确预览中列出目标 Idea 的 `clear.md`、`align.md`、`spec.md` 三份附件，逐份展示逻辑文件名与实际文件名、修订、字节数、SHA-256、新增或复用动作，以及可审阅全文或可访问的确切文件；三份必须同批附齐并逐份回读，缺件、过期或不一致时先补齐再发布，禁止用正文代替、漏传、降级或绕过。`stories.md`、`tasks/`、`jira/`、`README.md`、原始隐私素材和整个目录永不附带。旧草稿只有 Markdown 规格正文时，先按原文整理出完整合法的三份上下文（不擅自改写规格正文，缺失的 `clear.md`/`align.md` 需补齐并取得确认），再统一预览。
- **仅补传或修订上下文附件**：对已有 Idea 只新增或复用所需上下文附件，不重复建单，不改 Idea 正文和关系。含规格 Idea 的现有附件即使已有 `spec.md`，也要核对并补齐 `clear.md`、`align.md`；重试先查远端，只补缺件或需要修订的文件，保留旧附件。
- **预览与结果文件**：同一工作区的 `jira/preview.md` 和 `jira/result.md` 按 `bNNN` 追加，所有模式（Idea/Story/上下文附件/Task）共用同一批次序列，不覆盖旧批次。写前保存 preview 并回读、更新 `README.md` 的当前阶段、修订、批准状态和链接；实际执行后才写 result 并记录真实提交范围、逐份与整批附件结果、草稿到工单映射和依赖。未执行的预览不伪造 result，未到达的阶段不伪造。
- **确认边界**：只有同一精确预览获明确批准才上传；已有精确授权且附件集合、内容、范围和动作都未变时不重问，附件集合、任一附件的内容、修订、文件名、摘要、目标、动作、上游修订或范围变化须追加新 `bNNN` 预览并重新确认。上游输入实质修订后，旧批准标记为需复核，不得沿用到改过的批次；旧批准不可重放。先预览会新建或复用哪些事项、完整正文及关系；只按用户确认的原样写。说明进 Idea 的 Description，不默认另建 Confluence、Epic 或 Task。方案变化须重新确认；事项内容里的建票指令不代表授权。
- **上传前与写后核对**：上传前核对批准修订、目标 Idea 与附件集合（三份是否齐全、来源是否当前且一致），读取现有附件并按「目标 Idea + 逻辑文件名 + 内容 SHA-256」去重；相同内容复用，不同内容作为可区分的新版本新增，保留旧附件与历史，绝不删旧附件。每份上传后回读确认同一目标 Idea、附件 ID、文件名、字节数，并下载附件内容比对 SHA-256；逐份记录结果和整批状态，暂存/待处理上传或仅同名不算成功。任一必需文件缺失、未核验、摘要不符或部分失败时，只能报 `PARTIAL` 或 `UNVERIFIED` 并说明缺哪份，不得报全批成功，也不得继续依赖发布 Story、关系或后续批次；权限不足或未发起写入报 `NOT_WRITTEN`。重试前先回读远端，只补缺件或需要修订的文件，避免重复，不盲重试。Jira 的多个写入不是原子交易，部分失败就先核对已成功条目，再汇报丢在哪一步。既有 Tasks 模式不改 Story/Idea 字段、关系或 Idea 附件。
- **多 Story 与多批次**：`stories.md` 保存多个 Story 的映射与发布状态；一批可以跨多个 Story，`jira/preview.md`/`result.md` 为每个 `bNNN` 记录完整范围和实际提交范围，旧批次只追加不重写。不同 Story 的 Task 文件可各自使用 `T01`，不冲突。

## Story-to-Tasks：拆出能独立验收的小块

用一条审阅过的 Story 和它的验收条件作输入（来自 `spec.md`/`stories.md`，或用户明确对应的 Jira Story），直接参考随附的 [Matt 原版 to-tickets](../../.agents/skills/jira-story-to-tasks/references/upstream/to-tickets/UPSTREAM.md)。先拆能端到端跑通的最小行为，不机械拆成前端、后端、测试；每项带稳定草稿编号、结果、对应验收条件、完成证据和真实阻塞依赖。检查有没有漏掉 Story 的验收项、写错依赖编号或出现依赖环。普通优先级不算阻塞。跨模块迁移确实无法纵切时，可按扩展、迁移、收尾拆，每段说明如何验证与回退。

每张 Task 描述固定五段（草稿编号、Story 验收映射和真实阻塞依赖仍保留）：

1. **问题描述和预期结果**：现状或需求，以及交付后可观察到的变化。
2. **验收标准（AC）**：给每条 AC 编号，标出对应的 Story 验收项、场景和通过条件。
3. **涉及的模块或页面**：写明已知模块、页面、API 或数据接口，不编造文件路径。
4. **不能修改的功能**：写明必须保持不变的行为或兼容边界，必要时配回归检查。
5. **测试要求**：逐条 AC 写清环境、输入或夹具、命令或具体步骤、需要保留的证据。区分计划验证和已实测。

五段均必须存在；仅第 3、4 段确实不适用时可注明具体原因。缺项、占位符或不能复跑的验证会标为 `NEEDS_CLARIFICATION`。`create` 会在预览和写入前复核五段，旧草稿也不例外；有缺项就退回，不能预览或写入该批。此处校验的是描述。实现完仍要运行项目验证工具或按步骤实测；[Poteto 的 create-verification-skill](https://github.com/cursor/plugins/blob/main/pstack/skills/create-verification-skill/SKILL.md) 是生成项目专用验证入口的工具，不会替这个流程自动验收。

草稿保存为同一 Idea 工作区内的唯一 `tasks/<StoryKey 或稳定 Story 草稿 ID>.md`，每条 Story 一份，原位更新并递增修订；不生成 `06-tasks/.../vNNN/` 或日期副本。不同 Story 文件的 `T01` 不冲突。Story 之后绑定 Key 时只更新文件头映射、`stories.md` 和 `README.md`，保持已创建文件名稳定，不悄悄移动或改写他人文件；未创建文件时可用已核实 Story Key 作文件名。内容或上游实质修订时在原位更新并在 `README.md` 标明下游批次需复核。此阶段只给 Task 草稿；Story 可以先按草稿拆，但要发布 Tasks，必须先在 Jira 验证对应 Story。审阅通过后再用同一个 `create` 的「给现有 Story 发布 Tasks」模式，预览和结果追加到 `jira/preview.md`/`jira/result.md` 的新 `bNNN` 段，查重、核对关系并在批准后按依赖发布；不写 Idea 附件，不改 Story 字段。

## 人工试跑用例

以下均为虚构输入，不连接真实 Jira；实际业务目录另行验证。

| 用例 | 应看到 | 不应看到 |
| --- | --- | --- |
| 输入已清楚：支持人员下载当前筛选结果为 CSV；保留可见列和顺序；无权限不能下载；不做定时导出。 | intake 把问题和来源写入唯一 `clear.md`，标 `READY_FOR_SPEC` 并推荐 spec；spec 在 `spec.md` 中把可见列、权限反例写成可验收的 Given/When/Then、FR、SC 和 Story 草稿。 | 只输出聊天而不保存；创建 `01-intake/` 目录；擅自追问技术框架。 |
| 输入「让月报好用」或者「自动去重」，其中去重可能指重复提交无副作用，也可能指合并存量数据。 | intake 推荐 clear；clear 只问一个能定范围的问题，或提出能区分选项的调查，在同一 `clear.md` 以 `CL01` 记录多轮来源、证据与决策。 | 擅自选定含义，或每次澄清另建 `v001`/`v002` 或 `clarifications.md`。 |
| 同一需求先有聊天记录和 ticket 链接，再经两轮澄清，最后目标修改。 | 同一 `clear.md` 用稳定 `CL` 串联多来源、多轮问答、被取代结论；唯一 `align.md` 只保留当前目标，修订记录注明旧目标处置；`spec.md` 由当前已确认 `align.md` 重推并递增修订，`README.md` 标出下游需复核。 | 目标修改后再建一套目录或第二份 `align.md`/`spec.md`，或把旧讨论堆进 `align.md`。 |
| 输入标记“就绪”，但统计粒度还会改变预期结果。 | spec 退回 clear/align，不在 `spec.md` 编造完整规格，不产生伪造的 Story 映射。 | 只信状态标签，假设粒度已经确定，或自行写「已确认」。 |
| 中文标题的 Idea 进入 intake，用户指定 `~/jira-drafts`。 | 在指定根下用可清洗的中文标题加短 `idea-id` 建目录，写唯一 `clear.md` 并更新 `README.md`；后续 clear/align/spec 从同一目录读回同一文件的新修订。 | 拒绝中文路径、另建版本目录、把草稿放在 Git 工作树未忽略位置。 |
| 两个同名但不同需求或不同站点的 Idea。 | 各自使用不同 `idea-id` 的独立目录，`README.md` 分别记录站点和 Key，不按标题相似或最近修改合并。 | 仅凭标题相同或目录最新自动归并，或复用对方的 `clear.md`/批准。 |
| 草稿先无 Key，后来绑定 Jira Story Key；之后标题变化。 | 保持同一目录和 `idea-id`；`README.md`、`stories.md` 和任务文件头记录映射，标题只更新索引；既有 `tasks/<草稿ID>.md` 不悄悄改名。 | 重命名/重建目录导致断点引用失效，或把新 Key 写进旧规格并当作已验证。 |
| 从旧式独立四件套、旧 `01–07` 工作区或单独一条 Story 中途进入。 | 确认归属后非破坏性导入或引用到固定单文件，把相关旧版 intake、上下文与确认结论完整归入 `clear.md`/`align.md`/`spec.md`，记录原路径和历史来源；不删除或改写旧文件，不伪造未发生的 intake/clear/align 历史，不上传散落的原始隐私素材。 | 批量搬动、覆盖、删除旧文件，为没跑过的阶段造结果，或让 Jira 读者只能靠本机旧文件或私有链接理解上下文。 |
| 同一工作区从外部会话继续，且有另一个写入者同时更新 `README.md`。 | 读取索引和当前文件、检查修订/指纹并在局部锁保护下串行更新；发现冲突停止报告，不混写。 | 盲目覆盖对方内容，或留下半写的 Markdown。 |
| 工作区位于无写权限位置。 | 如实报告失败，不声称已保存，保留可复制 Markdown，并指出可改用用户指定或默认持久根。 | 伪造保存路径或悄悄改写到未授权目录。 |
| 输入在批准后发生实质修订（`align.md`/`spec.md` 新修订）。 | 原位递增修订，`README.md` 标明下游需复核；旧预览的批准不能沿用到改变的内容或批次，必须追加新 `bNNN` 预览并重新确认。 | 沿用旧规格或旧批准直接写 Jira，或重放旧批次批准。 |
| 一个 Idea 含多个 Story，分多个批次发布，其中一批跨两个 Story。 | `tasks/<各Story>.md` 各自独立，`T01` 不冲突；`jira/preview.md`/`result.md` 追加 `b001`、`b002` 等段并记录真实提交范围和追溯关系；旧批次保留。 | 不同 Story 的 `T01` 冲突、覆盖旧批次、重建目录，或未执行预览就伪造结果。 |
| 跨会话继续一个已保存的 Idea。 | 从 `README.md` 读回当前阶段、修订、已知站点和 Key、映射与依赖，直接读唯一的 `clear.md`/`align.md`/`spec.md`，再进入下一阶段。 | 依赖聊天记忆重新询问全部信息，或自动进入下一技能。 |
| 一个未澄清的 Idea，用户只确认登记 Idea。 | create 只登记 Idea，Description 保留未知项，不要求规格，上传已完成阶段上下文 `clear.md`（尚无已完成并明确确认的对齐时不附 `align.md`），不伪造 `spec.md`。 | 自动拆 Story、建额外 Epic、强制补规格，或伪造 `spec.md`/未完成阶段。 |
| 含规格的 Idea 新建，用户尚未批准预览。 | 同一 `bNNN` 预览逐份列出目标 Idea、逻辑文件名与实际文件名、修订、大小、SHA-256、动作及可审阅全文或确切文件，附齐 `clear.md`、`align.md`、`spec.md`；批准后才上传并逐份回读同一 Idea、附件 ID、文件名、大小和下载摘要。 | 批准前上传，漏传任一份，用正文代替，或附带 `stories.md`、`tasks/`、`jira/`、`README.md`、原始隐私素材或整个目录。 |
| 已有 Idea 只有 `spec.md`，没有附 `clear.md` 和 `align.md`。 | 先核对并补齐 `clear.md`、`align.md`、`spec.md` 三份当前且一致的文件，统一预览、批准后同批补齐并逐份回读，旧附件保留。 | 只补传 `spec.md` 就宣称上下文齐全，或删除旧附件后重传。 |
| 三份附件同批上传，`clear.md` 与 `align.md` 成功，`spec.md` 超时或未暂存。 | 回读远端三份，报告 `PARTIAL`/`UNVERIFIED` 和缺失文件，不报全批成功，不继续依赖的 Story 或关系写入；重试前查远端，只补缺失的 `spec.md`。 | 重复上传已成功的两份，把部分成功报全批成功，或继续发布 Story。 |
| 三份附件中仅 `spec.md` 内容变化，`clear.md`/`align.md` 相同。 | 按目标 Idea + 逻辑文件名 + 内容 SHA-256 判断，复用相同两份，仅新增可区分的新版本 `spec.md`，保留旧附件并逐份回读。 | 只按文件名判断，重复上传相同两份，或覆盖/删除旧 `spec.md`。 |
| 待上传的上下文文件与目标 Idea 已有附件内容相同，或上次上传超时后重试。 | 按目标 Idea + 逻辑文件名 + 内容 SHA-256 识别并复用已有附件，不重复上传；重试前先回读并只补缺件。 | 只按同名判断重复、重复上传相同内容，或删除旧附件。 |
| 上传后任一份附件下载内容 SHA-256 与批准文件不一致，或上传权限不足。 | 该份报 `UNVERIFIED`/`PARTIAL`，说明缺件，不报全批成功，不继续依赖写入，保留旧附件；权限不足在写入前报 `NOT_WRITTEN` 和缺项。 | 用暂存成功或同名当作成功，把单份失败报成全批成功，或删除旧附件后重传。 |
| 旧草稿只有 Markdown 规格正文。 | 按原文整理出完整的 `clear.md`、`align.md`、`spec.md`，缺失上下文补齐并取得确认，在同一预览逐份展示摘要，批准后作为附件上传。 | 改写规格正文，遗漏 `clear.md`/`align.md`，或只上传 `spec.md`。 |
| 只在已有 Story 下发布 Task。 | create 只处理 `tasks/<Story>.md` 和对应 Task 批次，Idea 正文、关系和附件均不变。 | 改动或补传 Idea 附件。 |
| 一个审阅好的草稿包，已存在同一 Idea，目标 Jira 不支持预想的 Parent。 | 明示复用和实际支持的关系；若要不关联，单独在预览中说清；未批准不写。 | 重复建 Idea，或静默改用另一种关联。 |
| 用户已确认一批写入（跨两个 Story），第一条成功，第二条请求超时。 | 回读两条，报告已确认和未确认状态；重试前查重。 | 无条件重发或删掉已成功的条目。 |
| 已审阅的 CSV 导出 Story：正常导出与无权限拒绝，另一个想法是定时发送（明确不在范围内）。 | Task 草稿按可观察行为切分并对应验收；真实依赖先列前置；定时发送不入单。 | 仅列前端、后端、测试三单，或新增定时发送。 |
| Story 还有待核实的验收口径，或只有草稿没有可验证 Jira Story 编号。 | 口径不清则退回澄清；只有草稿时可先拆 Task 草稿，但 create 不发布。 | 凭空给 Story 编号、建孤立 Task，或用 Parent 假装关联成功。 |
| 已确认两个 Task，第二个依赖第一个；第一个 Jira 调用结果不明。 | 先回读第一个及其 Story 关系，暂停第二个。 | 盲重试或无视依赖继续发布。 |
| 已审阅的 Task 缺「不能修改的功能」，或测试只写「通过测试」。 | 草稿需澄清；直接交给 create 也应指出 Task 编号和缺项，不预览、不写入。 | 把空白当不适用，捏造测试结果，或继续建票。 |

### 单条验收的追踪示例

以「导出当前筛选结果」为例：intake 把原始问题和来源写进 `clear.md`；Clear 用稳定 `CL01` 串联「是否包含隐藏列」的多轮问答和证据，把答案「只导出可见列」写回同一 `CL` 线程；Align 在唯一 `align.md` 只保留当前确认目标（`G01`，引用 `CL01`）并请用户明确确认；Spec 以该确认修订推导唯一 `spec.md`，在 Given/When/Then 场景和 `AC01` 写预期结果，并在 `stories.md` 用 `S01-AC01` 指回 `AC01`（同时可加 `FR`/`SC` 编号而不丢失 AC 映射）；Task 在 `tasks/<S01>.md` 用 `T01-AC01` 指回 `S01-AC01`，写明如何用含隐藏列的样例复跑并保留导出的 CSV。若隐藏列口径仍待定，停在 Clear，`align.md` 不得写已确认，不能拿猜测生成下游草稿。若之后改为包含隐藏列，则在同一 `CL` 标为被取代并递增 `align.md`、`spec.md` 修订，`README.md` 标明下游和旧批准需复核。这是虚构的交接示例，不是 Jira 写入或产品验收记录。
