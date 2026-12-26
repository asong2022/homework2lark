# Phase 1 Acceptance Criteria

## AC-001 合法图片上传

**Given** 教师选择可解码且未超过限制的 JPG/JPEG/PNG，**When** 上传，**Then** API 返回 201、公共 asset ID、显示尺寸、hash、MIME 和 content URL。

## AC-002 原始文件不可变

**Given** SourceAsset 已保存，**When** 完成裁图、OCR、修订和发布，**Then** 原图 bytes、storage key 与 SHA-256 不变，crop 使用独立 key。

## AC-003 Agent 人工框题与上下文恢复

**Given** 已上传服务器图片，**When** 教师在对话中选题且 Agent 提交一个或多个完整框区，**Then** FastAPI 持久化裁图并返回稳定 public problem IDs；重读来源页时已有题目不丢失。

## AC-004 坐标验证与裁图

**Given** 合法 normalized bbox，**When** 创建 region，**Then** 后端转换为绑定 EXIF 显示尺寸的 pixel bbox 并生成正确 PNG crop；越界、非有限或过小请求失败且 source 保留。

## AC-005 生产 OCR 配置

**Given** 默认配置，**When** API 组合 OCR Provider，**Then** 使用 `paddleocr_vl_api` / `PaddleOCR-VL-1.6`；生产配置不接受 `fake`，缺 Token 返回明确配置错误。

普通测试使用测试目录内注入的 stub 和可注入 HTTP transport；它们不进入生产包或教师配置。真实云端测试只在显式授权环境下运行。

## AC-006 OCR 运行持久化

**Given** 一次 OCR 请求，**When** 成功、失败或超时，**Then** 保存 Provider、model/version、raw response 或安全错误、标准文本、blocks、状态和时间；source/region/crop 保留。

## AC-007 人工修订立即成为当前版本

**Given** 非空教师确认文本与真实 `recognitionSource`，**When** 保存，**Then** 新增递增 `ProblemRevision` 并立即更新当前修订，无需第二次审核。`ocr` 必须引用本区域真实成功运行，`ai_vision/teacher` 可无 OCR；任何显式引用都须有效，不创建占位运行。

## AC-008 修订不覆盖 OCR

**Given** OCR 文本与教师修订不同，**When** 保存修订，**Then** OCRRun 的文本和 raw response 逐值不变。

## AC-009 重复 OCR 与修订追加历史

**Given** 已有 OCRRun/revision，**When** 重试 OCR 或再次保存修订，**Then** 创建新 run/version，旧记录和当前修订依据不被覆盖。

## AC-010 无当前修订拒绝发布

**Given** `ProblemAsset.current_revision_id` 为空或指向无效/空修订，**When** 发布，**Then** 返回 409 `problem_not_publishable`，不写飞书。

## AC-011 有效当前修订可以发布

**Given** 当前修订非空且 source、region、crop 与声明的识别依据完整，**When** 明确发布，**Then** 幂等同步飞书，不读取审核状态或审核时间，不要求 AI/教师修订先调用 OCR；未知 Base 手改在任何远端修改前报内容冲突。

## AC-012 problemId 完整重读

**Given** 已完成 OCR 和修订，**When** 按 problemId 读取，**Then** 返回 source、region、选定/最新 OCR、当前修订、全部 OCR/修订历史、publication 与 lineage；不返回 `status/review/reviewedAt/statusHistory/futureReuseEligible`。

## AC-013 数据迁移保全

**Given** 0004 数据库已包含 source、region、OCR、revision、旧题目聚合和 publication，**When** 升级 0005，**Then** 业务记录数量、公开 problem ID、当前修订和发布远端指针保持不变，旧审核表退出运行时 Schema。

**Given** 既有 OCR 修订，**When** 升级 0006，**Then** 旧识别引用与 ID 保留、来源回填为 `ocr`，AI/教师新修订可空引用；存在非 OCR 修订时拒绝有损降级，而不是删除或伪造证据。

## AC-014 飞书字段收敛

**Given** 发布到现有 Base，**When** 生成 payload，**Then** 写入 `系统题目ID` 与 `本地修订版本`，不要求或写入 `已审核时间/审核状态/是否待复核`。

## AC-015 OCR 失败可恢复

**Given** Provider 不可用或超时，**When** OCR 失败，**Then** 失败 run 持久化并返回稳定中文错误；再次调用只追加新 run，不要求重新上传或框题。

## AC-016 自动化质量门

