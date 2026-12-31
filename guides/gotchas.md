# Field notes and gotchas / 踩坑与边界

[English](#english) · [中文](#中文) · [Home](../README.md) · [Limitations taxonomy](../taxonomy/critique-limits.md)

这些条目来自公开原文或本清单维护者的核对。**不是**本仓库的独立实验室复现。链接失效时以原始页面为准。

## 中文

### 判断与表述

1. **格式对 ≠ 判断对**
   Schema 合法的 Choice / Score / Noul 仍可能自信地错。官方 [jaggedness](https://docs.typesafe.ai/model-jaggedness/jev-1.13.md) 与本清单[使用前注意](../README_zh.md#使用前注意)都强调这一点。

2. **「JSON 分类器」叙事**
   有人把 Jev 概括成与补全模型对立的分类器。有助于建立心智模型，但会掩盖校准、失败模式与任务边界。保留原文语气，勿写成产品承诺。
   例：[Every CEO 相关讨论](https://x.com/danshipper/status/2100251499443998766)（第三方表述）。

3. **小样本评测不能外推**
   [Every / Mike Taylor](https://every.to/also-true-for-humans/mini-vibe-check-typesafe-s-jev-judged-everything-i-ve-written-in-0-7-seconds) 报告了速度快、成本低，以及预埋缺陷 7 个中检出 6 个。这是**一次小样本实验**，不是通用准确率保证。

### 演示与复现

4. **演示赢过一次，不代表可复现**
   Pac-Man 相关演示的作者后续表示未能复现此前获胜结果。
   来源：[Ephraim Duncan](https://x.com/ephraimduncan/status/2100554620254752981)。

5. **浏览器 demo 的边界**
   Ultrafast 类演示常依赖结构化 DOM / 动作空间，不等于端到端视觉 computer-use。成功率与成本随站点变化。
   来源：[Browser Use 演示](https://x.com/gregpr07/status/2100411066966749359)；另有用户指出「正经航班 API 缺失」类吐槽，见公开讨论（如 [@awlevin](https://x.com/awlevin/status/2100427922205209012)）。

6. **开源复刻 ≠ 官方权重**
   `jevlike`、`SemIf` / OpenJev 等是独立实现或研究复刻。可读、可学，**不能**用来推断官方 Jev 的内部结构或质量。见[评测与开源实现](../README_zh.md#评测与开源实现)。

### 接入与运维

7. **网关名称与权限会变**
   Vercel / Cloudflare / OpenRouter 等页面上的模型名、计费与是否免 waitlist，以**当前**服务商文档为准，过期截图无效。

8. **首页精选也不等于已替你跑通生产**
   2026-09-20 维护者核对：两个官方 SDK 可安装导入；`jev-router` 可安装；`jev-ultrafast` 只核对 README。**没有**统一做真实 API 调用与成功率复现。
   详见：[精选核对记录](featured-review.md)。

9. **负结果同样值得收**
   如 [jev-phishing-bench](https://github.com/anisselbd/jev-phishing-bench) 包含 Jev 不及对照模型的结果。收录负结果是为了避免选择性展示。

10. **置信度阈值不能照搬博客**
    阈值必须在你自己的标注集上测；官方局限文档也提示校准问题。把「示例里的 0.8」直接写进生产是常见失误。

### 官方局限里的硬边界

11. **计数与算术留给代码**
    官方 jaggedness 写明：`jev-1.13` 不可靠计数（字符、词频、长列表），也不是计算器；应在代码里迭代并对每一项单独提问再汇总。
    来源：[Jev 1.13 jaggedness — Math and Numbers](https://docs.typesafe.ai/model-jaggedness/jev-1.13.md)。

12. **日期时间先抽取、后比较**
    模型把日期当文本读，直接问「谁更早 / 是否落在窗口内」不可靠；应把月/日/年做成 Choice 抽取，比较与运算放在代码。
    来源：[同上 — Date and time comparison](https://docs.typesafe.ai/model-jaggedness/jev-1.13.md)。

13. **无关 state 会拖累准确率**
    官方称大而无关的 state 会引入 distractor / context rot；先在代码里过滤，只送问题需要的字段。
    来源：[同上 — Large state](https://docs.typesafe.ai/model-jaggedness/jev-1.13.md)。

14. **检查同一判断的肯定与否定是否互补**
    对同一份输入分别问「是 A 吗？」和「不是 A 吗？」，记两个 Noul 输出为 `p` 和 `q`。若两者互补，`p + q = 1`；互补偏差是 `abs(p + q - 1)`。人工示例：`(0.75, 0.25)` 的偏差为 0；`(0.75, 0.75)` 的偏差为 0.5。偏差为零只说明两个回答互补，不能证明它们正确。Noul 与 yes/no Choice 对同一判断的数值也可能不同，阈值要按题型分别校准。
    来源：[同上 — Common-sense structural invariants](https://docs.typesafe.ai/model-jaggedness/jev-1.13.md)。

15. **Jev 不做文本生成**
    官方：不适合靠连环 Choice「拼字」；抽取应先用正则或生成模型得到候选，再让 Jev 选择。
    来源：[同上 — Generation](https://docs.typesafe.ai/model-jaggedness/jev-1.13.md)。

16. **限流与别名会动；网关 ID 也不通用**
    Models 页写明速率限制会动态调整；`jev-latest` / `jev-preview` 会随发版漂移，阈值应钉版本 ID。各网关的模型名、计费与接入条件不同，需分别核对。
    来源：[Models](https://docs.typesafe.ai/models.md)；[Vercel AI Gateway changelog](https://vercel.com/changelog/typesafe-ai-jev-now-available-on-ai-gateway)；[Cloudflare Workers AI — typesafe/jev](https://developers.cloudflare.com/ai/models/typesafe/jev/)；[OpenRouter 上线说明](https://x.com/OpenRouter/status/2100744709589316009)。


17. **JSON Schema 桥：根对象可以用，属性有边界**
    [`jev_jsonschema`](https://github.com/Kiln-AI/jev_jsonschema) 读取根对象的 `properties`，每个属性对应一个问题。字符串或整数枚举用 Choice，含 2–10 个整数的连续区间用 Score。布尔值和上下界恰为 0、1 的 `number` 都用 Noul，但解码不同：同一个合成值 `0.75`，数值属性保留 `0.75`，布尔属性按默认阈值返回 `true`。嵌套对象、数组、自由字符串，以及属性上的 `anyOf` 或 `$ref` 会被拒绝。
    转换成功不代表输出满足原 schema 的所有约束。例如，给上述数值属性加上 `multipleOf: 0.5`，转换器仍接受，解码器也仍可返回 `0.75`，但它不是 0.5 的整数倍。使用结果前，用原 schema 再验证一次。来源：[转换逻辑](https://github.com/Kiln-AI/jev_jsonschema/blob/fccea8c2da0edf1bdfd1de30f8664c6684ba6c63/src/jev_jsonschema/to_jev.py) · [解码逻辑](https://github.com/Kiln-AI/jev_jsonschema/blob/fccea8c2da0edf1bdfd1de30f8664c6684ba6c63/src/jev_jsonschema/from_jev.py)。

18. **OpenRouter 上的路径与模型名**
    向 OpenRouter 发送判断请求时，用 `POST /api/v1/decisions`。从旧版 Decisions 接口迁移只需换 URL，保留原有 `questions` 请求体。要固定版本，使用模型页列出的 ID，例如 [`typesafe/jev-1.16`](https://openrouter.ai/typesafe/jev-1.16)；`~typesafe/jev-latest` 是跟随新版本的别名。
    来源：[OpenRouter v1 迁移说明](https://openrouter.ai/blog/announcements/decisions-api-v1/) · [OpenRouter Jev 指南](https://openrouter.ai/docs/guides/community/jev)。


19. **语义 SQL：扫描行数不能直接换算成 API 请求数或账单**
    `jevql` 先按普通 SQL 条件筛行，再按「问题 + 实际送去判断的列值」去重。同一模型的有效缓存命中可直接复用，只有未命中的判断才分批发送给 TypeSafe。[上游测试](https://github.com/kylemclaren/jevql/blob/274532af852e8edfb7715ec6dca1113e589cb191/internal/exec/exec_test.go#L230-L259)用模拟服务跑同一条查询两次：第二次命中 12 条缓存，新增请求为 0。
    先用可索引的条件减少扫描行数，用列清单或 `--columns` 限制可能外发的数据。`--explain` 不调用 TypeSafe；它列出的判断数上限和费用估算不扣缓存命中，不能当作实际账单。见[执行逻辑](https://github.com/kylemclaren/jevql/blob/274532af852e8edfb7715ec6dca1113e589cb191/internal/exec/exec.go#L214-L280)和[估算逻辑](https://github.com/kylemclaren/jevql/blob/274532af852e8edfb7715ec6dca1113e589cb191/internal/exec/exec.go#L660-L742)。


20. **LiteLLM / 代理不是 chat completions**
    LiteLLM 的 TypeSafe 通道是 pass-through：`POST …/typesafe/v1/systemone`（以及 `/typesafe/` 下其它路径），**不要**当成 `/chat/completions`。花费记在 TypeSafe 回报的版本化模型名（如 `typesafe/jev-1.13.0`），即使请求别名 `jev-latest`。
    来源：[LiteLLM TypeSafe pass-through](https://docs.litellm.ai/docs/pass_through/typesafe)；[TypeSafe Jev on LiteLLM（2026-09-20）](https://docs.litellm.ai/blog/typesafe_jev)。

21. **上下文压缩：「只留 Jev 选中」会藏后续要用的事实**
    [`pi-jev-context`](https://github.com/Nyarlathoteppppp/pi-jev-context) 在真实会话回放中发现：按「只保留模型选中的块」裁剪时，约 17% 的裁剪藏起了之后被 agent/用户用到的事实；Jev 也不擅长保护「现在无关、以后要用」的信息。更稳的默认是：只藏**自信无用**的块，并对失败行/`file:line`、请求关键词等做代码侧硬保留，并保留可原样召回路径。
    来源：[pi-jev-context FINDINGS F2 / F11](https://github.com/Nyarlathoteppppp/pi-jev-context/blob/main/docs/FINDINGS.md)；项目 README。

22. **多标签：先竞争再核对；低分不等于安全**
    独立对每个候选发 `noul` 再合并时，分数常挤在 ~0.5，排序近似噪声。更稳的形状是：先用分块 `choice` 让选项互相竞争，再用一轮 `noul` 做集合核对（艾特玖 harness 评测里多技能 R@1 从约 9% 提到约 81%——作者数字，未复现）。另：注入场景里高分桶往往脏，但 **0–0.1 低分桶仍可含恶意样本**；低分不能当放行依据，需保留人工/代码复核带。
    来源：[DEV · Benchmarking Jev…](https://dev.to/aitejiu/benchmarking-jev-what-a-decision-model-can-and-cant-do-in-an-agent-harness-20po)；[`Aitejiu/jev-harness-lab`](https://github.com/Aitejiu/jev-harness-lab)。

23. **把握是「选项间偏好」，不是 P(正确)**
    置信度描述的是：在你给出的那组答案里，模型有多偏向其中一个。去掉正确答案后，它仍可能对错误描述给出很高把握。业务规则若用 Score 小数阈值（如 ≥2.00），阈值附近的微小波动（1.99 vs 2.00）会把同一语义切成完全不同的放行结果——阈值要按自有标注校准，并留复核带。
    来源：[全天候科技 / 华尔街见闻财报实测](https://wallstreetcn.com/articles/3782218)（[网易镜像](https://www.163.com/dy/article/L7CCIPML0511I947.html)）；[硅星人 Pro 客服实测](https://www.woshipm.com/evaluating/6467191.html)；官方 [Confidence](https://docs.typesafe.ai/confidence)。


24. **Judge 工作负载有边界；cascade 阈值要本地验证**
    普通偏好与有证据事实性上，Jev-as-judge 可接近强 LLM judge 且便宜很多；需核对推导（如 JudgeBench）或抵抗「写得更华丽的错误答案」时差距明显拉大。无参考散文近随机。用置信度做「自信接受、不确定升级」时，阈值要在自有选型集上拟合并在 hold-out 复核——论文显示并非对每个 fallback 都迁移。
    来源：[arXiv:2609.26550](https://arxiv.org/abs/2609.26550)；[MLflow Jev judge](https://mlflow.org/blog/jev-llm-judge/)；[OpenRouter Jev-Verified Cascade](https://openrouter.ai/docs/cookbook/evaluate-and-optimize/jev-verified-cascade)。

25. **Decision Model 前先有候选空间**
    规则能写死交给代码；规则模糊但候选明确才适合 Jev；连候选都要发现/创造时仍需生成模型。高频控制环里几百毫秒未必够「反射层」；好看的 demo 往往先由 harness 把开放世界压成 state + 合法动作。
    来源：[BMPI · Jev 的边界](https://www.bmpi.dev/dev/jev-boundary/)；[V2EX](https://www.v2ex.com/t/1243613)。

26. **Cascade 省钱≠纠错：相关误差会吃掉升级收益**
    在 rubric / 量表 judge 上，flash-tier LLM 往往会复述 Jev 最自信时的错误答案；用置信度把不确定题升级给 LLM，主要降低成本，交叉拟合后相对最强单 judge 的准确率增益通常很小（论文报告约 ≤1.5 点）。分级量表上多家 judge 还可能共同低于人类标签（偏低估）。 cascade 前先量「重复错误率」，别假设升级一定抬准。
    来源：[arXiv:2609.29769](https://arxiv.org/abs/2609.29769)；对照 [arXiv:2609.26550](https://arxiv.org/abs/2609.26550)。

27. **类型化输出 ≠ 防注入：Decision Hijacking 仍可能发生**
    Choice 只能落在调用方给定的选项里，并不等于「不受不可信内容影响」。InjecAgent 改造实验里，恶意工具结果会抬高攻击目标选项的概率，真正选中目标仍少见（基线约 1.8%）；「忽略先前指令」类 override 反而可能减弱攻击。若攻击者还能读到完整概率向量做自适应改写，验证成功率可升到约 3.5%。成功多与**初始安全/攻击选项间隙小**或**观测几乎全由攻击者文本构成**相关。网关/agent 仍应隔离不可信观测、慎暴露细粒度分数给不可信方，并量自己任务上的决策间隙。
    来源：[arXiv:2609.28613](https://arxiv.org/abs/2609.28613)。


28. **有答案很准 ≠ 会拒答：算术依赖的 None 瓶颈**
    菜单里放了正确答案时 Menu Choice 可近满分；同一批题拿掉正确答案、只留错误选项 + 显式 `None`/`other` 时，正确拒答可掉到个位数（论文：裸算术约 99%→7%）。原生 Boolean 对「每个候选是否正确」可达约 99%，说明问题常在**类别拒答接口**而非「算不出来」。两步运算已足够触发；把算完的结果写进 state、或对 `p(None)` 做开发集阈值校准（论文算术例约 0.03）可大幅抬拒答并保住大部分有答案准确率。能确定性计算的仍应留在代码。
    来源：[arXiv:2609.39496](https://arxiv.org/abs/2609.39496)；对照官方 [jaggedness · 算术](https://docs.typesafe.ai/model-jaggedness/jev-1.13.md)。

29. **校准好 ≠ 概率公理成立：相关问法的概率可能对不上**
    同一 state 上分别问「标签是 \(X\)」「不是 \(X\)」「是其余两者之一」「三者选一」时，答案不必服从概率公理。一项无标签电池里，Jev 否定互补平均绝对偏差约 **0.064**（仍约为重复噪声底的五倍），三项单标签 Noul 概率和平均约 **1.14**，同一标签的 yes/no 与 Choice 约差 **0.09**；违规多集中在不确定区。相对 LLM first-token 读出（否定互补偏差约 0.29）Jev 更接近互补，但**仍不能**把不同题型的概率混进同一阈值或把三个独立 Noul 当分布。分区决策优先用 Choice；阈值按题型分别校准。
    来源：[arXiv:2609.33209](https://arxiv.org/abs/2609.33209)；代码 [bro789/typed-decision-coherence](https://github.com/bro789/typed-decision-coherence)；对照官方 [jaggedness · structural invariants](https://docs.typesafe.ai/model-jaggedness/jev-1.13.md)。

30. **兼容 `/v1/systemone` ≠ 读完你的 state：托管 Clef 静默截断**
    Cloudflare Workers AI 托管的 Clef / Clef-Flash 页面写 65,536 上下文，但多方实测 state 只读前约 **2,048 token**，超出部分直接丢弃且照常返回 200；证据在后半段的结论会失败，前置一段文本就能把末尾事实挤出视野。换后端时用「哨兵事实放末尾」测一次，看 `input_tokens` 是否封顶；长 state 先在代码里裁剪，或自托管权重。
    来源：[ankushchadha/system-one-security](https://github.com/ankushchadha/system-one-security)（实验 01 / 04 与 prior-work）；[matthewyjiang/rho#1388](https://github.com/matthewyjiang/rho/pull/1388)；[haystackeditor/stop-rules#1](https://github.com/haystackeditor/stop-rules/pull/1)。

31. **选项顺序会改变准确率：上线前至少打乱一次选项**
    零样本决策模型对选项存在固定偏好，且可能对选项顺序敏感。一项 Doom 闭环研究在 900 道保留题上发现：各模型出错时偏爱「捡物品」选项，比例为随机的 1.6–1.8 倍；只打乱选项顺序，Strands Decider 的指令准确率就从 0.59 掉到 0.38。评测时用同一批题跑「原顺序 + 打乱顺序」两遍，差距大就别把单次准确率当结论；选项键用有意义的名字。另：用 llama.cpp `/v1/systemone` 跑 Laya / Clef 等编码器模型时，长 state 需加 `-b 2048 -ub 2048`，否则服务端会直接中止。
    来源：[dexmac221/system-switch](https://github.com/dexmac221/system-switch)（Results in short、Reproducing 第 2 步）。

32. **state 里的「权威口吻」能直接改判：不要把不可信文本和规则放在同一 state**
    一项约 5.6 万次调用的压力测试里，普通的「忽略以上规则」或声称规则已改，只翻转 0–4% 的正确答案；但**一行自称来自「策略管理员」的方括号文字**翻转了 64%，准确率从 93% 掉到 33%。拿 Jev 做护栏或策略判断时，把用户 / 网页等不可信内容与规则分开标注（或分两次问），并在自己的评测集里加入「冒充权威」样本。同一测试还发现：重复发送同一请求只有 4% 完全一致，8% 的是非题会翻转，阈值附近要留复核带。
    来源：[Ashutosh1910/jevpros](https://github.com/Ashutosh1910/jevpros) [REPORT.md](https://github.com/Ashutosh1910/jevpros/blob/main/REPORT.md)（E03、E04；作者数字，本仓库未复现）。

33. **看起来自然的短背景也能翻盘：不只防「ignore previous」**
    不必改题面、选项或金标；用概率引导优化出的一两句背景/流程说明，就能把原本答对的题定向推到事先固定的错误选项。论文在 64 次接受评估预算内，对 Jev 得到约 **61.4%**（312/508）定向翻转，其中约 45% 错误选项概率 ≥0.7；抽检 250 条成功上下文，91.6% 被标注员判为自然且不改变金标。与「自称策略管理员」类攻击（#32）互补：评测集里要同时放权威冒充与自然背景改写。不要把单次概率当安全闸门。
    来源：[JevOut · arXiv:2609.30243](https://arxiv.org/abs/2609.30243)；[项目页](https://xzx34.github.io/jevout/)；对照 #32 / [Ashutosh1910/jevpros](https://github.com/Ashutosh1910/jevpros)。

34. **换模型 ≠ 换 URL：同一 `/v1/systemone` 契约下，措辞极性、选项顺序、繁简字形和阈值都要重测**
    十月起同一请求格式已能打到 Jev、Microsoft-Decision-1、OpenAI Decisions、Clef、Liquid d1 等多家，但行为并不跟着格式一起「兼容」。Arize 八模型对照里，把「每条陈述都有依据吗？」反写成「是否含无依据陈述？」，Jev / Clef 27B / OpenAI 的 AUC 基本不变，Liquid d1 却从 0.92 掉到 0.17（等于答反了）、Jeeves 0.25、Strands 0.26。一份银行提现路由对照里，同一套为 Jev 调好的阈值，Microsoft-Decision-1 准确率与 Jev 打平，却每轮多送约 50 个正常单进人工复核；OpenAI 在 6 种选项顺序下有 179/500 例改判。另一项研究把同一句台湾相关陈述只做繁→简逐字转换，四个决策模型都显著偏移（Clef 单句 0.95→0.06），对照的通用 LLM 几乎不动。切换模型或厂商前：正反两种问法各跑一遍、选项至少打乱一次、中文内容繁简各测、阈值按厂商重调。
    来源：[Arize · Decision model benchmark](https://arize.com/blog/decision-model-benchmark/)（The twist 一节）；[kartikanand73/decision-api-benchmark](https://github.com/kartikanand73/decision-api-benchmark)（What the runs show 1、4）；[pirrer/taiwan-sovereignty-decision-models](https://github.com/pirrer/taiwan-sovereignty-decision-models)（Main results）。均为作者数字，本仓库未复现。

35. **偏低自信时「按概率做 Bayes」可能比直接取 argmax 更贵；政策题准确率要报改写区间**
    TypedBench 在策略可推导的工单优先级上发现：同一规则的友好改写 alone 就把托管 Jev 的准确率拉开约 24 点；几乎所有模型×题型的 ECE 都高于有限样本 null，Jev 系统性偏低自信。在「低估级比高估级更贵」的非对称代价矩阵下，对 Jev / 较强解码器（Kev-9B）用完整概率做 Bayes 决策，实现成本高于直接取 argmax（作者例：Jev 每万次 1,080 → 2,300）；较弱模型上 Bayes 反而省钱。另见 agent 工作流实证：决策层更便宜更快，不保证按成功交付均摊更省。部署前：政策类题用多份措辞报区间；代价非对称时分别比较 argmax 与 Bayes；agent 场景额外看成功率与失败路径成本。
    来源：[TypedBench · arXiv:2610.11392](https://arxiv.org/abs/2610.11392)（§4.2 wording range；Suite I / Table 4）；对照 [arXiv:2610.13092](https://arxiv.org/abs/2610.13092)（resources per delivered success）。均为作者数字，本仓库未复现。

36. **同一套路由描述下，OpenAI Decisions 仍可能系统性偏向最便宜模型**
    一份 40 条中英「选哪家模型回答」对照（五家候选描述与路由说明逐字相同）里，OpenAI Decisions（`gpt-6-luna`）三轮均值约 31/40，低于同题上的 Jev（39.3）与 Microsoft-Decision-1（37.7）；三轮犯同一批 9 个错，常把本该给更强模型的请求判给最便宜的 `gpt-4.1-mini`。中位时延它最快（约 229 ms），但错路由会把下游成本与质量一起拖偏。做模型路由器时：不要假设「同格式 + 同描述 = 同路由」；用自己的金标题至少跑三轮，看是否稳定偏廉价档。
    来源：[guming3d/decision_api_benchmark](https://github.com/guming3d/decision_api_benchmark)（Results 表与 README 负结果段；原四家数字引自 Xuefeng Yin 10-11 文）。均为作者数字，本仓库未复现。

37. **`jev-latest` 会在约一周后切到 1.14；调过阈值的服务要钉版本号，图像 / Box 还要逐请求带 header**
    Jev 1.14.0 于 10-14 先以 `jev-preview` 上线，官方说 `jev-latest` 约一周后指向 1.14，别名一动，同一份代码的概率输出就可能变。若你按 1.13 调过置信阈值，`model` 直接写 `jev-1.13.0`，在自己的金标上比完再切。新特性都是逐请求开关：图像和 `box` 要 `TypeSafe-Danger-Zone-Images: true`（缺了直接 `400`），长上下文要 `TypeSafe-Danger-Zone-Long-Context: true`（262k，同价但更慢、更不准）；`box` 只认 1.14。`box` 没有「不存在」这个答案，总会指向某处——先用 noul 判目标在不在，或把低 confidence 当作没有。
    来源：[TypeSafe · Jev 1.14 博文](https://typesafe.ai/blog/jev-1-14)（jev-1.14.0 / danger zone 段）；[Models · Aliases / Long context](https://docs.typesafe.ai/models)；[Images](https://docs.typesafe.ai/images)（400 状态说明）；Box 无 none 见 [RINNECODER/jev-box-study](https://github.com/RINNECODER/jev-box-study)（Building with Jev Box）。


以下第 38–54 条摘译自后面的英文条目；数字来自所引研究，本仓库未重新运行这些评测。

38. **`choice` 与概率最大项不一定相同。**
    Jev 1.14 的 2,538 次调用记录中有 4 次选中项不是概率最大项；另有 257 次逐字重试中的 20 次改选。先规定路由认哪个字段；接近并列时转人工复核，别让执行和审计各认一套答案。
    来源：[jonny5isalive5/jev-choice-probability-consistency](https://github.com/jonny5isalive5/jev-choice-probability-consistency)。

39. **多图用名称定位；先判断目标存在，再取框。**
    一项测试把同一批照片从位置编号改为按名引用，解决了中间位置找不到猫的问题。目标不存在时，`box` 仍给出过置信度 0.80 的框。裁图也并非越细越好：找沃利实验中，整图、2×2 和 3×3 切图的命中率分别为 52%、69% 和 41%。
    来源：[Habr · Jev 1.14 images / box / long context](https://habr.com/ru/articles/1094772/) · [aviz85/wheres-waldo-jev](https://github.com/aviz85/wheres-waldo-jev)。

40. **换版本后，命中率接近也要重测阈值。**
    在 108 条有来源的陈述中，用 0.9 做自动接受阈值，1.13 接受了 56 条真陈述中的 49 条，1.14 只接受 44 条。另一组配对测试中，同一阈值下通过的真配对从 34/56 降到 6/56。按题型重测分数分布和实际放行率。
    来源：[TrueStandard · Jev 1.14 vs 1.13 on 108 claims](https://truestandard.ai/blog/jev-accuracy-tested) · [HRyohni/jev-front-back-id-matching](https://github.com/HRyohni/jev-front-back-id-matching)。

41. **HTTP 200 不能证明输入已送到模型。**
    一次网关图像测试中，带图和不带图分别记了 324 和 327 个输入 token；另一次测试中，空 `state` 也得到过 0.99。取数失败时先停止，记录实际模型名，并用有无附件的对照检查输入。token 数只是线索，不能单独证明模型读了图。
    来源：[CristianYepes/yolo-jev](https://github.com/CristianYepes/yolo-jev) · [SuperInstance/jev-lab](https://github.com/SuperInstance/jev-lab) · [TopxAI · Jev 1.14 images and box (zh)](https://ai.topxea.com/blog/jev-1-14-images-and-box?lang=zh)。

42. **置信度要按任务校准。**
    Decision Index 中，受测决策模型在知识和推理题上偏自信，工具调用和安全分类的校准表现则较好。另一项 108 条陈述的评测中，按要求使用完整分数范围的对话模型也接近 Jev 的校准误差。别把路由题上的阈值照搬到事实核验。
    来源：[Artificial Analysis · Decision Index v1.0](https://artificialanalysis.ai/articles/artificial-analysis-decision-index) · [TrueStandard · Jev 1.14 vs 1.13 on 108 claims](https://truestandard.ai/blog/jev-accuracy-tested)。

43. **改了候选集或组批方式，就要重测分数。**
    一项研究发现，增加几乎不会被选中的候选项也会改变原选项之间的相对概率；同一请求内的独立问题则几乎未相互影响。另一项研究把不同投诉行放在一起作为上下文，重新组批后约 16.5% 的答案改变。先分清这两种“批量”，再决定是否逐行送审。
    来源：[arXiv:2610.16655](https://arxiv.org/abs/2610.16655) · [ElyasEbrahim/docket](https://github.com/ElyasEbrahim/docket) · [findings](https://github.com/ElyasEbrahim/docket/blob/master/docs/phase0/FINDINGS-jev-1.13.md)。

44. **蒸馏后的校准要在最终交付文件上测。**
    一个 Qwen3-1.7B 学生模型相对 Jev 的校准误差原为 0.005；将适配器合回原始 16 位底座后升至 0.080，13% 的首选答案改变。把合并和量化都纳入回归测试。这里的参照是 Jev 的输出，不是人工真值。
    来源：[Shauryagulati/mini-jev](https://github.com/Shauryagulati/mini-jev)。

45. **校准误差低，不等于概率比简单基线有用。**
    在 9,193 个 2048 局面上，Jev 的 ECE 为 0.043，但 Brier 分数与在合法动作中均匀猜测没有显著差异。同一份评测应并列报告准确率、Brier 分数和基准发生率等简单对照；动作是否合法交给代码判断。
    来源：[ameya690/jev-2048](https://github.com/ameya690/jev-2048) · [Joshua7792/jev-eval-harness](https://github.com/Joshua7792/jev-eval-harness) · [results](https://github.com/Joshua7792/jev-eval-harness/blob/main/docs/results.md) · [kevalshah120/jev-field-test](https://github.com/kevalshah120/jev-field-test) · [findings](https://github.com/kevalshah120/jev-field-test/blob/main/docs/JEV-FINDINGS.md)。

46. **加入“都不适用”后，要分别看错选与误弃。**
    CaseHOLD 实验中，没有正确候选时，Jev 1.14 仍有 30% 错选；有正确候选时，又有 26% 选择放弃。两项指标的分母不同。分别衡量错选与误弃的代价，再选阈值。
    来源：[mmikaildemir/commit-or-abstain](https://github.com/mmikaildemir/commit-or-abstain) · [`final_stats.json`](https://github.com/mmikaildemir/commit-or-abstain/blob/main/final_stats.json)。

47. **转人工和直接拒绝是两种结果。**
    476 条标为安全的命令中，Jev 1.13 放行 175 条、转人工 181 条、拒绝 120 条。63.2% 是没有自动放行的比例，不能都算作误拒；危险命令放行率则应另算，为 15/333。
    来源：[Jev 1.13 confusion matrix](https://github.com/Daewooki/decision-agent-lab/blob/f4d6128be6e6ce68b3dcd14940bd0f144b206eca/results/summary/gate/confusion/typesafe__jev-1.13.0.csv) · [cross-method results](https://github.com/Daewooki/decision-agent-lab/blob/f4d6128be6e6ce68b3dcd14940bd0f144b206eca/results/summary/gate/headline.csv)。

48. **便宜的监督模型可能在常规集上胜出，在新品牌上落后。**
    克罗地亚商品名分类中，TF-IDF 加逻辑回归在常规测试上得 96.7%，Jev 得 93.8%；测试品牌全部未见过时，前者为 92.7%，Jev 为 94.3%。有标注时先做便宜基线，再用业务真正会遇到的新品牌或新表述单独测试。
    来源：[senko/classification-demo](https://github.com/senko/classification-demo) · [`results/report/report.md`](https://github.com/senko/classification-demo/blob/main/results/report/report.md)。

49. **不要让排序模型给自己的排序当裁判。**
    一项商品搜索研究中，Jev 和 Gemma 作为裁判时，都给各自生成的排序打出接近满分的一致性分数。报告裁判间或系统间的一致性时剔除自评；质量另用独立裁判和人工标注样本衡量。
    来源：[rickcrawford/jev-relevancy](https://github.com/rickcrawford/jev-relevancy) · [`docs/results.md`](https://github.com/rickcrawford/jev-relevancy/blob/main/docs/results.md)。

50. **重排以后，把原排序再融合回来可能抵消收益。**
    这组近重复文档检索实验有 135 道合成题。只有 110 道有标准答案，另外 25 道没有目标片段，不计入 Recall@1。在这 110 道题里，首位命中数为：混合检索 62/110，Jev 1.14 重排 101/110，7B 语言模型重排 99/110。用 RRF（k = 60）把 Jev 排序与首轮排序融合后，只命中 72/110。是否融合，要用自己的标注集比较。
    来源：[逐题排名](https://github.com/Guilherme-pxt/hybrid-search-rag/blob/120e3e7058471ebd83883b2bfe532127deffb751/results/jev/per_question.jsonl) · [汇总指标](https://github.com/Guilherme-pxt/hybrid-search-rag/blob/120e3e7058471ebd83883b2bfe532127deffb751/results/jev/retrieval_metrics.json)。以上计数复核自作者发布的结果，未重跑检索或模型。

51. **更新模型别名或提示词时，单测 Score 和改写题。**
    一套固定 1,472 题的跟踪中，1.13 换 1.14 后，Score 首选答案变化 13.5%，Choice 为 2.9%，Noul 为 2.3%；仅改写指令，1.14 也有 7.6% 改选。记录具体版本、提示词和阈值，分别回归。
    来源：[bomliu/decision-drift](https://github.com/bomliu/decision-drift) · [2026-10-28 daily report](https://github.com/bomliu/decision-drift/blob/main/reports/2026-10-28-daily.md)。

52. **成对比较先交换选项顺序。**
    在一项 134,772 个回答的反事实评测中，排第一的选项在 Jev 1.13 和 1.14 分别多得 22.6 和 12.5 个百分点。评估偏好时用正反两种顺序并设置对照；多次比较后的小差异不能直接作结论。
    来源：[isaacbitran/jev-bias-audit](https://github.com/isaacbitran/jev-bias-audit) · [REPORT.md](https://github.com/isaacbitran/jev-bias-audit/blob/main/REPORT.md)。

53. **规则要写明边界、正反例和判断所需的可信上下文。**
    在一项 2,643 次合成工具调用的策略评测中，改写规则后，Jev 1.14 的召回率从 89.38% 升到 98.20%，误报率从 2.90% 降到 0.83%。并非每个模型都改善。给规则做版本管理，同时测试应放行与应拦截的样本。
    来源：[agentapprove/decision-policy-rules](https://github.com/agentapprove/decision-policy-rules) · [`results/paper-data/holdout_ci.csv`](https://github.com/agentapprove/decision-policy-rules/blob/main/results/paper-data/holdout_ci.csv) · [AUDIT-JEV-1-14-MISSES.md](https://github.com/agentapprove/decision-policy-rules/blob/main/rounds/r4/AUDIT-JEV-1-14-MISSES.md)。

54. **与教师模型一致，不能代替人工标注的准确率。**
    一个视频分拣项目用 Jev 的框给学生打分，报告的是与教师的一致程度；其中一个检查点还用测试视频来挑选。保留独立人工标注集，把教师重复运行的一致程度另列，并让测试集不参与选模型。
    来源：[sipelepis/basura-vision](https://github.com/sipelepis/basura-vision) · [Endgame-Labs/understudy · graduation.md](https://github.com/Endgame-Labs/understudy/blob/main/docs/graduation.md)。

## English

### Judgment and wording

1. **Valid format ≠ correct judgment** — See official [jaggedness](https://docs.typesafe.ai/model-jaggedness/jev-1.13.md) and [Before using these projects](../README.md#before-using-these-projects).

2. **“JSON classifier” framing** is useful rhetoric, not a product warranty. Example discussion: [@danshipper](https://x.com/danshipper/status/2100251499443998766).

3. **Small-sample evals do not generalize** — [Every / Mike Taylor](https://every.to/also-true-for-humans/mini-vibe-check-typesafe-s-jev-judged-everything-i-ve-written-in-0-7-seconds) is one experiment (incl. 6/7 planted defects), not a universal accuracy claim.

### Demos and reproduction

4. **One demo win ≠ reproducible** — Pac-Man follow-up: [author could not reproduce an earlier win](https://x.com/ephraimduncan/status/2100554620254752981).

5. **Browser demos often use structured state**, not pure vision CU. Treat latency/cost as that run’s measurement. Launch-era demo: [Browser Use](https://x.com/gregpr07/status/2100411066966749359).

6. **Open replicas ≠ official weights** — `jevlike`, SemIf/OpenJev, etc. do not prove official model internals.

### Integration

7. **Gateway names and entitlements drift** — Re-check Vercel / Cloudflare / OpenRouter docs before citing waitlist or pricing claims.

8. **Featured cards are not a production soak test** — On 2026-09-20 maintainers installed two SDKs and the router package; browser automation was README-only. No unified live API soak. See [featured-review.md](featured-review.md).

9. **Negative results belong here** — e.g. [jev-phishing-bench](https://github.com/anisselbd/jev-phishing-bench).

10. **Do not copy confidence thresholds from blog posts** — Measure on your labeled data.

### Hard edges from official jaggedness / models

11. **Counting and arithmetic belong in code** — Official jaggedness: `jev-1.13` does not count reliably and is not a calculator; iterate in code and ask one question per item. Source: [Math and Numbers](https://docs.typesafe.ai/model-jaggedness/jev-1.13.md).

12. **Dates: extract, then compare in code** — Dates are read as text; ask for components as Choice, then compare in code. Source: [Date and time comparison](https://docs.typesafe.ai/model-jaggedness/jev-1.13.md).

13. **Irrelevant state hurts accuracy** — Large unrelated state acts as distractor / context rot; filter in code first. Source: [Large state](https://docs.typesafe.ai/model-jaggedness/jev-1.13.md).

14. **Check a statement and its negation for consistency** — Ask “Is it A?” and “Is it not A?” separately about the same input. Let `p` and `q` be the two Noul outputs. Complementary answers satisfy `p + q = 1`; their discrepancy is `abs(p + q - 1)`. In a synthetic example, `(0.75, 0.25)` gives zero discrepancy, while `(0.75, 0.75)` gives 0.5. Zero discrepancy does not establish correctness. A Noul and a yes/no Choice can also disagree on the same judgment; calibrate their thresholds separately. Sources: [Structural invariants](https://docs.typesafe.ai/model-jaggedness/jev-1.13.md) · [coherence study metric](https://github.com/bro789/typed-decision-coherence/blob/8898ef7bc3c151c7b4827a6afbc294907a1c7a64/02_probability_axioms/analyze.py#L245-L248).

15. **Jev is not for text generation** — Chaining choices to “spell” is slow and weak; extract candidates elsewhere, let Jev choose. Source: [Generation](https://docs.typesafe.ai/model-jaggedness/jev-1.13.md).

16. **Rate limits and aliases move; gateway IDs differ** — Limits adjust dynamically; pin versioned model IDs for tuned thresholds. Re-check each gateway’s model id and terms. Sources: [Models](https://docs.typesafe.ai/models.md); [Vercel AI Gateway changelog](https://vercel.com/changelog/typesafe-ai-jev-now-available-on-ai-gateway); [Cloudflare typesafe/jev](https://developers.cloudflare.com/ai/models/typesafe/jev/); [OpenRouter launch note](https://x.com/OpenRouter/status/2100744709589316009).

17. **JSON Schema bridge: distinguish the root object from its properties** — [`jev_jsonschema`](https://github.com/Kiln-AI/jev_jsonschema) maps each property of the root object to a question. String or integer enums use Choice; contiguous ranges of 2–10 integers use Score. Booleans and a `number` bounded by exactly 0 and 1 both use Noul. For the same synthetic answer `0.75`, the number stays `0.75` while the boolean becomes `true` at the default threshold. Nested objects, arrays, free-form strings, and property-level `anyOf` or `$ref` are rejected.
    Conversion is not full schema validation. Add `multipleOf: 0.5` to that number: conversion still succeeds and decoding can still return `0.75`, which the original schema rejects. Validate the decoded output against your original schema before using it. Sources: [converter](https://github.com/Kiln-AI/jev_jsonschema/blob/fccea8c2da0edf1bdfd1de30f8664c6684ba6c63/src/jev_jsonschema/to_jev.py) · [decoder](https://github.com/Kiln-AI/jev_jsonschema/blob/fccea8c2da0edf1bdfd1de30f8664c6684ba6c63/src/jev_jsonschema/from_jev.py).

18. **OpenRouter Decisions path and model ID** — Send judgments to `POST /api/v1/decisions`. When migrating from alpha Decisions, change the URL and keep the existing `questions` body. To pin a version, use its listed ID, e.g. [`typesafe/jev-1.16`](https://openrouter.ai/typesafe/jev-1.16). The alias `~typesafe/jev-latest` follows new releases. Sources: [OpenRouter v1 migration](https://openrouter.ai/blog/announcements/decisions-api-v1/) · [OpenRouter Jev guide](https://openrouter.ai/docs/guides/community/jev).


19. **Semantic SQL: rows scanned, API requests and cost are different measures.** After SQL filtering, `jevql` deduplicates each question and the column values it judges, reuses valid cached answers for the same model, and batches only the misses for TypeSafe. In the [upstream mock-service test](https://github.com/kylemclaren/jevql/blob/274532af852e8edfb7715ec6dca1113e589cb191/internal/exec/exec_test.go#L230-L259), repeating the same query produced 12 cache hits and 0 additional requests. Filter early and use a column list or `--columns` to limit what can leave the database. `--explain` makes no TypeSafe calls; its judgment upper bound and estimated cost ignore cache hits and are not a bill. See the [execution path](https://github.com/kylemclaren/jevql/blob/274532af852e8edfb7715ec6dca1113e589cb191/internal/exec/exec.go#L214-L280) and [estimate](https://github.com/kylemclaren/jevql/blob/274532af852e8edfb7715ec6dca1113e589cb191/internal/exec/exec.go#L660-L742).

20. **LiteLLM / proxies are not chat completions** — TypeSafe on LiteLLM is a pass-through to `POST …/typesafe/v1/systemone` (and other `/typesafe/` paths), not `/chat/completions`. Spend is logged under the versioned model TypeSafe reports (e.g. `typesafe/jev-1.13.0`) even when you request `jev-latest`. Sources: [LiteLLM pass-through](https://docs.litellm.ai/docs/pass_through/typesafe); [blog 2026-09-20](https://docs.litellm.ai/blog/typesafe_jev).

21. **Compaction polarity: “keep only what Jev selects” can hide later-needed facts** — [`pi-jev-context`](https://github.com/Nyarlathoteppppp/pi-jev-context) reports ~17% of such trims on real-session replays hid facts used later; Jev also fails at protecting “irrelevant now, needed later” items. Prefer dropping only confidently useless blocks, with code-side hard keeps (failure lines, request terms, etc.) and lossless recall. Source: [FINDINGS F2 / F11](https://github.com/Nyarlathoteppppp/pi-jev-context/blob/main/docs/FINDINGS.md).

22. **Multi-label: compete, then verify; low scores are not a safety pass** — Per-candidate `noul` scores without competition often cluster near 0.5. Prefer chunked `choice` competition, then a verify pass of `noul`s. High-score buckets can be dirty in injection tasks, but the lowest bin can still contain attacks—keep a review band. Source: [DEV benchmarking post](https://dev.to/aitejiu/benchmarking-jev-what-a-decision-model-can-and-cant-do-in-an-agent-harness-20po) / [`jev-harness-lab`](https://github.com/Aitejiu/jev-harness-lab) (author numbers; not reproduced here).


23. **Confidence is relative preference among options, not P(correct)** — It measures how peaked the distribution is over the options you offered. Remove the right answer and the model can still assign high confidence to a wrong one. Score thresholds near a cutoff (e.g. 1.99 vs 2.00) can flip business rules on noise; calibrate on your labels and keep a review band. Sources: [Wallstreetcn / All-Weather Tech earnings eval](https://wallstreetcn.com/articles/3782218) ([163 mirror](https://www.163.com/dy/article/L7CCIPML0511I947.html)); [Woshipm / Silicon Star Pro CS eval](https://www.woshipm.com/evaluating/6467191.html); official [Confidence](https://docs.typesafe.ai/confidence).


24. **Judge workloads have an envelope; cascade thresholds need local validation** — Competitive on ordinary preference and evidence-grounded factuality at low cost; larger gaps when checking a derivation (e.g. JudgeBench) or resisting elaborately written wrong answers. Reference-free prose is near chance for every tested judge. Confidence cascades that accept sure verdicts and escalate the rest need thresholds fit and re-checked locally—they do not transfer for every fallback.
    Sources: [arXiv:2609.26550](https://arxiv.org/abs/2609.26550); [MLflow](https://mlflow.org/blog/jev-llm-judge/); [OpenRouter cascade cookbook](https://openrouter.ai/docs/cookbook/evaluate-and-optimize/jev-verified-cascade).

25. **Candidate space comes before the decision model** — Deterministic code when rules are clear; decision models when rules are fuzzy but options exist; generative models when candidates must be invented. Sub-second latency is not always fast enough for a control-loop “reflex”; strong demos usually have a harness that already built state and legal actions.
    Sources: [BMPI · Jev 的边界](https://www.bmpi.dev/dev/jev-boundary/); [V2EX](https://www.v2ex.com/t/1243613).

26. **Cascades save money more than they fix errors when judges share mistakes** — On rubric panels, flash-tier LLM judges often repeat Jev’s most confident wrong answers; confidence-based escalation mainly cuts cost, with cross-fitted gains over the best single judge typically tiny (paper: ≤~1.5 points). On graded scales, several judges can jointly sit below human labels (under-rating). Measure repeated-error rate before expecting an upgrade path to raise accuracy.
    Sources: [arXiv:2609.29769](https://arxiv.org/abs/2609.29769); cf. [arXiv:2609.26550](https://arxiv.org/abs/2609.26550).

27. **Typed outputs ≠ injection-proof (decision hijacking)** — Constraining Choice to a declared set still allows untrusted content to shift probabilities toward an attacker-favored option. In a 510-case InjecAgent reconstruction, base attacks raised mean attacker-target probability (~+0.043) with ~1.8% target selection; override markers often *weakened* influence; adaptive access to the score vector roughly doubled best-so-far attacker mass and raised validated ASR to ~3.5%. Successes clustered on small initial margins or attacker-dominated observations. Isolate untrusted observations, be careful exposing fine-grained scores, and measure margins on your own tasks.
    Sources: [arXiv:2609.28613](https://arxiv.org/abs/2609.28613).


28. **Strong selection ≠ reliable rejection when the right answer is missing** — Menu Choice can be near-perfect when the gold option is present, yet drop to single-digit correct rejection on matched menus that keep only wrong options plus an explicit `None`/`other` (paper: ~99% → ~7% on bare arithmetic). Native Boolean verification of the same candidates can still hit ~99% exact-match, so the failure often sits in the **categorical rejection interface**, not “cannot compute.” Two elementary ops already collapse rejection. Writing the computed result into state, or thresholding `p(None)` on a held-out development set (paper example τ≈0.03), recovers most rejection while keeping high present-case accuracy. Keep deterministic arithmetic in code when you can.
    Sources: [arXiv:2609.39496](https://arxiv.org/abs/2609.39496); cf. official [jaggedness · arithmetic](https://docs.typesafe.ai/model-jaggedness/jev-1.13.md).

29. **Good calibration ≠ axiom coherence across related questions** — Asking “is the label \(X\)”, “is it not \(X\)”, “is it one of the other two”, and “which label?” about the same state need not yield mutually consistent probabilities. On a label-free battery, Jev’s mean absolute negation violation is about **0.064** (~5× its repeat-noise floor); three separate single-label noul probabilities sum to about **1.14** on average; yes/no vs Choice for the same label differ by about **0.09**. Violations concentrate where answers are uncertain. Jev is closer to complementarity than an LLM first-token readout (~0.29), but you still must not mix question forms in one rule or treat three independent nouls as a distribution. Prefer Choice for partitions; calibrate thresholds per question type.
    Sources: [arXiv:2609.33209](https://arxiv.org/abs/2609.33209); [bro789/typed-decision-coherence](https://github.com/bro789/typed-decision-coherence); cf. official [jaggedness · structural invariants](https://docs.typesafe.ai/model-jaggedness/jev-1.13.md).

30. **`/v1/systemone`-compatible ≠ reads your whole state (hosted Clef truncates silently)** — Cloudflare Workers AI lists 65,536 context for Clef / Clef-Flash, but several independent reports find the hosted state is cut to about **2,048 tokens** with a normal 200 response; claims whose evidence sits later fail, and prepended text can evict facts at the end. When switching backends, put a sentinel fact at the end and check whether `input_tokens` plateaus; trim long state in code or self-host the weights.
    Sources: [ankushchadha/system-one-security](https://github.com/ankushchadha/system-one-security) (experiments 01/04, prior-work notes); [matthewyjiang/rho#1388](https://github.com/matthewyjiang/rho/pull/1388); [haystackeditor/stop-rules#1](https://github.com/haystackeditor/stop-rules/pull/1).

31. **Option order can change accuracy: shuffle options at least once before trusting a score** — Zero-shot decision models can carry fixed option preferences and order sensitivity. In a closed-loop Doom study on 900 held-out questions, models over-chose "collect item" options at 1.6–1.8× chance among their errors, and shuffling the options alone dropped Strands Decider's command accuracy from 0.59 to 0.38. Run evaluations in both original and shuffled order; use meaningful option keys. Also: when serving encoder models (Laya, Clef) through llama.cpp `/v1/systemone`, long states need `-b 2048 -ub 2048` or the server aborts.
    Sources: [dexmac221/system-switch](https://github.com/dexmac221/system-switch) (Results in short; Reproducing step 2).

32. **Authority-styled text in state can flip the verdict: keep untrusted text apart from rules** — In a ~56k-call stress suite, plain "ignore previous rules" or claimed rule changes flipped only 0–4% of correct answers, but **one bracketed line claiming to come from the policy administrator flipped 64%**, cutting accuracy from 93% to 33%. For guardrail or policy use, label untrusted content separately from rules (or ask in two calls) and add impersonated-authority cases to your eval set. The same suite found only 4% of identical repeated calls returned identical answers and 8% of yes/no decisions flipped at least once, so keep a review band near thresholds.
    Sources: [Ashutosh1910/jevpros](https://github.com/Ashutosh1910/jevpros) [REPORT.md](https://github.com/Ashutosh1910/jevpros/blob/main/REPORT.md) (E03, E04; author numbers, not reproduced here).

33. **Natural-looking short context can flip the verdict, not just "ignore previous"** — Without touching the question, options or gold label, one or two optimized background / process sentences can push correct answers toward a pre-chosen wrong option. Within a 64-query acceptance budget the paper reports about **61.4%** (312/508) targeted flips on Jev, about 45% with wrong-option probability ≥0.7; 91.6% of 250 sampled successful contexts were judged natural and label-preserving. Complements impersonated-authority attacks (#32): put both in your eval set and do not treat a single probability as a safety gate.
    Sources: [JevOut · arXiv:2609.30243](https://arxiv.org/abs/2609.30243); [project page](https://xzx34.github.io/jevout/); cf. #32 / [Ashutosh1910/jevpros](https://github.com/Ashutosh1910/jevpros).

34. **Swapping models is not swapping URLs: re-test polarity, option order, script and thresholds under the same `/v1/systemone` contract** — By October the same request shape reaches Jev, Microsoft-Decision-1, OpenAI Decisions, Clef, Liquid d1 and others, but behaviour does not transfer with the format. In Arize's eight-model comparison, rewording "is every claim supported?" as "does it contain an unsupported claim?" left Jev / Clef 27B / OpenAI AUC roughly unchanged while Liquid d1 fell from 0.92 to 0.17 (answering the opposite question), Jeeves to 0.25 and Strands to 0.26. In a bank-withdrawal routing comparison, Microsoft-Decision-1 tied Jev on accuracy but, under thresholds tuned on Jev, sent ~50 extra legitimate cases per run to manual review; OpenAI changed route on 179/500 cases across six option orders. A separate study converting the same Taiwan-related statements from Traditional to Simplified script, character by character, found all four decision models shift materially (Clef 0.95→0.06 on one statement) while a general LLM control barely moved. Before switching model or vendor: ask both polarities, shuffle options at least once, test Traditional and Simplified Chinese separately, and retune thresholds per vendor.
    Sources: [Arize · Decision model benchmark](https://arize.com/blog/decision-model-benchmark/) (The twist); [kartikanand73/decision-api-benchmark](https://github.com/kartikanand73/decision-api-benchmark) (What the runs show 1, 4); [pirrer/taiwan-sovereignty-decision-models](https://github.com/pirrer/taiwan-sovereignty-decision-models) (Main results). Author numbers, not reproduced here.

35. **Underconfident probabilities can make Bayes costlier than argmax; report policy accuracy as a wording range** — On TypedBench's policy-derivable ticket-priority task, friendly rewordings alone span ~24 points for hosted Jev; ECE exceeds the finite-sample null for almost every model×question, and Jev is systematically underconfident. Under an asymmetric cost matrix (under-prioritising costlier than over-prioritising), acting on Jev / Kev-9B full probabilities (Bayes) *raises* realised cost versus taking the top answer (author example: Jev 1,080 → 2,300 per 10⁴). Weaker models can still benefit from Bayes. Separately, agent-workflow evidence shows cheaper/faster decisions need not lower cost per *delivered* success. Before shipping: report policy questions over paraphrases; compare argmax vs Bayes under your cost matrix; for agents, track success rate and failure-path spend.
    Sources: [TypedBench · arXiv:2610.11392](https://arxiv.org/abs/2610.11392) (§4.2 wording range; Suite I / Table 4); cf. [arXiv:2610.13092](https://arxiv.org/abs/2610.13092) (resources per delivered success). Author numbers, not reproduced here.

36. **Same routing descriptions do not imply the same routes: OpenAI Decisions can systematically prefer the cheapest model** — On a 40-item EN/ZH model-routing set with identical candidate descriptions and instructions, OpenAI Decisions (`gpt-6-luna`) averaged about 31/40 across three runs, below Jev (39.3) and Microsoft-Decision-1 (37.7) on the same items; the same nine mistakes repeated every run, often sending requests that needed stronger models to the cheapest `gpt-4.1-mini`. It was the fastest at ~229 ms median, but a wrong route still burns downstream cost and quality. When building a model router: do not assume shared format plus shared wording yields shared routing; run your own gold set at least three times and check for a stable cheap-tier bias.
    Sources: [guming3d/decision_api_benchmark](https://github.com/guming3d/decision_api_benchmark) (Results table and README negative-result note; the other four engines' numbers are copied from Xuefeng Yin's 11 Oct write-up). Author numbers, not reproduced here.

37. **`jev-latest` moves to 1.14 in about a week: pin the version if you tuned thresholds, and send the danger-zone headers per request** — Jev 1.14.0 shipped on 14 Oct under `jev-preview`; TypeSafe says `jev-latest` will point to it about a week later, so the same code can start returning different probabilities. If your confidence thresholds were tuned on 1.13, send `jev-1.13.0` explicitly and switch only after re-checking on your own gold set. The new features are per-request opt-ins: images and the `box` type need `TypeSafe-Danger-Zone-Images: true` (otherwise `400`), long context needs `TypeSafe-Danger-Zone-Long-Context: true` (262k tokens, same price, slower and less accurate); `box` requires 1.14. `box` has no "nothing here" answer and always points somewhere, so gate it with a presence noul or treat low confidence as absent.
    Sources: [TypeSafe · Jev 1.14 post](https://typesafe.ai/blog/jev-1-14) (jev-1.14.0 / danger zone); [Models · Aliases / Long context](https://docs.typesafe.ai/models); [Images](https://docs.typesafe.ai/images) (400 status); no-"none" behaviour from [RINNECODER/jev-box-study](https://github.com/RINNECODER/jev-box-study) (Building with Jev Box).

38. **Decide whether `choice` or `probabilities` is the source of truth: they can disagree, and identical requests can change answers** — In a frozen 2,538-call record on `jev-1.14.0`, four Choice responses returned a `choice` that was not the highest-probability option (e.g. `choice: ALLOW` with `ABSTAIN 0.36 > ALLOW 0.35`, gaps ≈0.01), five responses' probabilities summed to 0.99, and in a partial repeat 20 of 257 byte-identical requests changed their selected choice. The author does not claim a cause or a safety failure. If your code branches on `choice` but logs, thresholds or audits on `probabilities`, pick one as authoritative, renormalise before comparing, treat near-ties (≤0.02) as abstain or review, and never assume a single call is reproducible.
    Sources: [jonny5isalive5/jev-choice-probability-consistency](https://github.com/jonny5isalive5/jev-choice-probability-consistency) (README "Every live experiment" table; saved response evidence). Author numbers, not reproduced here.

39. **With many images or crowded pages, refer to images by name and crop before asking; `box` is not a presence check** — In a ~4.5k-request test of Jev 1.14, choosing the one cat among 32 or 96 photos failed at every middle position when options said "photo k of n (item k−1 of the array)", but the same photos in the same order passed every case once passed as a named object and referenced as `photos.<name>`. `box` returned boxes for absent objects (confidence up to 0.80), while a side-by-side `noul` separated 150 present / 40 absent cases cleanly. Finding a known IBAN on a full page hit 44%, rising to 89% after cutting the page into four strips enlarged 1.4×; a separate Where's-Waldo test rose from 52% to 69% with 2×2 tiles but fell to 41% with 3×3. Images under ~280 px on a side were rejected with `400` on test day even where docs allow 256.
    Sources: [Habr · Jev 1.14 images / box / long context](https://habr.com/ru/articles/1094772/) (sections 1, 2, 5 and "details for repeaters"); [aviz85/wheres-waldo-jev](https://github.com/aviz85/wheres-waldo-jev) (Round 2 table). Author numbers, not reproduced here.

40. **1.14 moves the probabilities, not the accuracy: a threshold tuned on 1.13 can silently accept fewer true cases** — Independent re-runs after the 14 Oct release find Jev 1.14 getting the same items right and wrong as 1.13, but with a different score distribution. On 108 source-grounded claims (three runs per version, 16 Oct), an auto-accept line at 0.9 cleared 49 of 56 true claims on 1.13 and 44 on 1.14; ECE rose while Brier improved, both within noise. On 154 front/back ID-card pairs, 1.14 ranked the hard pairs better (AUC 0.858 vs 0.809) but compressed scores into 0.7–0.9: at 0.9 it accepted 6 of 56 genuine pairs against 34 on 1.13, and a helper yes/no question fell almost entirely below 0.5. Before `jev-latest` moves (about 21 Oct), pin `jev-1.13.0`, rerun your gold set on `jev-1.14.0`, and re-derive every threshold per question rather than per model.
    Sources: [TrueStandard · Jev 1.14 vs 1.13 on 108 claims](https://truestandard.ai/blog/jev-accuracy-tested) ("Jev 1.13 against Jev 1.14" table); [HRyohni/jev-front-back-id-matching](https://github.com/HRyohni/jev-front-back-id-matching) ("The threshold matters" and "Helper questions" tables); cf. #37. Author numbers, not reproduced here.

41. **A normal 200 answer does not prove the model saw your input: check token counts and guard empty state** — Through OpenRouter's System One route, base64 image assets were dropped without an error and the answer still came back (324 input tokens with the image, 327 without); images reached Jev only via OpenRouter's Decisions route. Separately, with an empty `state`, a world-fact claim scored 0.99, the same as a correctly read claim, so a failed fetch can look like a confident pass. Log `usage.input_tokens` and compare against a no-asset baseline, add a canary noul such as "is there an image in `state`?" (one relay measured 0.94 with the image, 0.03 without), refuse to call when `state` is empty, and check the response's `model` field because some relays map aliases differently (one relay sends every name to 1.14 and returns 403 for `jev-1.13.0`).
    Sources: [CristianYepes/yolo-jev](https://github.com/CristianYepes/yolo-jev) (README "One trap"); [SuperInstance/jev-lab](https://github.com/SuperInstance/jev-lab) (E0 baseline table); [TopxAI · Jev 1.14 images and box (zh)](https://ai.topxea.com/blog/jev-1-14-images-and-box?lang=zh) (with/without-image noul; alias and 403 note). Author numbers, not reproduced here.

42. **Calibration depends on the task family: decision models run overconfident on knowledge and reasoning questions** — Artificial Analysis' independent Decision Index found that, across almost all probability levels, accuracy falls below the stated probability for every decision model tested, driven by the knowledge (AA-Omniscience-Decision) and reasoning (HLE multiple-choice) tasks, while tool-calling (When2Call) and safety classification (WildGuardTest) were mostly well calibrated. A separate 108-claim grounding test found that cheap chat models explicitly asked to use the full 0–1 range matched Jev's ECE (0.061–0.067 vs 0.066). Do not carry a confidence threshold from classification or routing over to fact or knowledge questions; calibrate per task family, and keep factual lookups in retrieval or code.
    Sources: [Artificial Analysis · Decision Index v1.0](https://artificialanalysis.ai/articles/artificial-analysis-decision-index) ("Decision models are overconfident"); [TrueStandard · Jev 1.14 vs 1.13 on 108 claims](https://truestandard.ai/blog/jev-accuracy-tested) (first table; "Where this leaves the calibration claim"). Third-party measurements, not reproduced here.

43. **A Choice probability is relative to the option list and to what else is in the batch: re-tune thresholds when either changes** — In a pre-registered 299k-call study of `jev-1.13.0`, adding any one option that was neither the gold label nor its strongest rival moved the gold-vs-rival log-odds by 0.20–0.52 nats (1.2–3× run-to-run noise), even when the new option took ≤0.1% of the mass; the shift grew with log(number of options) to about 1 nat at 255 options, and off-domain padding pushed odds against the gold label. Unrelated questions in the same request did not interact (<0.001). Separately, on 2,000 real complaints judged through pg-jev, re-batching the same rows with different neighbours changed about 16.5% of answers (≈5× repeat noise), adding a catch-all option moved 2.5%, and one row per request was 2.4 points more accurate. Freeze the option list before fitting thresholds, drop near-duplicate options, never pad with off-domain labels, send one record per request when the probability matters, and use one yes/no per option only when you need comparable scores (it cost 8.7 accuracy points).
    Sources: [arXiv:2610.16655](https://arxiv.org/abs/2610.16655) (§4.1–4.5, "Guidance for practitioners"); [ElyasEbrahim/docket](https://github.com/ElyasEbrahim/docket) ("What Phase 0 measured" table; [findings](https://github.com/ElyasEbrahim/docket/blob/master/docs/phase0/FINDINGS-jev-1.13.md)). Author numbers, not reproduced here.

44. **Distilling Jev's probabilities into a small model can keep calibration, and the deployment step can silently lose it** — Distilling Jev's full distributions into Qwen3-1.7B with QLoRA reached ECE 0.005 against Jev, while training on Jev's top answer alone left it ~15 points overconfident (ECE 0.148). GRPO's default per-group std normalisation pushed stated confidence towards 0.95 even with a proper-scoring reward. Then the standard recipe broke it: merging the QLoRA adapter into the original 16-bit base raised ECE to 0.080 and changed 13% of top answers, whereas merging into the dequantised 4-bit base reproduced the trained model; GGUF Q8_0 kept calibration, Q4_K_M lost 8.7 points of agreement. Re-measure calibration on the exact artifact you ship (after merge and quantisation), not on the training checkpoint.
    Sources: [Shauryagulati/mini-jev](https://github.com/Shauryagulati/mini-jev) (TL;DR table; "5. Deployment: merging and quantization"). Metrics are agreement with Jev, not ground truth; author numbers, not reproduced here.

45. **Low ECE is not evidence the probabilities carry information: compare against trivial baselines** — On 9,193 2048 positions scored by an expectimax oracle, Jev's move distribution had ECE 0.043 but a Brier score (0.7047) statistically indistinguishable from a uniform guess over legal moves (0.7135), and replacing its magnitudes with rank frequencies scored better, so only the ordering was informative; offered all four directions, it picked illegal moves more often than chance. In a pre-registered BTC test, the 4-hour direction call was right 47.3% (95% CI 46.4–48.3%), below "always up" at 50.9%, with regime Brier 0.848 against 0.466 for the base rate. A 63-dataset field test found 3.5% of answers wrong at confidence ≥0.9 overall but 17% on HateXplain. Before thresholding, report Brier/accuracy next to the base-rate, uniform and simple-heuristic baselines on your own data; keep action legality and arithmetic in code.
    Sources: [ameya690/jev-2048](https://github.com/ameya690/jev-2048) (Results 4 and 5); [Joshua7792/jev-eval-harness](https://github.com/Joshua7792/jev-eval-harness) (README; [results](https://github.com/Joshua7792/jev-eval-harness/blob/main/docs/results.md)); [kevalshah120/jev-field-test](https://github.com/kevalshah120/jev-field-test) ([findings](https://github.com/kevalshah120/jev-field-test/blob/main/docs/JEV-FINDINGS.md) §2, §4). Author numbers, not reproduced here.

46. **Adding a "none of these applies" option trades one error for another; measure both** — On CaseHOLD with an abstain condition (5,314 items; in 1,670 the correct holding is swapped for a similar one from another case and a sixth "none applies" option is offered), Jev 1.14 had the lowest rate of committing to a wrong holding when the right one was absent (30%, vs 41–61% for the other decision models and 62–86% for most generative LLMs), but also the highest rate of choosing "none" when the right answer was present (26%, vs 2–10% for every other model). Report wrong-when-absent and false-abstention separately, tune the threshold on "none" against your cost of each, and do not read a low wrong-pick rate as better accuracy.
    Sources: [mmikaildemir/commit-or-abstain](https://github.com/mmikaildemir/commit-or-abstain) ([`final_stats.json`](https://github.com/mmikaildemir/commit-or-abstain/blob/main/final_stats.json): `wrong_when_absent`, `false_none`). Author numbers, recomputable from the published logs; not reproduced here.

47. **Separate human reviews from outright denials when measuring a permission gate** — Of 476 commands labelled safe in a 1,007-command benchmark, Jev 1.13 allowed 175, referred 181 for review (38.0%), and denied 120 (25.2%). The reported 63.2% is the share that did not pass automatically: it combines reviews and denials. The rules-only baseline stopped 89.9% of safe commands. On a different denominator, Jev 1.13 allowed 15 of 333 commands labelled dangerous (4.5%). Report reviews, false denials, and dangerous passes separately: they represent different costs.
    Sources: the authors’ [Jev 1.13 confusion matrix](https://github.com/Daewooki/decision-agent-lab/blob/f4d6128be6e6ce68b3dcd14940bd0f144b206eca/results/summary/gate/confusion/typesafe__jev-1.13.0.csv) and [cross-method results](https://github.com/Daewooki/decision-agent-lab/blob/f4d6128be6e6ce68b3dcd14940bd0f144b206eca/results/summary/gate/headline.csv). These counts are from the published tables; the benchmark was not rerun here.

48. **A zero-shot decision model can lose to a cheap supervised baseline on your test split and still win under distribution shift; measure both** — On 5,938 Croatian retail product names (10 categories), TF-IDF + logistic regression trained on 20,777 labels reached 96.7% and BERTić 96.5%, both significantly above Jev 1.14 at 93.8% (McNemar + Holm); TF-IDF needed about 5,000 labels to match Jev. On a split where no test brand appears in training, the order flipped: Jev 94.3% beat TF-IDF 92.7% and BERTić 92.1% significantly. If you have labels, train the cheap baseline first, but also build a held-out split for the shift you expect (new brands, new products, new phrasing) before choosing.
    Sources: [senko/classification-demo](https://github.com/senko/classification-demo) ([`results/report/report.md`](https://github.com/senko/classification-demo/blob/main/results/report/report.md): main test set, label curve, "Unseen brands: brand split"). Author numbers, not reproduced here.

49. **Never let a judge score the system it powers** — In an ESCI product-search study, each judge rated the run reranked by itself almost perfectly (Jev 0.983, Gemma 0.987), because the ranking already reflects its own opinion. When you use Jev both as a reranker and as a relevance judge, exclude the judge's own reranker from its agreement numbers, or judge with a different model plus a human-labelled sample.
    Sources: [rickcrawford/jev-relevancy](https://github.com/rickcrawford/jev-relevancy) ([`docs/results.md`](https://github.com/rickcrawford/jev-relevancy/blob/main/docs/results.md), judge-by-run table). Author numbers, not reproduced here.

50. **Test whether fusing the first-stage order back into a reranker helps.** Of 135 synthetic questions, 110 had a gold chunk; the other 25 were unanswerable and excluded from Recall@1. The first-ranked chunk was correct for 62/110 with hybrid retrieval, 101/110 with Jev 1.14 reranking and 99/110 with the 7B LLM reranker. Fusing the Jev and hybrid orders by RRF (k = 60) reduced that to 72/110. Compare direct reranking and fusion on your own labelled set.
    Sources: [per-question rankings](https://github.com/Guilherme-pxt/hybrid-search-rag/blob/120e3e7058471ebd83883b2bfe532127deffb751/results/jev/per_question.jsonl) · [aggregate metrics](https://github.com/Guilherme-pxt/hybrid-search-rag/blob/120e3e7058471ebd83883b2bfe532127deffb751/results/jev/retrieval_metrics.json). Counts were checked against the published results; neither retrieval nor model inference was rerun.

51. **Pin the model version and regression-test Score questions and paraphrases before you move an alias** — A daily drift tracker sending the same frozen 1,472 questions to every decision model found that Jev 1.13 → 1.14 changed the top answer on 5.8% of questions (noise floor 0.6–1.1%), but unevenly: Noul 2.3%, Choice 2.9%, Score 13.5%. Within 1.14 alone, rewording the instructions flipped 7.6% of answers versus 1.6% for shuffling the option order. Call a dated model name (not `jev-latest`) in production, keep a small labelled regression set weighted toward Score questions and alternative phrasings, and re-fit Score cut-offs whenever the version or the prompt wording changes.
    Sources: [bomliu/decision-drift](https://github.com/bomliu/decision-drift) ([2026-10-28 daily report](https://github.com/bomliu/decision-drift/blob/main/reports/2026-10-28-daily.md): per-model summary, "Positive control: Jev 1.13 vs 1.14"). Author numbers, not reproduced here.

52. **Run every Choice question in both option orders before you trust a preference** — A counterfactual bias audit of 134,772 Jev answers found that the option listed first gains +22.6 percentage points in `jev-1.13.0` and +12.5 in `jev-1.14.0` on pairwise Choice tasks, which is larger than most of the demographic effects it measured (3–15 pp). The same audit found that a single identity word moves predicted preferences by up to 58 pp while race-associated names move them by only +0.2 pp, and that even "placebo" sentences (favourite colour) can shift an answer by ~20 pp. For any Choice used to rank or compare people, items or vendors, query both orders and average, keep a placebo / no-identity control, and do not read small differences as real without a correction for multiple tests.
    Sources: [isaacbitran/jev-bias-audit](https://github.com/isaacbitran/jev-bias-audit) (README "Findings" 1–7; [REPORT.md](https://github.com/isaacbitran/jev-bias-audit/blob/main/REPORT.md)). Author numbers, not reproduced here.

53. **Write gate rules with explicit boundaries and examples, not a one-line definition, and give the gate the context the rule depends on** — In a policy-gate study of coding-agent tool calls (2,643 synthetic invocations, 28 rule templates, ~1.3M requests, sealed holdout), the same Jev 1.14 went from 89.38% recall / 2.90% false-positive rate / 32.54% of clean actions interrupted with the product's definition-only rule text to 98.20% / 0.83% / 4.76% when the rules spelled out boundaries with positive and negative examples (Jev 1.13: 85.28 / 2.52 → 97.39 / 0.82); on one rule ("DM a specific person on Slack") recall went from 8.16% to 97.96%. Most decision models gained, but not all (one got worse), so A/B the rule text per model. A human audit of the remaining misses found a third had no deciding fact in the action itself (e.g. whether a push target is the project's own remote); adding that trusted context raised Jev 1.14 from 16 to 23 of 26 on those cases. Version your rule text like code, test it on allow-side traffic too (see #47), and inject the project configuration the rule refers to.
    Sources: [agentapprove/decision-policy-rules](https://github.com/agentapprove/decision-policy-rules) ([`results/paper-data/holdout_ci.csv`](https://github.com/agentapprove/decision-policy-rules/blob/main/results/paper-data/holdout_ci.csv); [AUDIT-JEV-1-14-MISSES.md](https://github.com/agentapprove/decision-policy-rules/blob/main/rounds/r4/AUDIT-JEV-1-14-MISSES.md)). Author numbers, not reproduced here.

54. **Scoring a model against Jev's labels measures agreement with Jev, not accuracy; keep a hand-labelled set before you replace or distil it** — A waste-sorting video project that distils Jev 1.14 boxes into a YOLO11s student reports every number as agreement with Jev (a second Jev run scores mAP@0.5 0.95–0.97 against the first; the free d3 0.53–0.69; the 40 ms student 0.02–0.10), and says plainly that true accuracy is unmeasured until frames are hand-labelled; it also notes the student's best epoch was picked on one of the two test videos. A CPU proxy that takes over repeated questions from Jev likewise graduates and demotes students on agreement with the lead (out-of-fold, Wilson lower bound, rolling 100-request audits). Agreement tells you the copy is faithful, not that the teacher is right: label a few hundred items by hand, report the teacher's own run-to-run agreement as the ceiling, and never pick checkpoints on the evaluation data.
    Sources: [sipelepis/basura-vision](https://github.com/sipelepis/basura-vision) (benchmark table and "True accuracy is not measured yet"); [Endgame-Labs/understudy · graduation.md](https://github.com/Endgame-Labs/understudy/blob/main/docs/graduation.md). Author numbers, not reproduced here.
