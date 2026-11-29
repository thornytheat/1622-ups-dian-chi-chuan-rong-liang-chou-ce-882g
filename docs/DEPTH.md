# 模块与边界验证

所属领域 AI/ML，子方向 传统ML。

## 功能模块

| 序号 | 模块 | 职责 | 实现 | 测试 |
| --- | --- | --- | --- | --- |
| M1 | string_inventory | 单据接入与时点裁决 | `src/stringproof/string_inventory/service.py` | `tests/test_string_inventory.py` |
| M2 | discharge_signature | 业务特征与时点档案 | `src/stringproof/discharge_signature/service.py` | `tests/test_discharge_signature.py` |
| M3 | capacity_discriminant | 训练、估计与基线 | `src/stringproof/capacity_discriminant/service.py` | `tests/test_capacity_discriminant.py` |
| M4 | bank_validation | 时间回放与核验 | `src/stringproof/bank_validation/service.py` | `tests/test_bank_validation.py` |
| M5 | rack_covariates | 群组偏移与可信分派 | `src/stringproof/rack_covariates/service.py` | `tests/test_rack_covariates.py` |
| M6 | redundancy_window | 业务锁与资源分派 | `src/stringproof/redundancy_window/service.py` | `tests/test_redundancy_window.py` |
| M7 | power_ticket | 逐单证据与资源守恒 | `src/stringproof/power_ticket/service.py` | `tests/test_power_ticket.py` |
| M8 | test_book | 版本登记与追溯 | `src/stringproof/test_book/service.py` | `tests/test_test_book.py` |

## 易错边界

| 用例 | 业务后果 | 处理位置 | 验证位置 |
| --- | --- | --- | --- |
| TRAP-14 | 同版本异值隔离，较旧修订不能复活 | `src/stringproof/string_inventory/service.py` | `tests/test_string_inventory.py::test_conflicting_revision_is_quarantined` |
| TRAP-19 | 业务锁优先，未获准的单据不消耗资源 | `src/stringproof/redundancy_window/service.py` | `tests/test_redundancy_window.py::test_prohibited_entries_never_spend` |
| TRAP-26 | 使用过期版本登记被拒，保留前次结果 | `src/stringproof/test_book/service.py` | `tests/test_test_book.py::test_stale_generation_keeps_prior` |
| TRAP-32 | 零方差业务特征仍有有界尺度 | `src/stringproof/discharge_signature/service.py` | `tests/test_discharge_signature.py::test_zero_variance_uses_unit_scale` |
| TRAP-42 | 训练冻结后到达的单据或回执不会回填 | `src/stringproof/discharge_signature/service.py` | `tests/test_discharge_signature.py::test_future_and_late_measurements_do_not_fit` |
| TRAP-43 | 训练与独立回放的单据按时段隔离 | `src/stringproof/bank_validation/service.py` | `tests/test_bank_validation.py::test_holdout_separates_ordered_periods` |
| TRAP-44 | 稀疏或常量参考出现越界值时拦住自动分派 | `src/stringproof/rack_covariates/service.py` | `tests/test_rack_covariates.py::test_constant_distribution_detects_outside` |
| TRAP-53 | 同批重排仍得到相同证据和决策 | `src/stringproof/power_ticket/service.py` | `tests/test_power_ticket.py::test_report_is_permutation_invariant` |
| TRAP-54 | 单笔推理与合并调用的结果一致 | `src/stringproof/capacity_discriminant/service.py` | `tests/test_capacity_discriminant.py::test_score_is_batch_invariant` |
| TRAP-61 | 同档排法只由独立回放决定；挑排法的回执不进回放，封账后的回执留到下一班 | `src/stringproof/bank_validation/ordering.py` | `tests/test_tier_ordering.py::test_plan_exposes_separate_selection_and_sealed_replay_evidence` |
| TRAP-62 | 回放凑不出同档一弱一正常或比例未严格提升时沿用原顺序 | `src/stringproof/bank_validation/ordering.py` | `tests/test_tier_ordering.py::test_replay_share_must_strictly_beat_original_order` |
| TRAP-63 | 只调相邻的同段同档单据，舍入误差不会把不同档并到一起 | `src/stringproof/redundancy_window/service.py` | `tests/test_tier_ordering.py::test_exact_tiers_are_never_rounded_together` |
