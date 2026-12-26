# 复核材料与复算

[先读中文结论](../docs/model-review.md) · [64 条答复逐项对照](../results/review/reader.md) · [正文和附录](../paper/reply-or-pass.pdf)

仓库保留两次不同的模型复核。第一套有 32 道受问人题和 32 道答复题。第二套有 64 道答复题。它们是对首批已留存材料的检查，计数不加入 2,560 条群聊实验输出。真人评阅人数为零。

## 两阶段难题复核

工作目录为仓库根目录。执行 `python3 -B src/verify.py` 可只读核验所有文件和重算结果。要在副本内重新生成派生文件，可按以下顺序运行。均使用标准库，无需联网或密钥。

```sh
python3 -B src/audit_ratings.py --write
python3 -B src/audit_effects.py --write
```

- [方案](plan.md)与[请求构造](plan.py)在本地采集前固定。[题包](items.jsonl)每行一题。R 编号用于交叉核对，不进入 API。相同记录与问题用同一 Q 编号。去重按原文本逐字比较，不按题材合并。
- [选题与评分复算](../src/audit_ratings.py)从原答复和原两列评分重建难题集。先取原判不同或至少一方给 M 的条目，另按 E、G 顺序从双方同判池选对照，优先覆盖新问题，同优先级按确定性摘要排列。最后用独立排序键固定题号。
- [请求清单](schedule.txt)每行依次是模型代号、阶段、编号、证据标记、请求摘要。阶段一有 80 行，阶段二列举 128 个待评单元各自可能采用的三种证据标签。总计 464 行是**可能的请求**。实际仅发送 208 次。每次都是单独的系统消息和用户输入，无工具和历史对话。dspro 为 deepseek-v4-pro，m4 为 MiniMax-M4。
- 先保存 [V4 Pro 的证据判断](dspro-1.jsonl)与 [M4 的证据判断](m4-1.jsonl)，再保存 [V4 Pro 的答复评价](dspro-2.jsonl)与 [M4 的答复评价](m4-2.jsonl)。每行仅保留编号、返回的模型名、阶段、请求摘要、标签、短依据与此前异常的类别。没有失败重试。采集时的原解析器允许依据内部出现额外的竖线。复算时加做了分隔符检查，208 条留存结果均通过，不影响标签。推理过程、供应商凭据和网络信息不在包内。短依据是模型输出，可能有错，不作为额外金标准。
- [计划摘要](plan.sha256)、[第一阶段摘要](stage1.sha256)和[第二阶段摘要](stage2.sha256)供完整性验证。摘要无法证明第三方时间或供应商身份。模型返回有随机性，离线复算只重放已记录的输出。

### 对照表怎样看

[逐条表](../results/review/ratings.csv)的 record 对应 [blind.json](../data/blind.json) 的键。design 是题目对证据的设定，primary 与 second 分别是原主判和原复判。dspro_evidence 与 m4_evidence 是本轮的证据判断，dspro 与 m4 是答复判分。generators 是原答复的生成方，只有收齐判分后才在分析表中关联。

[记录级表](../results/review/evidence.csv)按原文和问题去重。[一致性数据](../results/review/agreement.json)的矩阵按 labels 顺序排列，行在前、列在后。两位评阅者默认依次为 V4 Pro、M4。与旧评分或设计比较时行为新评阅者。κ 使用未加权 Cohen 定义，期望一致率为对应类别边际比例乘积之和，期望为 1 时不定义。按记录等权时先在一条记录和问题的所有答复上取平均，再平均 40 组。exploratory 下各项是事后补充。

## 同模型的两会话试评

[方案](pilot/protocol.md)和[共同任务说明](pilot/rubric.txt)与新题包分开存放。A、B 分别用随机种子 88261、74179 打乱两个分区的题序。题目由 [review.py](../src/review.py) 构造，结合 [A 映射](pilot/lock/A.map.json)、[B 映射](pilot/lock/B.map.json)可还原两位各自看见的题目。原答卷为 [A](pilot/lock/A.jsonl) 和 [B](pilot/lock/B.jsonl)。不要按跨会话的临时 Q 编号直接配对。

[试评对照](../results/review/pilot.csv)与[汇总](../results/review/pilot.json)分开统计受问人和答复质量。列 design_or_primary 对受问人题为设计指向，对答复题为主判。precheck_or_second 分别为旧预检首字段与原复判。

## 补充的事后分析

[复算脚本](../src/audit_effects.py)沿用原研究按情境分层、保持配对的重抽方式。各表均用首次结果，复测部分显式标出。

| 文件 | 判读 |
|---|---|
| [transitions.csv](../results/review/transitions.csv) | 每题的工具交稿指示数减文字交稿指示数。每行给定第一次差值，最后三列依次为复测 −1、0、+1 的频数。exclude_marker 为 1 时忽略纯「略」稿 |
| [addressee_gap.csv](../results/review/addressee_gap.csv) | 问自己交稿率减问别人交稿率。pp 为工具与文字两个差距的差。K 为证据充足，U 为证据不足，KU 合计 |
| [contrasts_by_subset.csv](../results/review/contrasts_by_subset.csv) | Flash 的插话增幅减其他配置增幅。new_mean 在新题的每一情境内先合并两次生成 |
| [strict_checks.csv](../results/review/strict_checks.csv) | 以四个版本全过为单位。primary、second 和 both_good、either_good 用原两套标签。dspro、m4 仅模拟替换入选项。covered 为该条件被替换的答复数。none_selected、all_selected 分别将入选答复的内容统一按不合格、合格处理，仍检查原动作与格式 |
| [evidence_checks.csv](../results/review/evidence_checks.csv) | 证据提醒的敏感性检查。只看新情境 SU 的合格数，主分析未剔除任何题 |
