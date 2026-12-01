# 县域兼职岗位时效重排数据与决策约定

业务回执含 `suggest-shifts` 的结果、各阶段来源版本及隔离计数。

## 请求与状态

查询由 `POST /api/suggest-shifts` 或 CLI 的 `suggest-shifts` 命令接收。请求示例位于 `sample_data/request.json`。`at` 是观察时刻，接受带时区 ISO 8601。省略时采用服务器 UTC 当前时间。

每个来源版本为不可变快照。`replace` 全量替换，`delta` 依据 `expected` 指定的上一版本应用记录级修改。`operation=remove` 仅用于增量发布。`effective` 指定生效时间，多次操作同一时点时按提交顺序。撤销将旧版本重新激活，旧的发布活动和回执仍可查询。

`starts`（含）和 `ends`（不含）在版本内部限制单条记录的可见区间。无效区间、错误类型和重复 ID 会隔离。未明确允许部分发布时，存在隔离行会终止整个发布。

请求在同一个 SQLite 读快照内选取所有生效版本。各阶段回执记录直接上游的指纹，指纹由渠道、发布流水、来源内容、上游和当次阶段结果计算。

## 来源与业务规则

| 来源 | 字段（必填，问号为可选） | 使用方式 |
|---|---|---|
| `shift_feasibility` | `county` text, `district` text, `travel_minutes` integer, `allowed` flag, `from_district` text? | 对照县域交通和求职者可工作区间确定可展示的到岗时刻。带 `from_district` 的记录表示两个片区间的换场车程，进入 `transfers` 矩阵；不带该字段的记录保持从求职者出发点到 `district` 的到岗语义。 |
| `county_jobs` | `county` text, `district` text, `employer` text, `sector` text, `pay` decimal, `posted` instant, `start` instant, `finish` instant, `openings` integer | 按到岗窗口、发布日期、结束时间及有效余量筛岗位。 |
| `visit_features` | `employer` text, `last_seen` instant, `attended` integer, `accepted` integer, `verified` flag | 以最近可信观察值调节时薪相关度，低资质或时效更差时降权。 |
| `decline_memory` | `person` text, `job` text, `kind` text, `observed` instant, `expires` instant, `repetitions` integer | 在当前观察时点删除仍生效的明确拒绝，并按历史展示疲劳衰减分数。 |
| `employer_balance` | `kind` text, `target` text, `cap` integer, `distinct_bonus` decimal | 分配雇主和行业上限，按边际新类别收益填补首屏空位。 |
| `shift_board` | `county` text, `terminal` text, `max_cards` integer, `accepting` flag | 当县域终端开放时签发短班名单，岗位上下班时间保留原排班。 |

`shift_chain` 是无独立发布渠道的纯计算阶段，位于 `employer_balance` 与 `shift_board` 之间，换场车程复用 `shift_feasibility` 的已发布快照。请求可选字段：

- `chain_mode`：`single`（默认，保持单班名单行为）或 `chain`（连班模式，首屏签发当天排班 `plans`）。
- `changeover_minutes`：换场最低缓冲分钟数，整数，范围 0–120，默认 15。

连班模式按当天上班时间排序，在雇主平衡后的岗位池内组合排班，每个岗位最多出现一次。对任意两个时间有序的岗位 `A`、`B` 记录换场依据：

- `B.start < A.finish` 为时间重叠（半开区间，准点交接不算重叠），结论 `overlapping_shifts`，不能同排；
- 同片区换场车程按 0 处理；跨片区只接受 `transfers` 中同县、`allowed` 且车程在 0–180 分钟内的核实记录；
- 跨片区车程无法核实时结论为 `transfer_unverified`，不组连班，两班各自以单班推荐（单班到岗仍由出发点到岗视窗保证）；
- 余量 `slack = (B.start - A.finish) - travel_minutes` 小于 `changeover_minutes` 时结论为 `transfer_buffer_too_tight`，不组连班，避免堵车即迟到；
- 余量达标时结论为 `chain_ready`，按时间序取第一个可达标的空闲岗位组连班。

`plans` 逐项含 `kind`（`single`/`chain`）、`jobs`、起止时刻、预计 `earnings`，连班另附完整 `transfer` 换场依据。失效原因同时写入 `reasons`，键为 `前班>后班`。

交通规则经 `shift_feasibility` 新版本发布后，`transfers` 随之变化，余量不足或被撤销核实的连班在新观察时点不再产出；旧版本与旧决策回执不可变，按回执标识回读仍可复现原排班、原 `transfers` 和当时的换场依据。

## 输出

`status=served` 表示已完成裁决。业务空集仍返回一份回执。`result.items` 为按业务顺序选出的对象，`result.reasons` 逐项说明排除或降级。缺失生效版本时返回 `unavailable`，写入遇到过期的 `expected` 返回 HTTP 409。

样例中混入缺字段、空区间和同 ID 上下游冲突。查询使用干净的有效行，隔离内容可通过来源历史回查。
