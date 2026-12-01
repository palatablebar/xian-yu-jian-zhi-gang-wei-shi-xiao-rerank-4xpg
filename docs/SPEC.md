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
| `shift_feasibility` | `county` text, `district` text, `travel_minutes` integer, `allowed` flag | 对照县域交通和求职者可工作区间确定可展示的到岗时刻。 |
| `county_jobs` | `county` text, `district` text, `employer` text, `sector` text, `pay` decimal, `posted` instant, `start` instant, `finish` instant, `openings` integer | 按到岗窗口、发布日期、结束时间及有效余量筛岗位。 |
| `visit_features` | `employer` text, `last_seen` instant, `attended` integer, `accepted` integer, `verified` flag | 以最近可信观察值调节时薪相关度，低资质或时效更差时降权。 |
| `decline_memory` | `person` text, `job` text, `kind` text, `observed` instant, `expires` instant, `repetitions` integer | 在当前观察时点删除仍生效的明确拒绝，并按历史展示疲劳衰减分数。 |
| `employer_balance` | `kind` text, `target` text, `cap` integer, `distinct_bonus` decimal | 分配雇主和行业上限，按边际新类别收益填补首屏空位。 |
| `shift_board` | `county` text, `terminal` text, `max_cards` integer, `accepting` flag | 当县域终端开放时签发短班名单，岗位上下班时间保留原排班。 |

## 输出

`status=served` 表示已完成裁决。业务空集仍返回一份回执。`result.items` 为按业务顺序选出的对象，`result.reasons` 逐项说明排除或降级。缺失生效版本时返回 `unavailable`，写入遇到过期的 `expected` 返回 HTTP 409。

样例中混入缺字段、空区间和同 ID 上下游冲突。查询使用干净的有效行，隔离内容可通过来源历史回查。
