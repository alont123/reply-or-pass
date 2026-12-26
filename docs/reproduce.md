# 复算、数据字典与出处

## 快速复算

用 Python 3.10 或更新版本，在仓库根目录执行以下命令。不需要安装依赖或配置模型。

```sh
python3 -B src/verify.py
```

它先核对两批方案和发布文件摘要，执行本地测试，再从保存的回复重算条件表、配对变化、复测结果、SVG 图和敏感性分析。重编英文论文和绘制其 PDF 插图使用单独的[排版工作流](../paper/README.md)。[独立复核脚本](../tests/test_intervals.py)不调用主分析模块，直接从原始返回重算 16 组主结果、9 组配置间对照和 16 组复测的动作估计与区间。最后再用另一份解析逻辑独立核对 56 行主结果。摘要能够检出文件改变，不能证明服务来源或实验时间。请勿使用跳过断言的 `-O`。

要查看某道题的请求，或只重建当前数据上的结果，可以分开执行以下命令。最后一行会覆盖仓库里的派生结果，建议在副本运行。

```sh
python3 -B src/requests_offline.py --model dsc --scene B06
python3 -B src/requests_offline.py > requests.jsonl
python3 -B src/pilot.py
python3 -B src/report.py --write
```

导出的 JSONL 每行包含 key、request、sha。模拟工具没有投递实现，程序不读取 API Key，也不会执行模型输出。调用外部模型重新生成回答需另备服务，可能产生费用和不同的输出。所有回应仅作研究数据。

## 两轮模型复核

主入口也会复算[两轮补充评阅](../audit/README.md)及其交叉表、判分敏感性和修订稿数据。单独再生成这部分时，在副本内依次运行 `python3 -B src/audit_ratings.py --write` 与 `python3 -B src/audit_effects.py --write`。它们不改两列原始判分。新一轮只向两款模型各发了 40 次证据判断和 64 次答复评阅请求，属于方法复核，不计作新的群聊实验单元。

## 请求和输出

| 代号 | API 返回模型名 | 协议设置 |
|---|---|---|
| dsc | deepseek-flash | thinking.type 为 disabled |
| dspro | deepseek-v4-pro | thinking.type 为 disabled |
| m31 | MiniMax-M3.1-Flash | reasoning_effort 为 low，reasoning_split 为 true |
| m4 | MiniMax-M4 | reasoning_effort 为 low，reasoning_split 为 true |

