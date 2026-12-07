# 公共电梯定期检验记录的操作演示

在工程根目录对新库运行 `python3 -m service --db state/demo.sqlite3 demo`。输出逐步列出结构化响应。使用 `python3 -m service actions` 获取其余操作，`verify-elevator-certificate` 是一个可单独调用的业务入口。按下表准备前置状态后，再执行该动作。

| 步骤 | 动作 | 核对字段或状态 |
| --- | --- | --- |
| 1 | `stage-inspection-corrections` | `accepted`、`rejected` |
| 2 | `review-quarantine` | `next_after_ordinal` |
| 3 | `publish-inspection-register` | `revision`、`epoch` |
| 4 | `verify-elevator-certificate` | `outcome`、`match_ids` |
| 5 | `issue-inspection-citation` | `outcome`、`revision`、`match_ids` |
| 6 | `post-notice` | `notice_epoch` |
| 7 | `verify-elevator-certificate` | `outcome`、`match_ids` |
| 8 | `close-notice` | `notice_epoch` |
| 9 | `stage-inspection-corrections` | `accepted`、`rejected` |
| 10 | `publish-inspection-register` | HTTP 409 |
| 11 | `publish-inspection-register` | `revision`、`epoch` |
| 12 | `verify-elevator-certificate` | `outcome`、`match_ids` |
| 13 | `show-certificate-timeline` | `intervals` |
| 14 | `restore-inspection-register` | `epoch` |
| 15 | `verify-elevator-certificate` | `outcome`、`match_ids`、`notice_epoch` |
