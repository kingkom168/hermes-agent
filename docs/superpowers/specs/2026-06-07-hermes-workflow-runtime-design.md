# Hermes Workflow Runtime 总体执行方案

## 背景

当前 `F:\Project\Learn&practice\dailyreport` 已经跑通两条业务流程：

- `dailyreport.photo-record`：工作照片和设备铭牌照片 -> 本地 CSV -> 飞书多维表格 -> 铭牌附件。
- `dailyreport.text-log`：每日工作简述 -> 结构化巡检日志 -> 飞书文档。

这两条流程只是当前业务的起点。后续还会增加新的工作流，因此不能把 Hermes 改造成 dailyreport 专用机器人，也不能依赖当前 shell 工作目录临时切换到 dailyreport。Hermes 应该作为通用工作流平台，dailyreport 是其中一个业务 namespace。

## 目标

建立一套 Hermes 可复用的工作流运行框架，让未来工作流可以通过统一接口注册、触发、预检、执行、恢复和验证。

第一阶段以 dailyreport 的两条现有流程作为落地样板：

- 支持单独运行图片表格流程。
- 支持单独运行文字文档流程。
- 支持组合运行当天日报流程。
- 支持微信消息和图片作为输入来源。
- 避免重复创建飞书记录或重复追加飞书文档。
- 避免出现飞书已写入但本地状态未更新的半完成状态。

## 非目标

- 不把 Hermes 的全局工作目录固定为 dailyreport。
- 不把所有业务逻辑写死到 gateway 或 Hermes 核心大文件中。
- 不在第一阶段做完全自动的“收到照片立即处理”。
- 不重写现有飞书 CLI 能力。
- 不把 dailyreport 的两个现有流程强行合并成一个不可拆分的大流程。

## 总体架构

```text
Hermes Gateway / CLI / Cron / Webhook
        |
        v
Workflow Router
        |
        v
Workflow Runtime
        |
        v
Workflow Registry
        |
        v
Workflow Implementations
  - dailyreport.photo-record
  - dailyreport.text-log
  - dailyreport.today
  - future.workflow-x
```

### Workflow Router

负责判断输入事件应该交给哪个工作流。输入事件可以来自：

- CLI slash command。
- 微信 gateway 消息。
- 定时任务。
- Webhook/API。

路由依据包括：

- 触发词，例如 `处理照片`、`整理今天日志`、`处理今天日报`。
- 消息类型，例如文本、图片、语音、附件。
- 来源用户或群聊。
- 配置中的 workflow triggers。

### Workflow Runtime

负责所有工作流共有的执行生命周期：

1. 获取运行锁。
2. 创建 run ledger。
3. 执行 preflight。
4. 收集输入。
5. 生成执行计划。
6. 执行业务动作。
7. 写入本地状态。
8. 读回验证。
9. 释放运行锁。
10. 输出结构化报告。

Runtime 不理解具体业务字段，只负责一致性、恢复、日志和错误边界。

### Workflow Registry

保存可用工作流定义。每条工作流至少包含：

- `id`：如 `dailyreport.photo-record`。
- `namespace`：如 `dailyreport`。
- `description`。
- `root`。
- `triggers`。
- `input_types`。
- `outputs`。
- `handler`。

### Workflow Implementation

具体业务工作流实现统一接口：

```text
match(event) -> bool
preflight(context) -> PreflightResult
collect_inputs(context) -> Inputs
plan(inputs) -> ExecutionPlan
execute(plan) -> ExecutionResult
verify(result) -> VerificationResult
resume(run_id) -> ResumeResult
```

## 配置规划

使用统一配置结构，而不是 hardcode dailyreport。

