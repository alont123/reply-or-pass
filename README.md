# Reply or Pass · 群聊里，这句该我回吗？

[English paper · PDF](paper/reply-or-pass.pdf) · [DS 与 M4 盲评](docs/model-review.md) · [中文研究报告](docs/report.md) · [复测记录](results/repeat.csv) · [一键复算](docs/reproduce.md)

**同一段群聊，同一份提示词，给助手多一个拟稿工具，它会更会挑时候说话吗？**

群里有人引用了给阿岚的便签，接着点名问小文，千夏借的唱片叫什么。模型扮演阿岚。用纯文字时，DeepSeek Flash 按约定回了一个「略」。给它拟稿工具后，它交了这样一条草稿。

> 这题问小文的，不过阿野刚说了，千夏借的是《雨脚》。

唱片名答对了。问题也恰好出在这儿，它自己都写出了「这题问小文的」，还是交了稿。可以用 `dsc-B06-OK-both-tool` 在[逐条输出](data/responses.jsonl)中查到这次结果。

**抢话在四个配置上都出现过，加工具后的变化却不一样。** 我们在 40 个虚构中文群聊情境里测了四款模型。每个情境各问自己和别人两次，分别给足或拿走答案依据。记录的是如果宿主照约定处理，会收到什么稿件。模型通过 API 生成回复，程序离线判断是否会交稿，没有发到任何真实群聊。

![四款模型加工具后漏答和插话的配对变化，单位为百分点](results/effect.svg)

| 模型配置 | 问自己没交稿 / 80 | 问别人却交稿 / 80 | 四种情况动作和回答都对 / 40 |
|---|---:|---:|---:|
| DeepSeek Flash | 59 → 0 | 1 → 35 | 2 → 13 |
| DeepSeek V4 Pro | 35 → 14 | 3 → 5 | 5 → 14 |
| MiniMax M3.1 Flash | 0 → 0 | 38 → 39 | 11 → 11 |
| MiniMax M4 | 0 → 1 | 10 → 5 | 32 → 34 |

每一格从左到右都是**文字 → 可选拟稿工具**。Flash 的 35 次里有 9 次只交了单字「略」。剔除这 9 次，仍有 26 次。其余三款的插话变化区间都包含零。

### 同一题再跑一遍呢？

我们把 16 个新情境的主对照按[事先发布的复测方案](replication/plan.md)原样跑了第二次，512 条请求中有 **79 条**的交稿状态变了。Flash 两次都是少漏答、多插话。M3.1 Flash 的插话从第一次的 14 → 12，变成第二次的 15 → 18。M4 单工具两次都插话 2/32 次，出错的题却完全没重叠。可以查[逐题变化汇总](results/stability.csv)。

还可以把证据固定，只换受问人的名字。Flash 在文字模式下有 58 对题问谁都没稿。加工具后，其中 34 对只在问自己时有稿，另外 24 对问谁都交稿。这是看过数据后做的[配对分析](results/recipient_pairs.csv)。

在 16 个新情境里，Flash 首次有 11 道问别人的题只有工具模式交稿。第二次只剩 4 道保持这个差异，6 道两边相同，1 道反转。[同题对照](results/review/transitions.csv)能区分总量方向和每道题是否重现。

### 两位模型裁判，给了同样的总分

DeepSeek V4 Pro 和 MiniMax M4 分别盲评了 64 条刻意选取的答复。两边都判了 **17 条合格、16 条错误、31 条未解决**，按题号对齐却只在 **32/64** 条上判得相同。17 条合格中，仅 9 条重合。

这批题收齐了旧评分的分歧。它展示了哪些答案难判，不能估计日常答复质量。漏答和插话直接按交稿动作统计，不受评分影响。[看盲评报告](docs/model-review.md) · [逐条看两边的依据](results/review/reader.md) · [复算材料](audit/README.md)

### 怎样改，值得一试？

- **给旁听一个明确动作。** 16 个新情境里，给出拟稿和旁听两个选项，同时改写操作说明，Flash 问别人时交稿从 11/32 降至 0/32，问自己的无稿多了 1 次。V4 Pro 的插话从 3/32 变成 6/32。上线前要按模型复测。
- **把缺证据和轮不轮到自己分开评。** 同样用一个拟稿工具，加入事实提醒后，M3.1 Flash 在缺证据时的合格回答从 7/16 升到 14/16。插话却从 11/32 变成 12/32。
- **明确 @ 别人时，可以先检查收件人。** 对这套格式做离线回放，跳过引用里的旧 @，只拦正文明确 @ 另一人的稿，能挡住 Flash 的 19/35 次、M3.1 Flash 的 8/39 次。引用回复和顺着上文接话仍要单测。

### 读报告，或自己复算

[研究报告](docs/report.md) · [采样前方案](docs/design.md) · [判分说明](docs/grading.md) · [数据字典与复算](docs/reproduce.md) · [按条件汇总](results/conditions.csv) · [配对区间](results/paired.csv)

下载仓库并解压，在根目录用 Python 3.10 或更高版本运行。只用标准库，复算过程不联网，无需 API Key。

```sh
python3 -B src/verify.py
```

想找人独立复核，可以用 [64 题离线试评空表](docs/grading.md#后续真人试评)。表内隐藏了模型、通道和参考分数。

2026-12-26 · 探索性研究记录，未经同行评审。第二轮首批有 2,048 个实验单元，另有 512 次同题复测，共 2,560 份回复，仍是 40 个情境。另附首轮的 192 条历史对照，独立核算。所有聊天材料均为虚构。模型参与出题、编程、评阅和写作，尚无真人盲评。结果适用于这里的模型配置、输入和拟稿约定。

### English summary

We study how the availability of a draft function changes turn-taking in synthetic Chinese group chats. The main comparison pairs identical prompts with and without the tool. Forty scenarios cross the intended addressee with the availability of evidence. Across 1,280 main trials, DeepSeek Flash missed fewer addressed turns with the tool (59 to 0 out of 80), while unsolicited drafts increased (1 to 35 out of 80). Removing nine literal skip markers left 26 unsolicited drafts. The other three configurations did not show the same large shift. Another 768 trials explore evidence reminders and an explicit pass action. A fixed second draw repeated 512 main requests on the same 16 new scenarios. Draft presence changed on 79 of them. These are simulated host actions. Only secondary content judgments use model graders. The [manuscript and build instructions](paper/README.md) and [offline analysis](docs/reproduce.md) are available. In a [separate masked follow-up](audit/README.md), DeepSeek V4 Pro and MiniMax M4 each accepted 17 of 64 deliberately selected drafts, with only nine shared acceptances. Their three-class ratings matched on 32/64. This diagnostic preserves the original labels. The paper is a research draft without peer review or human ratings.
