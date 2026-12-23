# 书单

编辑根目录的 [`Read.md`](Read.md)。沿用原有年份标题、八列表格与年度总结格式，最后更新日期取自 front matter 的 `update`。

```sh
python3 build.py
python3 -m http.server 8000 --directory dist
```

构建只使用 Python 3 标准库。预览地址为 <http://localhost:8000/>，也可直接打开 `dist/index.html`。

[`config.json`](config.json) 保存桌面端和手机端的列设置、筛选短码和印章。推送到 `main` 后，GitHub Actions 将 `dist/` 发布到现有的 GitHub Pages 仓库。旧 `/Read/` 链接会带着查询参数和锚点跳转到 `/`。

部分样式沿用 [Hexo Theme Keep](https://github.com/XPoet/hexo-theme-keep)，其许可证见 [LICENSE](LICENSE)。霞鹜文楷 GB 的许可证见 [OFL.txt](assets/OFL.txt)。