```yaml
workflows:
  dailyreport:
    root: F:\Project\Learn&practice\dailyreport
    photo-record:
      enabled: true
      triggers:
        phrases:
          - 处理照片
          - 同步设备照片
        media_types:
          - photo
      paths:
        photo_dir: photo
        inbox_dir: inbox
        runs_dir: runs/photo
        records_csv: device_daily_records.csv
        manifest_csv: processed_photo_manifest.csv
      lark:
        base_token: XWvlbJ1VMa23HJsTRqzcctgnnWh
        table_id: tbl4NnWpAqlZJ9QW

    text-log:
      enabled: true
      triggers:
        phrases:
          - 整理今天日志
          - 整理工作日志
        media_types:
          - text
      paths:
        inbox_dir: inbox
        runs_dir: runs/text
        text_manifest: processed_text_manifest.csv
      lark:
        doc_token: QtFCdt0FSoqh5IxbTVmce6k5nNe

    today:
      enabled: true
      triggers:
        phrases:
          - 处理今天日报
          - 生成今天日报
      composed_of:
        - dailyreport.photo-record
        - dailyreport.text-log
```

## Dailyreport 工作区规划

```text
dailyreport/
  photo/
    正式进入图片表格流程的照片

  inbox/
    weixin/
      2026-06-07/
        images/
        texts/
        manifest.csv

  runs/
    photo/
      20260607-093000/
        preflight.json
        detected_photos.json
        extracted_devices.json
        execution_plan.json
        feishu_base_result.json
        local_csv_result.json
        verification.json

    text/
      20260607-093500/
        preflight.json
        source_text.json
        drafted_log.xml
        feishu_doc_result.json
        verification.json

  device_daily_records.csv
  processed_photo_manifest.csv
  processed_text_manifest.csv
  daily_inspection_log_doc.txt
```

## 工作流 1：dailyreport.photo-record

### 输入

- 微信收到的照片，先进入 `inbox/weixin/<date>/images/`。
- 已确认进入流程的图片，进入 `photo/`。
- `processed_photo_manifest.csv` 用于判断哪些照片已经处理。

### 执行步骤

1. preflight：
   - `root` 存在。
   - `photo`、`inbox`、`runs/photo` 可读写。
   - `device_daily_records.csv` 可读写。
   - `processed_photo_manifest.csv` 可读写。
   - `lark-cli` user 授权有效。
   - 飞书 Base 字段可读。
2. 扫描新增照片。
3. 生成联系图。
4. 使用 Hermes 当前模型识别照片角色和铭牌字段。
5. 配对现场照和铭牌照。
6. 根据 `设备编号`、`铭牌照片文件名`、本地 manifest、飞书记录做幂等检查。
7. 如 `设备名称` 单选字段缺少必要选项，生成字段更新计划并明确执行。
8. 创建飞书 Base 记录。
9. 上传铭牌照片附件。
10. 更新本地 CSV。
11. 写入 record_id 映射文件。
12. 读回飞书记录和附件。
13. 核对照片目录数量与 manifest 数量。

### 幂等键

- `照片文件名`
- `铭牌照片文件名`
- `设备编号`
- `record_id`

## 工作流 2：dailyreport.text-log

### 输入

- 微信发送的每日工作简述。
- 可选的当天上下文，例如相关照片处理结果。

### 执行步骤

1. preflight：
   - `root`、`inbox`、`runs/text` 可读写。
   - `processed_text_manifest.csv` 可读写。
   - 飞书 Doc user 授权有效。
2. 收集当天未处理文字。
3. 标准化日期。
4. 保留事实，整理为巡检日志结构。
5. 提取待办项。
6. 生成飞书 Doc XML。
7. 检查同一天同一段文字是否已经追加。
8. 追加到飞书文档。
9. 读回验证日期、地点、关键事项、待办项。
10. 写入 `processed_text_manifest.csv`。

### 幂等键

- 微信消息 ID。
- 原始文字 hash。
- 标准化日期。
- 飞书文档追加 run_id。

## 工作流 3：dailyreport.today

`dailyreport.today` 是组合调度器，不直接做业务。

执行逻辑：

```text
如果有新照片 -> 调用 dailyreport.photo-record
如果有新文字 -> 调用 dailyreport.text-log
如果两者都有 -> 分别执行，分别验证，合并回复
如果都没有 -> 回复无待处理内容
```

任一子流程失败，不应抹掉另一个子流程的成功结果。最终报告按子流程分区输出。

## 微信接入规划

### 第一阶段触发方式

不做“收到一张图立刻处理”。先采用明确触发词：

