# Bundle Doctor

发布 DSH 插件前跑一遍，少踩我们踩过的坑。

## 检查什么

- `package.json`：name/version、`dsh.bundle.patch`、`exports`、`files`
- `cordis.patch.yml`：文件存在、有 `insert`/`patch`、包名和 patch 行对得上
- `index.js`：存在、`node --check` 语法检查
- 图标：存在、≤256 KiB；SVG 会提示“DSH 接受，但 awesome-dsh-plugin 商店图要 PNG/JPEG/WebP”
- `locale/*.json`：`meta.title` / `description` / `detail`，detail 文件存在
- `README.md`
- 可选 GitHub 仓库：public、创建满 1 天、有 `dsh-plugin` topic
- 生成 awesome-dsh-plugin 的 YAML 条目

## 用法

```text
bundle_doctor path="D:\work\my-plugin" repo="owner/my-plugin" category="tools"
```

只看 JSON：

```text
bundle_doctor path="..." repo="..." json=true
```

返回 `PASS` / `WARN` / `FAIL`，并打印市场 YAML。

## 边界

- 本地检查不联网；只有传 `repo` 才查 GitHub API（公共仓库，无 token）。
- GitHub API 有速率限制；查不到时给 warn，不阻塞本地检查。
- 不验证插件行为、不跑安装、不代替人工 review。
- `node --check` 需要 `node` 在 PATH 或 `NODE_EXECUTABLE` 指向它。
- Python 不在 PATH 时设 `DOCTOR_PYTHON`。
