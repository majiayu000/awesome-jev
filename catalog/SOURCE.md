# 资料来源与维护

[FULL.md](FULL.md) 按类别展示收集的资源。同一个仓库或主要链接只展示一次，并保留收集记录中附带的网站和文章链接。不同地址可能仍指向同一项目，发现后可继续整理。

## 数据来源

- [entries.json](entries.json) 保存早期目录数据，初始描述和元数据来自 [hellogumbo/awesome-jev 的 data/projects.json](https://github.com/hellogumbo/awesome-jev/blob/4d05708e3c81c2cc256b644e366f3df1fc4bbb8c/data/projects.json)，记录日期为 2026-09-18。该数据也用于 [awesomejev.com](https://awesomejev.com/)。
- [`docs/data/entries.json`](../docs/data/entries.json) 保存原仓库的 GitHub 采集与补充数据。日期和原始采集文件的限制见[仓库来源说明](../SOURCE.md)。[GITHUB.md](GITHUB.md) 保留其可读记录，便于追溯。

原始 JSON 数据保留用于核对历史来源，不作为当前网页的展示数据，也不代表当前分类与核验状态。当前资源入口统一为 [FULL.md](FULL.md)。网页的资源目录由 [生成脚本](../scripts/build_site.py) 从 `FULL.md` 生成，中文用途说明复用 [README_zh.md](../README_zh.md)。

网页首页的精选卡片在生成脚本的 `TEMPLATE` 中人工维护，不会随目录条目或中文 README 自动更新。精选项目的接入条件与带日期的核对范围见[核对记录](../guides/featured-review.md)。

## 复核 410 条历史目录记录

从上面的固定版本保存 `data/projects.json`，在本仓库根目录将 `source_json` 指向保存的文件。下列命令用 jq 1.7 重建历史快照：按上游分类和显示顺序排列，保留仓库的零星数，没有仓库的条目则记为 `null`。成功时不输出内容，不改写目录。

```sh
source_json=/path/to/projects.json
test "$(git hash-object "$source_json")" = bde01b8768bf2e0b1100b0f00fbf47f9c82355be &&
jq --indent 2 '. as $data | [
  .categories[] as $c |
  [$data.projects | to_entries[] | select(.value.category == $c.id)]
  | sort_by((.value.order == null), .value.order, (.value.repo == null), -(.value.stars // 0), .key)[]
  | .value | {name, description, lang: .language,
      stars: (if .repo then .stars else null end), category: $c.title,
      category_id: $c.id, repo_url: (if .repo then "https://github.com/" + .repo else null end),
      site_url: .site, post_url: (.post // .url), source: "awesomejev.com", snapshot_date: $data.updated}
]' "$source_json" | cmp - catalog/entries.json
```

转换结果与本仓库快照逐字节一致（410 条，184015 字节）。这只复核 `catalog/entries.json` 的来源和转换，不适用于另一份历史数据 `docs/data/entries.json`，也不验证条目中的项目与性能主张。

## 维护

新增或更新资源时，修改 `FULL.md` 中相应条目，保留名称、用途和原始链接。无需与外部目录保持相同内容或更新节奏。原始采集文件记录历史状态，不要求与编辑后的目录完全一致。

修改 `FULL.md` 或 `README_zh.md` 后，在仓库根目录运行 `python3 scripts/build_site.py`，同时提交生成的首页、`docs/categories/` 分类页、`docs/sitemap.xml` 与当前目录 `docs/data/catalog.json`；用 `python3 scripts/build_site.py --check` 检查是否同步。完整流程见 [CONTRIBUTING.md](../CONTRIBUTING.md)。

链接失效时标注状态或更新地址。精简首页时仍保留完整目录中的收集记录。