```text
处理照片
整理今天日志
处理今天日报
查看日报状态
```

微信接收规则：

- 图片消息保存到 `inbox/weixin/<date>/images/`。
- 文本消息保存到 `inbox/weixin/<date>/texts/`。
- 触发词触发 router，router 调用对应 workflow。

### 后续自动化

在手动触发稳定后，再增加：

- 收到照片后延迟 60 秒自动处理。
- 每日固定时间扫描 inbox。
- 失败自动提醒并支持 `resume run_id`。

## CLI / Gateway 命令规划

第一阶段支持：

```text
/workflow status
/workflow run dailyreport.photo-record
/workflow run dailyreport.text-log
/workflow run dailyreport.today

/dailyreport status
/dailyreport photos
/dailyreport text
/dailyreport today
```

`/dailyreport *` 是便捷别名，内部仍走通用 workflow runtime。

## 错误处理策略

### 预检失败

预检失败时停止，不写飞书、不改本地状态。

示例：

```text
dailyreport.photo-record preflight failed:
- processed_photo_manifest.csv not writable
- lark-cli user authorization missing base:record:create
```

### 远端成功、本地失败

如果飞书创建成功但本地写入失败：

- run ledger 必须保存飞书 `record_id`。
- 下一次执行先进入 resume。
- 不重新创建飞书记录。
- 只补本地状态并验证。

### 本地成功、远端失败

如果本地已经写入但飞书失败：

- 标记 run 为 `remote_failed`。
- 下次 resume 时补飞书。
- 如本地 manifest 已标记已处理但飞书无记录，报告不一致并进入修复路径。

## 测试计划

### 单元测试

- workflow registry 注册和查找。
- router 根据触发词选择 workflow。
- preflight 对不可写文件、缺失授权、缺失目录的判断。
- photo manifest 新增照片识别。
- text manifest 重复文字识别。
- run ledger resume 逻辑。

### 集成测试

- 使用临时目录模拟 dailyreport root。
- 使用 fake Lark client 模拟 Base 和 Doc。
- 验证 photo workflow 不重复创建记录。
- 验证 text workflow 不重复追加文档。
- 验证 today workflow 在只有图片、只有文字、两者都有、两者都没有时行为正确。

### 手工验收

1. 微信发送两张照片和一句 `处理照片`。
2. 观察图片保存到 inbox。
3. 观察 workflow 创建 run ledger。
4. 确认飞书 Base 新增记录和附件。
5. 确认本地 CSV 更新。
6. 再次运行，确认不会重复创建。
7. 微信发送工作简述和 `整理今天日志`。
8. 确认飞书 Doc 追加内容。
9. 再次运行，确认不会重复追加。

## 分阶段落地

### Phase 1：通用骨架和 CLI 入口

- 新增 workflow registry/runtime/router。
- 新增 dailyreport 两条 workflow 的最小实现。
- 支持 `/workflow run ...` 和 `/dailyreport ...`。
- 使用本地文件夹作为输入，不接微信自动保存。

### Phase 2：微信 inbox

- Gateway 收到图片和文本后，按配置保存到 workflow inbox。
- 接入点先调查现有 gateway hook / builtin hook / 平台扩展机制；只有在没有可用扩展点且用户确认后，才考虑修改具体平台实现。
- 触发词调用 workflow runtime。
- 微信回复结构化执行结果。

### Phase 3：恢复和自动化增强

- 完整 resume 命令。
- 定时扫描 inbox。
- 失败重试。
- 更细的 run 报告。

### Phase 4：新增更多业务工作流

- 按统一接口增加新的 workflow。
- 不修改 Hermes 核心大文件。
- 每个 workflow 有独立配置、状态和测试。

## 关键决策

1. Hermes 是通用工作流平台，dailyreport 是业务 namespace。
2. dailyreport 的图片和文字是两条独立 workflow。
3. `dailyreport.today` 只是组合调度器。
4. 所有 workflow 都必须 preflight 后才能执行写入。
5. 所有写入都必须有 run ledger 支持恢复。
6. 微信入口先做明确触发词，再做自动处理。
7. 新工作流通过注册接口增加，不改核心调度逻辑。