**Given** 新检出仓库及已安装依赖，**When** 执行项目检查，**Then** 后端 Ruff/format/mypy/pytest、Alembic、OpenAPI 快照和 Skill 全量测试全部通过。

## AC-017 隐私与日志

**Given** 任意成功或失败路径，**When** 检查日志和错误响应，**Then** 不含完整图片、OCR/修订/学生文本、Token、CLI stderr、SQL 参数或绝对私有路径。

## AC-018 夸克错题本首次基线

**Given** 教师第一次连接已有历史题目的夸克扫描王错题本，**When** 执行 `baseline`，**Then** 只读取并本地记录当前题目 ID 为 `baseline_excluded`，下载 0 张图片，创建 0 个 SourceAsset、ProblemAsset 和 Base 记录；重复执行不访问远端且不改变结果。

## AC-019 夸克错题本只发现新增题

**Given** 首次基线已经完成，**When** 后续 `sync` 看见基线中不存在的题目 ID，**Then** 只把新 ID 追加为 `pending`，不下载图片、不调用 OCR、不写飞书；既有 `baseline_excluded/imported/ignored` 状态保持不变。

## AC-020 教师选择后复用单题入口

**Given** 一个 `pending` 题目且教师明确选择导入，**When** 执行 `import`，**Then** 仅下载该题原图到临时文件，复用 `single` 入口创建本地题目资产，成功后状态改为 `imported` 并保存公共 `problemId`，临时文件被删除；重复导入返回同一 `problemId` 且不再访问远端。

## AC-021 夸克状态与凭证最小化

**Given** 任意成功或失败路径，**When** 检查状态文件、命令输出和错误信息，**Then** 只包含安全 ID、时间、状态和公共 `problemId`，不含 `QK_UT/QK_KP`、Cookie、题干、图片 URL、图片字节或学生身份。状态文件使用原子替换；远端下载失败不改变原状态，若本地题目已创建但状态落盘失败，错误返回安全的 `questionId + problemId` 供恢复。

## AC-022 夸克新增题整批授权

**Given** 已建立基线且教师说“新增/收录今天或本次的夸克错题”，**When** 执行 `collect-new`，**Then** 一次读取远端目录，将未见 ID 先保存为 `pending`，再直接导入当前全部 pending（包括之前只查看留下的题），不再逐题询问；`baseline_excluded/ignored/imported` 不变。没有 pending 时下载和建题均为 0；批量后续题失败时前面成功题保持 `imported`，其余保持 `pending`。

**Given** 教师只说“查看/列出/有多少新增题”，**When** 执行只读路由，**Then** 仅运行 `sync/status`，不下载图片、不创建题目、不写飞书。

## AC-023 普通多图续跑

**Given** 1～20 张 `single/chat` 图片中有一项失败，**When** 用同一输入和私有状态重试，**Then** 已创建项返回 `no_change`，只补失败或未执行项，状态与 session 不泄露绝对路径、题干、学生身份或凭证；人工框题入口仍可独立使用。

## AC-024 表格题完整性

**Given** 题目包含合并表头、单位、空白格或脚注，**When** 整理题目，**Then** 完整裁图与文本保留这些解题条件；关键单元格看不清时标记 `[?]` 并停止发布与变式生成，不猜数。

## AC-025 可选题图缩放

**Given** 教师明确要求将练习纸题图缩小到 70%，**When** 生成个人或班级练习纸，**Then** v2 manifest 传递 `layout.imageScalePercent=70`，仅缩放原有图片上限且不拉伸放大，文字与自然分页不变；默认不写 `layout`。

## 补充质量标准

- 首用、Windows 默认启动和重复准备都核对同一套迁移/API 身份与健康规则；数据库只准备模式不启动新服务，已匹配服务被复用，未知端口不被终止或迁移。
- 原题 CLI 仅暴露有效读取和校验动作；退役的同行变式写入、附图、读取及重复迁移命令在参数解析阶段拒绝，不能触发 Base 访问。
- 当前安装与贡献文档不要求已删除的 Web/JavaScript workspace；历史 Proposal 不充当当前安装步骤。

- Provider raw NumPy 值必须可 JSON 序列化。
- 文件/数据库补偿只删除本次失败步骤写入的文件，不删除既有 source/crop。
- FastAPI OpenAPI 与提交的快照保持一致。
- doctor、Skill 安装包验证及隐私扫描通过；CI 重建包应与已提交包字节一致。
- `manual + frame` 只承担上传与框题，不隐式调用 OCR、修订或发布。
- 夸克错题本入口依赖非公开接口，接口变化时安全失败并保留本地状态，不回退为全量历史导入。
