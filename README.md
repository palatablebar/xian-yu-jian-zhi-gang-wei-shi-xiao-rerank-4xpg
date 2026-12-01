> 本地环境准备见 [RUNNING.md](RUNNING.md)。当前执行环境不提供 Docker，不要先尝试 `docker compose`。

# 县域兼职岗位时效重排

居民端根据到岗视窗、职位可信度和拒绝互动维护短班首屏。工程接收县域求职者的短班次岗位推荐请求，生成含到岗可行性与行业分布的短班次首屏名单。

## 启动与演示

```sh
docker compose up -d --build --wait
docker compose exec -T app python -m shiftfirst.cli demo
docker compose exec -T app python -m pytest -q
```

`demo` 顺序展示当前结果、发布变更、更新后的结果、撤销后的恢复以及脏数据退化。演示使用临时库，服务数据留在 Compose 卷。`docker compose down` 后可再次启动并查询已有回执。连班演示额外回放一次交通规则更新：跨片区换场车程上调后，余量不达标的连班退出首屏、两班回到单班，撤销后恢复；新旧决策都保留可回读的回执与换场依据。

## 连班模式

请求带 `"chain_mode": "chain"`（默认 `single`）即进入连班模式，首屏 `result.plans` 给出当天排班，每项是 `single` 或 `chain`，连班附带 `transfer` 换场依据（间隔、核实车程、余量、缓冲）。`changeover_minutes` 可覆盖默认 15 分钟的最低换场缓冲。时间重叠的两班不会同排；跨片区车程无法核实（`transfer_unverified`）或余量不足（`transfer_buffer_too_tight`）时不组连班，两班各自以单班推荐。样例见 `sample_data/chain_request.json`：

```sh
docker compose exec -T app python -m shiftfirst.cli suggest-shifts --input sample_data/chain_request.json
```

## 查询及版本操作

```sh
curl -sS http://127.0.0.1:18429/health
curl -sS http://127.0.0.1:18429/api/suggest-shifts -H 'Content-Type: application/json' --data-binary @sample_data/request.json
docker compose exec -T app python -m shiftfirst.cli suggest-shifts --input sample_data/degraded.json
docker compose exec -T app python -m shiftfirst.cli history county_jobs
```

API 规格在 `/openapi.json`，交互文档在 `/docs`。版本发布和撤销文件位于 `sample_data/`，通过 `publish county_jobs sample_data/publish.json` 或 `rollback county_jobs sample_data/rollback.json` 提交。演示文件是固定日期的业务回放，查询换版后的情况要把请求的 `at` 改为相应生效时点。`review county_jobs sample_data/publish.json` 可在发布前查看实际变更行、隔离记录，以及每个属性的前后分布。`receipt <标识>` 按标识回查审计回执。

服务默认绑定到本机。接入共享环境时由调用方提供身份认证，并限制发布、撤销和回执读取权限。

`POST /api/channels/{channel}/browse` 可按当前有效版本、时间和字段检查来源记录。文本与布尔输入直接按字段名精确检索，数值和时间使用 `_minimum` 或 `_maximum`，列表用 `_has`。可配合 `limit`、`offset` 或上一页返回的 `next_after_id`。该接口面向维护者。

[字段与版本约定](docs/SPEC.md)
