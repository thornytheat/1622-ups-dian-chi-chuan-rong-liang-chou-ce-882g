# 服务接口

`GET /api/plan?capacity=12` 返回默认快照下的完整方案。`POST /api/plan` 支持提交本地记录，`packet` 内仅含 `observations` 和 `outcomes` 列表。

`GET /api/summary` 返回简读版。`GET /api/decisions/<case_id>` 回读对应测量与标准化特征。`GET /api/compare?capacity=12&against=0` 显示两档额度的逐单状态变更。

以下模块证据可通过 `/api/modules/` 下的相同名称访问。

- `string_inventory`
- `discharge_signature`
- `capacity_discriminant`
- `bank_validation`
- `rack_covariates`
- `redundancy_window`

`GET /api/decisions.csv` 导出本次候选。`POST /api/releases` 接受规划请求的原参数及 `expected_generation`、`run_id`。重试同一个运行标识返回原版本，试图用过期版本登记其他方案返回 409。

## 同档排单

`GET /api/modules/bank_validation` 与 `GET /api/plan` 的 `tier_order` 字段给出两段证据：

- `selection`：挑排法用的校准段回执（`receipt_cutoff` 是最后可见回执日）、各段选中的排法与回放前的档内比例；
- `replay`：独立回放的封账日 `seal_day`、可见/封账后留到下一班的回执数，以及各段原顺序与新排法把弱串排在前面的比例、是否采用；
- `applied`：实际生效的段及其排法。单张工单的 `tier` 为校准后的精确档位，`tier_key` 为档内比较值（越小越前）。
