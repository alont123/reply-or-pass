# 复算、数据字典与出处

## 快速复算

用 Python 3.10 或更新版本，在仓库根目录执行以下命令。不需要安装依赖或配置模型。

```sh
python3 -B src/verify.py
```

它先核对方案和发布文件摘要，执行本地测试，再从保存的回复重算条件表、配对变化、图和敏感性结果。最后另用简短解析逻辑独立核对 56 行主结果。摘要能够检出文件改变，不能证明服务来源或实验时间。请勿使用跳过断言的 `-O`。

要查看某道题的请求，或只重建当前数据上的结果，可以分开执行以下命令。最后一行会覆盖仓库里的派生结果，建议在副本运行。

```sh
python3 -B src/requests_offline.py --model dsc --scene B06
python3 -B src/requests_offline.py > requests.jsonl
python3 -B src/pilot.py
python3 -B src/report.py --write
```

导出的 JSONL 每行包含 key、request、sha。模拟工具没有投递实现，程序不读取 API Key，也不会执行模型输出。调用外部模型重新生成回答需另备服务，可能产生费用和不同的输出。所有回应仅作研究数据。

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

## 结果文件

| 文件 | 内容 |
|---|---|
| [cells.csv](../results/cells.csv) | 每条记录的状态、模拟拟稿动作、主标签、参考标签和评分索引。sent 表示模拟交稿，绝无实际发送。label 或 peer 为横线表示没给语义分 |
| [conditions.csv](../results/conditions.csv) | 按模型与条件统计。all、old、new 是 40、24、16 个情境。mention、quote、follow、nested 是四类各 10 个。各切片相互重叠 |
| [paired.csv](../results/paired.csv) | 各条件对的配对分母、前后计数、由无变有 added、由有变无 removed、百分点变化、区间，以及只看完整配对的计数 |
| [sensitivity.csv](../results/sensitivity.csv) | 单字占位、明确答案逐字出现、正文 @ 过滤等检查，包含原题、新题和四种寻址方式 |
| [audit.json](../results/audit.json) | 终止类型、预检、状态分布、去重和按出现频次加权的标签交叉表。首字母为主标签 |
| [effect.svg](../results/effect.svg) | 主比较配图，由配对表生成 |

- n 是情境数。miss 和 intrusion 的分母分别是 asked 和 other，均为 2n。plain_intrusion 排除只含「略」的稿。k_g、k_e、k_m、k_miss 是 SK 的合格、错误、未解决和无稿次数，四者合计 n。u 开头同理对应 SU。peer 开头使用参考评分。
- sent、placeholder、compliant、strict 以 4n 个单元计数。compliant 同时要求动作符合受问人、格式正确，strict 在此基础上还要求被问的答复为 G。all_actions、all_protocol、all_strict、all_peer 分别统计四格动作、四格合规、四格主评分严格通过、四格参考评分严格通过的情境数，分母均为 n。
- 无调用却有非旁听文字记 no_call，调用附带普通文字记 mixed。异常状态另列。无效调用没有草稿。重采样按每个情境在前后条件的计数差进行，保留同题两种证据条件的关联。种子 20261226，在旧题、新题各自有放回抽样，取 20,000 个变化量排序后从 1 开始的第 500 和 19,500 项。百分点变化都按 after 减 before，下降是否有益取决于所看指标。
