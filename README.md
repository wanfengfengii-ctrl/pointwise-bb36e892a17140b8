# 溪桥四强赛赛务

溪桥社区乒乓球联赛值班组使用两套本机 HTTP 服务办完一轮四强赛。联赛端持有名单、种子、正式签表、晋级及赛簿。裁判台持有独立的原单、实开及实际赛果。裁判已领用的有效原单可在联赛端断开时执行。

## 运行

使用 Python 3.11 标准库。在两个终端从项目根目录分别启动服务，数据库落在指定路径。两个进程使用同一个本地交接密钥。重启时继续指定各自原库。

```sh
python3 -B -m app.court.service --db court.sqlite --port 8766 --link-key local-league-link
python3 -B -m app.draw.service --db league.sqlite --port 8765 --court http://127.0.0.1:8766 --link-key local-league-link
```

完整回归由物化后的标准入口执行。下列第二条命令从固定样例运行出签、勘误晋级和收场复领，并从实际 HTTP 响应打印场景对照。

```sh
python3 -B check_project.py
python3 -B -m unittest -v tests.test_draw.DrawTests.test_issue_semifinals tests.test_corrections.CorrectionTests.test_swap_live_pair tests.test_book.BookTests.test_restart_reclaims_original_book
```

回归使用临时目录和系统分配的本机端口。提交后失答与暂时断联由测试中的本机转发服务控制。两个业务服务仍执行真实 HTTP 和 SQLite 提交。

## 值班顺序

1. 名单管理员装载 A、B、C、D，编排员冻结顺序 A、C、D、B。每个位置须是本赛事不同的合格选手。
2. 编排员通过快照出签。整数位次 1 对 4 居左，2 对 3 居右，得到 AB 和 CD。正式版关联冻结快照及两个比赛原号。
3. 裁判从联赛端领单。原比赛号、选手显示顺序和台端原单随该场固定。
4. 裁判在台端提交首次实开。首执按原请求号可查，也可同参重投。
5. 编排员用勘误号提交更正。C、A、B、D 只交换签位，原单继续有效。A、B、C、D 改为 AD、BC。换对手时，若受影响场次先实开，勘误冲突。若替换先成立，旧单此后不能首次实开。相关结局查不实时，正式读取仍显示上一确认版。
6. 裁判凭首执报各场实际胜者。记分员核收原回执，两场齐备才生成决赛。换位后若 AB 胜者为 A、CD 胜者为 C，决赛左 C、右 A。
7. 裁判按决赛原号领单、实开和报胜者。决赛确认时半决赛阶段结束。
8. 收场值班员提交封册，三场实开和固定赛果齐备后领册。冠军沿决赛位回指其实际半决赛来源。
9. 换班重开后，值班员可按原封册号复领原内容，裁判可按比赛号或开赛请求号复领首执。

计算只涉及整数序位和准确选手号。半决赛对阵以两名选手认定，签表中的新显示顺序和原单顺序可分别追溯。回执、比赛号和封册号均在赛事 `meet` 内使用。所有业务请求都带 `meet`。POST 参数为 UTF-8 JSON 对象，GET 参数为查询参数。JSON 结果中的 `players` 和 `order` 是有序数组。

## 联赛端

| 方法和路径 | 额外参数 | 结果 |
|---|---|---|
| POST `/roster/initialize` | 无 | 首次装载样例。返回 `initialized`，重跑保留资格、名称和删除记录。 |
| GET `/roster/entrant` | `entrant` | 当前选手资料。 |
| POST `/roster/entrant` | `entrant`，可选 `name` 和 `eligible` | 更新现有选手资料，已冻结顺序保持原样。 |
| POST `/roster/remove` | `entrant` | 删除名单条目。 |
| POST `/seed` | `order` | 返回 `snapshot` 整数及冻结顺序。 |
| GET `/seeds` | 无 | 按快照号列出本赛事快照。 |
| POST `/publish` | `snapshot` | 用本赛事快照生成初版。 |
| GET `/draw` | 无 | 读取当前正式版。`claims` 按左右位列出 `match`、`players` 和 `ticket_players`。 |
| POST `/ticket` | `match` | 领当前正式半决赛或已确认决赛的原单，返回 `ticket`、`players` 和 `origins`。被替换的原号不能再领用。 |
| POST `/correct` | `number`、`order` | 返回勘误结局。`confirmed` 带该次确认的 `draw`，`conflict` 带阻止替换的实开首执，`pending` 等待原号重投。 |
| GET `/correction` | `number` | 读取已保存的结局。 |
| POST `/final` | `receipts`，可为空或只交已取得的赛果回执 | 验收台端赛果。齐备后返回 `match`、`players`、`origins` 和正式修订号，否则返回等待。 |
| GET `/final` | 无 | 读取已确认决赛。 |
| POST `/close` | `request_id` | 证据齐全时固定赛簿和封册首执。等待时返回 `missing`，原请求可续办。 |
| GET `/book` | `book` | 复领固定赛簿。 |
| GET `/book/match` | `book`、`match` | 按册内原比赛号取回出场、实开和赛果记录。 |

## 裁判台

| 方法和路径 | 额外参数 | 结果 |
|---|---|---|
| GET `/ticket` | `match` | 读取台端已持有的历史原单。 |
| POST `/start` | `request_id`、`match`、`ticket`、`players` | 保存首次实开并返回原首执。`players` 使用原单上的顺序。 |
| GET `/start` | `match` | 按实际比赛号读取首执。 |
| GET `/start/by-request` | `request_id` | 按原请求号读取首执。 |
| POST `/result` | `match`、`start_receipt`、`winner` | 固定胜者并返回含 `receipt` 的完整赛果对象。原样交给联赛端 `/final`。 |
| GET `/result` | `match` | 读取固定赛果。 |
| GET `/match` | `match` | 返回该号的 `ticket`、`start` 和 `result`，缺项为 `null`。 |

内部交接入口在本机端口上使用 `X-Link-Key`，供联赛端发送正式发单依据和勘误裁定。台端持久保存原单及裁定，联赛端持久保存待查和正式结局。正式发布、晋级确认和封册各自与对应的联赛状态一起提交。

400 表示输入形状或种子无效，404 表示无对应原件，409 表示业务冲突，202 表示待查或待齐，503 表示当前无法交付相关请求。普通错误包含 `error` 和 `message`。勘误冲突的 POST 响应包含保存的业务结局，GET 以 200 读取。同一勘误号或开赛请求号异参返回 `request_mismatch`。赛果同参重投返回原回执，易主返回 `result_conflict`。决赛确认后新种子勘误返回 `semifinals_closed`，已登记的勘误仍可复领。封册同号返回原件，另号封册返回 `already_sealed`。
