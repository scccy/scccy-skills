---
name: ods-root-governance
description: ODS 词根治理与新版本发布 SQL 生成工具。针对 Excel 表头或清单中的未知词根、切分歧义及表头冲突，提供：分支 A 扫描导出待人工确认 CSV（可选百度翻译建议并平滑降级），以及分支 B 校验明确词根并生成可审阅执行的 pilot_meta.releases 发布 SQL、新离线快照与试跑验表。绝不自动写库。
---

# ODS 词根治理与新版本发布（扫描 · 确认 · 发布 SQL）

用于处理标准建表被阻断后的新词根治理闭环，分为 **分支 A（不明确的：扫描与翻译建议）** 与 **分支 B（明确的：防歧义校验与发布 SQL 生成）**。本技能**所有脚本均为只读查库或纯文本输出，绝不自动写入数据库**；发布 SQL 与表 DDL 均需人工审阅后手动执行。

## 依赖与环境配置

脚本位于技能目录 `scripts/` 下（`unknown_terms_scan.py`、`unknown_terms_publish.py`、`common.py`、`baidu_suggest.py`）。若缺依赖，请在临时目录创建虚拟环境并按 `scripts/requirements.txt` 安装（`openpyxl`、`psycopg[binary]`、`python-dotenv`）。

数据库连接与可选翻译配置位于技能根目录 `.env`（参考 `.env.example`，**禁止提交真实密码或密钥**）：

- 支持本机只读库（`127.0.0.1`）或远程只读库（如 `dev230`，库名 `amila`），强制注入 `default_transaction_read_only=on` 与 `SET TRANSACTION READ ONLY`，仅读取 `pilot_meta.woar8_current_roots` 和 `pilot_meta.releases`。
- 可选 `--translate` 依赖 `BAIDU_TRANSLATION_APP_ID` 和 `BAIDU_TRANSLATION_SECRET`（支持 `BAIDU_TRANSLATION_CACHE_PATH` 本地 sqlite 缓存）；未配置或接口异常时自动平滑降级为空建议，绝不阻断扫描。
- 支持 `--metadata <snapshot.json>` 离线运行；注意 **分支 B 生成发布 SQL 必须基于完整模型**（直连只读库或包含 `model` 字段的完整离线快照）。

## 分支 A：不明确的 —— 扫描未知词根与歧义（`unknown_terms_scan.py`）

适用场景：拿到新表头 Excel 或中文表头清单，尚不明确哪些词根缺失、是否存在切分歧义或列冲突。

```sh
# 扫描一个或多个仅表头 .xlsx（可叠加 --translate 开启百度翻译建议）
python3 scripts/unknown_terms_scan.py '/path/to/新表表头.xlsx' \
  --translate \
  --output /tmp/unknown_terms.csv

# 直接排查零散中文表头（无需建 Excel）
python3 scripts/unknown_terms_scan.py \
  --header '商品空差金额' --header '报次数量' \
  --output /tmp/unknown_terms.csv
```

产出为 **UTF-8 with BOM CSV**（可直接用 Excel 打开），包含 `issue_type`、`term`、`source_locations`、`matched_context`、`suggested_english`、`english_fragment`、`action`、`notes`：
- 未知词根按去重后词根聚合，`action` 默认为 `add_root`；人工审阅后在 `english_fragment` 填入小写蛇形英文片段（如 `fabric_usage_variance`），无需入库可将 `action` 改为 `ignore`。
- 切分歧义（`ambiguous_split`）与其他问题（保留列冲突、重名列、纯数字表头等）会在 CSV 中标明上下文与处理建议。

## 分支 B：明确的 —— 发布 SQL 生成、试跑验表与快照导出（`unknown_terms_publish.py`）

适用场景：已通过分支 A CSV 补全 `english_fragment`，或已明确待新增的 `词根=英文片段` 对。

```sh
# 方式 1：消费填完的 CSV，并同步用合并后词典对原 Excel 试跑 v3 建表校验
python3 scripts/unknown_terms_publish.py \
  --input-csv /tmp/unknown_terms.csv \
  --new-version woar8-20261223-new-roots-v1 \
  --verify-xlsx '/path/to/新表表头.xlsx' \
  --verify-table ods_new_business_daily \
  --sql-out /tmp/publish_woar8_20261223.sql \
  --snapshot-out /tmp/woar8-20261223-snapshot.json

# 方式 2：无需 CSV，直接提交明确词根
python3 scripts/unknown_terms_publish.py \
  --add '验布空差=fabric_inspection_variance' \
  --add '尾货折价=clearance_discount' \
  --new-version woar8-20261223-new-roots-v1 \
  --sql-out /tmp/publish_woar8_20261223.sql \
  --snapshot-out /tmp/woar8-20261223-snapshot.json
```

关键校验与输出保护：
- **防歧义拦截**：默认拦截「可由现有词根直接拼出」的新词（避免后续出现切分歧义），并拦截会导致原 `tables` 已登记表头映射回退为歧义的新词；仅业务确认必须独立成词时才显式传 `--allow-composable`。
- **不可变发布 SQL**：生成的 SQL 内含事务与 `pg_advisory_xact_lock`、基线版本与 SHA-256 摘要前置断言、`pilot_meta.releases` 追加写入、`pilot_meta.woar8_current_roots` 视图切换，以及末尾注释版校验查询与回滚 SQL（`pilot_meta.releases` 挂载 `immutable_release` 触发器，禁止修改或删除，回滚只需切回视图）。
- **闭环验表**：拿到 `--snapshot-out` 后，可在 DBA 尚未执行发布 SQL 前，先传给 **`$ods-ddl-standard`** 的 `--metadata` 离线生成并核对最终建表 DDL。

## 返回格式

汇报扫描或发布 SQL 生成结果：标明基线/目标词典版本、新增词根数、跳过的非入库项、试跑验表结果（如有）、发布 SQL 与离线快照路径，并明确提醒 **发布 SQL 尚未执行，需人工审阅后手动执行**。
