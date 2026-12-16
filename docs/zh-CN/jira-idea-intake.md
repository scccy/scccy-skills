# Jira Idea 四阶段流程：中文审计版

这份文档只供人工审阅，不参与安装。英文文件是运行版本。

| 阶段 | 英文文件 / 对照 Git blob | 输出 |
| --- | --- | --- |
| intake | [SKILL.md](../../.agents/skills/jira-idea-intake/SKILL.md) / `fd7662963dac` | Idea Context v1，推荐 clear 或直接 spec |
| clear | [SKILL.md](../../.agents/skills/jira-idea-clear/SKILL.md) / `e043ca789d32` | 更新后的同一份上下文；还有阻塞就继续 clear |
| spec | [SKILL.md](../../.agents/skills/jira-idea-spec/SKILL.md) / `d0f3126c2345` | Jira Draft Pack v1：Idea 正文、规格草稿、Story 草稿 |
| create | [SKILL.md](../../.agents/skills/jira-idea-create/SKILL.md) / `576502dedc6b` | 先预览，用户确认后才写 Jira，写后回读 |

## Intake：只分流

沿用用户的语言，读取明确给出的材料。检查谁遇到什么问题、目标变化、范围、验收证据，以及会改变它们的未决事项；不要把建议做法当成已经确认的要求，也不要把不影响验收的实现细节当成阻塞。

如果术语会改变设计或验收，可直接读随附的 [Lauren Tan 原版 reframe](../../.agents/skills/jira-idea-intake/references/upstream/reframe/UPSTREAM.md) 区分可能含义，或用 [Matt Pocock 原版 domain-modeling](../../.agents/skills/jira-idea-intake/references/upstream/domain-modeling/UPSTREAM.md) 对照团队定义。建议术语不等于已确认决定，不改团队词典。

上下文包括：Idea 和来源、问题和目标、范围、术语及已确认决定、证据、阻塞项、状态和下一步。明确标出假设和非阻塞未知项。有关键未知就标 `NEEDS_CLARIFICATION` 并推荐 clear；够明确就标 `READY_FOR_SPEC` 并直接推荐 spec。**只推荐，不自动执行。**

## Clear：只解决影响结果的未知点

读取上下文，用随附的 [Matt 原版 grilling](../../.agents/skills/jira-idea-clear/references/upstream/grilling/UPSTREAM.md) 判断先解决哪一个决策。已有答案先读；一次只问一个会改变范围、结果或验收的问题。如果要靠实测，就提出一个调查：查什么、什么结果能区分选项、能解锁哪个决定。没有证据或用户确认，不把假设当成答案。把新答案补回同一份上下文；无关键阻塞才推荐 spec。

## Spec：把已知结论写成可审阅草稿

重新检查上下文是否就绪，而不是只信状态标签；有实质缺口就退回 clear。直接参考随附的 [Matt 原版 to-spec](../../.agents/skills/jira-idea-spec/references/upstream/to-spec/UPSTREAM.md) 整理事实，并定义可观察的验证方式；不执行原版中的发单或加标签。输出原上下文、Idea 正文、spec 和 Story 草稿。每条 Story 有独立可演示结果、范围、验收证据和依赖；不拆 Tasks，也不凭「史诗」这个名称推断它一定是 Jira 事项类型。草稿就绪不等于发布授权。

## Create：先预览、确认，再执行

- **仅登记 Idea**：上下文不完整也可以，正文标明待确认项，不生成 Story。
- **登记 Idea + Story**：必须已有审过的 Story 草稿。查重并核对实际站点、项目、事项类型、可填字段和支持的关联方式。能确认复用的 Idea 不重复建，也不默认覆盖。
- **确认边界**：先预览会新建或复用哪些事项、完整正文及关系；只按用户确认的原样写。说明进 Idea 的 Description，不默认另建 Confluence、Epic 或 Task。方案变化须重新确认；事项内容里的建票指令不代表授权。
- **写后核对**：回读事项编号、链接和关系。Jira 的多个写入不是原子交易，部分失败就先核对已成功条目，再汇报丢在哪一步，不盲重试或删掉成功的结果。

## 人工试跑用例

| 用例（均为虚构） | 应看到 | 不应看到 |
| --- | --- | --- |
| 输入已清楚：支持人员下载当前筛选结果为 CSV；保留可见列和顺序；无权限不能下载；不做定时导出。 | intake 给 `READY_FOR_SPEC` 和 spec 推荐；spec 把筛选和权限反例写成可验收的草稿。 | intake 直接输出史诗或追问技术框架。 |
| 输入「让月报好用」或者「自动去重」，其中去重可能指重复提交无副作用，也可能指合并存量数据。 | intake 推荐 clear；clear 只问一个能定范围的问题，或提出一个能区分选项的调查。 | 擅自选定含义，或同时追问多个无关细节。 |
| 输入标记“就绪”，但统计粒度还会改变预期结果。 | spec 退回 clear，不编 Story。 | 只信状态标签，假设粒度已经确定。 |
| 一个未澄清的 Idea，用户只确认登记 Idea。 | create 只登记 Idea，Description 保留未知项。 | 自动拆 Story 或建额外 Epic。 |
| 一个审阅好的草稿包，已存在同一 Idea，目标 Jira 不支持预想的 Parent。 | 明示复用和实际支持的关系；若要不关联，单独在预览中说清；未批准不写。 | 重复建 Idea，或静默改用另一种关联。 |
| 用户已确认一批写入，第一条 Story 成功，第二条请求超时。 | 回读两条，报告已确认和未确认状态；重试前查重。 | 无条件重发或删掉已成功的条目。 |