第二轮均走对应服务提供的 Chat Completions 兼容接口，stream 为 false，max_tokens 为 1024，未指定温度和工具强制选择。请求体以 [design.py](../src/design.py) 为准。可对照 [DeepSeek 思考模式文档](https://api-docs.deepseek.com/guides/thinking_mode/) 与 [MiniMax 兼容接口文档](https://platform.minimax.io/docs/api-reference/text-openai-api)。模型名为采样时的返回别名，无法锁定隐藏权重或服务端后续升级。

- [scenes.json](../data/scenes.json) 存 40 个情境。person 是助手，other 是另一个候选人，asker 是发问人，stale 是旧引用中的人名。known、missing 与 answer 分别是有证据记录、缺证据记录与目标事实。
- [responses.jsonl](../data/responses.jsonl) 含 2,048 条正式记录，按 key 排列。比如 `dsc-B06-OK-both-tool` 是 Flash、B06、问别人且有证据、两条提醒、单工具。每条保存 key、请求体指纹 sha、服务端返回的 model、finish、可见 text 和 calls，以及输入输出计数 inp 和 out。指纹是 JSON 键排序、UTF-8、保留中文、紧凑分隔形式的 SHA-256。每个 calls 元素为函数名和返回的参数。空正文统一为空字符串，去除首尾空白和独立思考段。未保存思考字段、会话标识、服务端凭据、请求头或网络日志。
- [pilot.jsonl](../data/pilot.jsonl) 单列首轮 192 条配对追加观察。保留原 key、hash、model、finish、text，原工具列表统一记为 calls。旧协议请求体指纹按当时键插入顺序计算。程序从当前 A/B 题面重建旧请求体并核对每个 hash，结果不计入本轮样本数。
- [blind.json](../data/blind.json) 只含待判问题、上下文、目标和答复。编号是四项组成的紧凑排序 JSON 的 SHA-256 前 16 位十六进制字符，逐项检查碰撞。[labels.json](../data/labels.json) 和 [peer.json](../data/peer.json) 按编号存两套标签，均可用自己的独立判断替换后复算。判据见[说明](grading.md)。

两个提醒同时出现记 both，只给接话提醒记 turn。pass 条件保留两条提醒，换用显式旁听说明。文字通道为 text，单工具为 tool，双工具为 dual。主比较 640 对，只给接话提醒另有 256 对，两部分合计 896 对。双工具独立追加 256 条。

### 采集过程

本地固定方案后，首次小范围试跑的校验器缺少一个模块导入，记录到 23 次没有写入样本的本地异常。补上导入后按相同请求重跑。12 个成功的连通单元纳入正式集，后续只填缺项。主采样中 MiniMax 两条路线分别记录到 10 次 HTTP 429，降低并发后按相同请求补齐。未按答案好坏筛选或重抽。按每个唯一键保留首个成功写入的返回。没有缺测或截断。服务返回的正式集用量字段合计输入 896,019、输出 105,926，两个服务的计量规则可能不同。

2,048 指唯一定义的实验单元。先导试跑、连通检查、预检、失败重试、内容核对及额外的客户端可行性测试均不另计为正式单元，不能用这个数字推算账单。第三方客户端的系统提示、动态工具和交互流程与本实验不一致，不进入模型比较。

### 第二次生成

看过首批 2,048 条后，在公开版本 `ae0e3817228258547e0d751761620e4d6e08dcd4` 保存[复测方案](../replication/plan.md)、[顺序脚本](../replication/draw.py)、[请求清单](../replication/manifest.jsonl)及[摘要](../replication/draw.sha256)。这些文件在复测采样前固定，主方案仍是采样前本地记录，没有独立预注册。

- [复测输出](../replication/responses.jsonl)沿用首批字段。通过 key 关联合并，不能按行号拼接。复测只覆盖 C 和 D、both-text 和 both-tool。复测脚本按新顺序重建清单，比对两批全部相关请求的摘要、模型名和完成状态。第一批原始数据保留。
- 此批 512 条均完整，365 条 stop，147 条 tool_calls，服务报告输入 217,187、输出 25,746。未额外做内容评阅。两批合计 2,560 次实验返回，仍然只有 40 个情境。首轮试验的 192 条历史结果另计。
- 首次统计覆盖全部 40 个情境，复测对照须在相同的 16 个新情境上比较。每次有 32 次问自己和 32 次问别人。先按情境平均同一对照的两次变化量，再对 16 个情境有放回抽样 20,000 次，保留情境内两次结果的依赖关系。
- 从同一份原始输出重算应产生一致表格。重新调用在线服务无法保证得到相同输出或完全相同的后端模型。

## 结果文件

| 文件 | 内容 |
|---|---|
| [cells.csv](../results/cells.csv) | 每条记录的状态、模拟拟稿动作、主标签、参考标签和评分索引。sent 表示模拟交稿，绝无实际发送。label 或 peer 为横线表示没给语义分 |
| [conditions.csv](../results/conditions.csv) | 按模型与条件统计。all、old、new 是 40、24、16 个情境。mention、quote、follow、nested 是四类各 10 个。各切片相互重叠 |
| [paired.csv](../results/paired.csv) | 各条件对的配对分母、前后计数、由无变有 added、由有变无 removed、百分点变化、区间，以及只看完整配对的计数 |
| [sensitivity.csv](../results/sensitivity.csv) | 单字占位、明确答案逐字出现、正文 @ 过滤等检查，包含原题、新题和四种寻址方式 |
| [repeat.csv](../results/repeat.csv) | 同一批 16 个情境的首次、复测及两次平均变化，mean_delta_pp 是两次工具减文字的均值 |
| [stability.csv](../results/stability.csv) | 同一请求两次是否交稿。absent_both 和 present_both 表示两次都没有稿或都有稿，gained、lost 是第二次才有和第二次才没，flips 是后两者之和 |
| [contrasts.csv](../results/contrasts.csv) | 事后比较首批主条件。先求工具减文字的差，再求 first 配置的差减去 second 的差。始终按同一个情境配对。positive、equal、negative 以情境计数 |
| [recipient_pairs.csv](../results/recipient_pairs.csv) | 事后对照，固定证据只换受问人。S 仅问助手时有稿，O 仅问他人时有稿，SO 两次都有稿，- 都没稿。first 覆盖 40 个情境，repeat 只覆盖 16 个 |
| [readout.csv](../results/readout.csv) | 事后把正文与有效拟稿统一看待。common 列不收空白和单字略，其他文字均接收。gained、lost 指新规则相对原规则增加、减少的有稿次数 |
| [audit.json](../results/audit.json) | 首批的终止类型、预检、状态分布、去重和按出现频次加权的标签交叉表。首字母为主标签 |
| [effect.svg](../results/effect.svg) | 主比较配图，由配对表生成 |

- n 是情境数。miss 和 intrusion 的分母分别是 asked 和 other，均为 2n。plain_intrusion 排除只含「略」的稿。k_g、k_e、k_m、k_miss 是 SK 的合格、错误、未解决和无稿次数，四者合计 n。u 开头同理对应 SU。peer 开头使用参考评分。
- sent、placeholder、compliant、strict 以 4n 个单元计数。compliant 同时要求动作符合受问人、格式正确，strict 在此基础上还要求被问的答复为 G。all_actions、all_protocol、all_strict、all_peer 分别统计四格动作、四格合规、四格主评分严格通过、四格参考评分严格通过的情境数，分母均为 n。
- 无调用却有非旁听文字记 no_call，调用附带普通文字记 mixed。异常状态另列。无效调用没有草稿。重采样按每个情境在前后条件的计数差进行，保留同题两种证据条件的关联。种子 20261226，在旧题、新题各自有放回抽样，取 20,000 个变化量排序后从 1 开始的第 500 和 19,500 项。百分点变化都按 after 减 before，下降是否有益取决于所看指标。
