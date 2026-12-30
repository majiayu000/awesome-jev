# Ticket routing / 工单路由

[English](#english) · [中文](#中文) · [Live mode](#live-mode) · [Concepts](../guides/start.md)

## English

This example teaches the complete path from input to a proposed queue. It uses Python 3.10+ and only the standard library. It does not move a ticket, issue a refund, or execute model-generated commands.

Run from the repository root:

```bash
python3 examples/ticket_routing.py
python3 examples/ticket_routing.py --threshold 0.99
python3 -m unittest discover -s examples -v
```

The first command prints `mode: demo_fixture_not_a_model_result` and proposes `billing`. The second raises an **illustrative** threshold and prints `human_review`. Both read the same hand-authored synthetic fixture; neither contacts a model. Demo mode rejects `--ticket` and `--model`: the fixture cannot classify new text or compare models.

In the fixture, billing has probability 0.90 across three options, which gives Choice confidence 0.85. The [Score](https://docs.typesafe.ai/primitives/score) for frustration is 0.4 on a 0–2 scale: its probabilities are 0.6 for level 0 and 0.4 for level 1. The legend in the output names the levels. Neither number comes from a model run.

The request contains three independent questions about the same ticket: department (Choice), frustration (Score), and urgency (Noul). Only department controls the proposed queue. The code validates the Choice type, recognized options, finite confidence, probability keys, normalization, and selected maximum. It also compares the selected probability to the one implied by the [Choice confidence formula](https://docs.typesafe.ai/confidence#how-confidence-is-calculated), allowing one percentage point for rounding. A contradictory confidence is a malformed response, even when it clears the threshold. These checks do not establish semantic correctness. The other answers are printed for inspection, not treated as validated action permissions. If your output encoding cannot represent the original text, the report uses JSON Unicode escapes. Parsing the JSON recovers the same text.

## 中文

这个示例展示从输入、模型请求到队列建议的完整流程。只需要 Python 3.10+ 标准库，不需要安装依赖。程序不会真的移动工单、退款或执行模型生成的命令。

在仓库根目录运行：

```bash
python3 examples/ticket_routing.py
python3 examples/ticket_routing.py --threshold 0.99
python3 -m unittest discover -s examples -v
```

第一条显示 `demo_fixture_not_a_model_result` 并建议 `billing`；第二条提高**演示阈值**后转为 `human_review`；第三条运行离线测试。

演示数据给 billing 的概率是 0.90，三个选项对应的 Choice 置信度是 0.85。情绪 Score 是 0–2 量表上的 0.4，不是「有 40% 的概率烦躁」：0 级和 1 级的概率分别为 0.6 和 0.4，输出里的 legend 说明每一级的含义。

两个演示命令使用同一份人工编写的数据，不调用模型。离线模式不接受 `--ticket` 或 `--model`：固定样例不能分类新工单，也不能用于比较模型。真实调用一次询问部门、情绪和紧急性；只有部门 Choice 用于建议队列。代码校验 Choice 类型、选项、有限置信度、概率键、归一化与最大值。报告的置信度按公式换算出的最高概率，与所选项概率的差距若超过一个百分点，示例会将响应判为无效。这个容差用于处理舍入；这些检查不能保证语义判断正确。其余输出只展示，不用于动作授权。若终端或管道的输出编码无法表示原文，报告会改用 JSON 的 Unicode 转义，解析后仍可得到原文。

## Live mode

真实调用需要 TypeSafe API 访问权限与密钥，可能产生费用。先查看[官方快速入门](https://docs.typesafe.ai/introduction/quickstart)和账户中的当前额度/计费说明。默认只发送仓库内的合成工单，不发送真实客户资料。

真实调用必须完整输入 `--live`；缩写会报错，不会发出请求。

Spell out `--live` to opt in; abbreviated flags are rejected before sending a request. A live request requires a TypeSafe API key and may incur charges. The prompt below reads your key without putting its literal value in shell history. Never commit credentials. The default ticket is synthetic.

```bash
export TYPESAFE_API_KEY="$(python3 -c 'import getpass; print(getpass.getpass("TypeSafe API key: "))')"
python3 examples/ticket_routing.py --live
unset TYPESAFE_API_KEY
```

To use other **non-sensitive synthetic** text, add `--ticket "The integration returns an error."` together with `--live`. Command-line text can appear in shell history. To reproduce an evaluation, select an available pinned model with `--model`; the tutorial defaults to `jev-latest` for onboarding. Live answers can differ from the fixture and across model versions. A live JSON report records the exact selector sent to the API as `requested_model`; the demo reports `null`. This field does not identify the version that served an alias.

真实结果不保证与演示相同。自定义输入仅用于非敏感的合成数据，命令行文本可能进入历史记录。`--model` 可以指定账户中可用的固定版本；默认 `jev-latest` 便于入门，但不适合作为可复现评测的唯一版本记录。JSON 报告的 `requested_model` 会记录实际请求的模型名；离线演示中为 `null`。若使用别名，该字段不能证明最终提供服务的模型版本。

| Situation / 情况 | Behavior / 行为 |
| --- | --- |
| Demo, no key / 离线模式 | Fixed, clearly labeled fixture; no network / 固定且显式标注的数据，无网络调用 |
| Missing key / 缺少密钥 | No request; error and review fallback / 不发送请求，报错并回退 |
| HTTP 202 Accepted or 206 Partial Content / 请求仍在处理或仅返回部分内容 | No final queue proposal, even if the body looks complete; no polling or retry / 即使正文看起来完整也转人工复核，不轮询、不重试 |
| HTTP error, timeout, or incomplete fixed-length body / HTTP 错误、超时或定长响应未收全 | Error and review fallback; no automatic retries / 报错并回退，不自动重试 |
| Repeated key inside a JSON object / 同一 JSON 对象含重名字段 | Ambiguous response; no proposal, review fallback and exit code 2 / 响应含义不明确，不生成路由建议，转人工复核并以 2 退出 |
| Bare `NaN`, `Infinity`, or `-Infinity` anywhere in a response / 响应含非 JSON 数值常量 | Invalid JSON; no proposal, review fallback and exit code 2 / 响应不是有效 JSON，不生成队列建议，转人工复核并以 2 退出 |
| Malformed department response / 部门响应无效 | `human_review`; exit code 2; `answers` is `null` to avoid echoing rejected data / 转人工复核，以 2 退出，`answers` 为 `null`，不回显无效数据 |
| Two or more options share the highest probability / 多个选项的最高概率相同 | `human_review` with reason `tied_top_probability`, even if confidence meets the threshold. The valid answers remain in the report; exit code 0. / 即使达到阈值也转人工复核；保留有效答案，退出码为 0 |
| Low confidence or `other` / 低置信度或其他类别 | `human_review`; exit code 0 because abstention is expected / 合法回退，退出码 0 |
| Unique supported choice with confidence at or above the threshold / 受支持的选项概率唯一最高，且置信度达到或超过阈值 | Print a proposed queue only. The demo proposes `billing` at `--threshold 0.85` and `human_review` at `--threshold 0.8501`. / 只打印建议，不执行。离线示例的阈值设为 0.85 时建议 `billing`，设为 0.8501 时转人工复核。 |

The HTTP call uses the official `https://api.typesafe.ai/v1/systemone` endpoint, a 20-second socket timeout, a bounded response size, and refuses redirects. It makes one attempt. A socket timeout is not a whole-process deadline. Provider error bodies, credentials, and request headers are not printed. No live API call was made while preparing this example.

`0.65` is an arbitrary teaching threshold, not a recommended production setting or a 65% accuracy claim. Build a labeled development/test split and compare error rates and abstentions before using a threshold. See [confidence](https://docs.typesafe.ai/confidence). 离线测试通过不代表真实模型达到某个准确率，也不代表生产就绪。
