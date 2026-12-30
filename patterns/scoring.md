# Scoring, ranking, and confidence

Assign scores or order candidates. Confidence describes a model estimate; calibration checks how that estimate compares with observed correctness.

## References

- [Score](https://docs.typesafe.ai/primitives/score.md) - Official scoring documentation.
- [Confidence](https://docs.typesafe.ai/confidence.md) - Official confidence documentation.
- [jev-rerank-bench](https://github.com/anessbelbati/jev-rerank-bench) - A reranking comparison.
- [Janus](https://github.com/FirasSX914/Janus) - Measure confidence thresholds for routing between models.

## Practical steps

1. Define what each score level means.
2. Evaluate against labeled examples and an appropriate baseline.
3. Check actual error rates at candidate confidence thresholds.
4. Keep exact arithmetic in code.

## Reading a Janus threshold

For accuracy, use a labeled dataset and compare predictions against the gold labels. A live `janus measure --dataset` run can write a routing policy; an offline dataset `--replay` uses previously recorded answers and writes no policy. See the [measurement reference](https://github.com/FirasSX914/Janus/blob/a873b985b71e3f39b7f79c0d8ccb34a71012074f/docs/REFERENCE.md#L7-L36).

With `--log`, there are no gold labels. Janus reports agreement with the selected reference model and does not write a routing policy. If both models choose the same wrong class on every row, agreement is 100% and accuracy is 0%. Adding `--replay` to `--log` does not make it offline: log mode takes precedence and can call the reference for each row after confirmation. Use `--estimate` to inspect the plan without making calls. See the [mode selection](https://github.com/FirasSX914/Janus/blob/a873b985b71e3f39b7f79c0d8ccb34a71012074f/src/janus/cli.py#L103-L120) and [log-mode output](https://github.com/FirasSX914/Janus/blob/a873b985b71e3f39b7f79c0d8ccb34a71012074f/src/janus/cli.py#L244-L273).

[All guides](../SUMMARY.md#使用方法) · [Model limitations](../taxonomy/critique-limits.md)
