# 生成 Word 文档（docx）

`mdoutline docx` 把 Markdown 文件或书目录转换为带样式的 Word 文档，与 PDF 输出共用同一套 Markdown 解析、章节划分、标题锚点与图片路径解析。安装方式、共享的 `[book]` 配置与 PDF 命令见 [README](../README.zh-CN.md)。

```bash
mdoutline docx notes.md                         # 默认输出 notes.docx
mdoutline docx examples/demo -o demo.docx
mdoutline docx mybook --config mybook/book.toml
```

Word 输出把渲染后的章节 HTML 映射为 WordprocessingML：

- **标题**：`#` 至 `######` 映射为 Word 内置“标题 1”至“标题 6”，导航窗格与大纲视图自动获得大纲；标题处写入书签，`[见 7.9](#sec-7-9)` 这类站内链接在 Word 中可点击。默认只把 1–2 级标题收进目录，`toc_depth` 可改。
- **公式**：`$...$` 与 `$$...$$` 转成 Word 原生 OMML（Office Math），双击可编辑，不依赖 Microsoft Office 或 MML2OMML.XSL。转换失败时保留 `$...$` 原文并在 stderr 告警；`strict_formulas = true` 时改为失败退出；`formula_mode = "text"` 可整体关闭转换。`aligned` 环境会自动归一化为 `align`；LaTeX 覆盖范围以 latex2mathml 与 mathml-to-omml 两个转换库为准，并非所有宏包语法。
- **图片**：相对路径按章节文件解析；PNG/JPEG/GIF/BMP/TIFF 直接嵌入，SVG/WebP 由 Chromium 光栅化为 PNG；`http(s)` 远程图片会尝试下载（15 秒超时）。默认按内容宽度等比缩放，可用 `image_max_width_cm` 进一步限宽；`alt` 文本写入图片替代文字。
- **mermaid**：```` ```mermaid ```` 围栏由内置 mermaid.js 经 Chromium 渲染后截图为 PNG 嵌入（`mermaid_scale` 控制像素倍率）；渲染失败时该块退回为代码块并告警。
- **封面与目录**：沿用 `[book]` 的 `title`/`subtitle`/`authors`/`date`/`summary`/`cover`/`toc_title`。目录是 Word 的 TOC 域（`TOC \o "1-2" \h \z \u`），默认写入 `w:updateFields`，Word 打开时会更新域；也可以在 Word 中右键目录选择“更新域”或按 F9（WPS/LibreOffice 可能只显示占位提示，需要手动更新）。目录页码由 Word 的排版结果决定，与 PDF 的分页不保证一致；封面页不显示页眉页脚。
- **页眉页脚**：支持 `header_left`、`header_right`、`footer_format` 的 `{title}`、`{subtitle}`、`{page}`、`{pages}` 占位符，其中页码与总页数使用 PAGE / NUMPAGES 域。

## [docx] 配置

Word 专有配置放在 `book.toml` 的 `[docx]` 表；与 PDF 共用的键仍放在 `[book]`。`[book]` 中显式设置的页边距、`page_format`、页眉页脚格式会覆盖主题默认值，未设置时使用主题默认值。`css` 与 `settle_ms` 只对 PDF 生效；`browser_path`（或环境变量 `MDOUTLINE_BROWSER`）同样用于 Word 路径里的 mermaid 与矢量图片渲染。

| 键 | 默认值 | 含义 |
|---|---|---|
| `theme` | `"gongwen"` | 内置主题：`gongwen` 或 `github` |
| `body_font` | 主题默认 | 正文字体（中文 East Asian 字体名）；空串表示沿用主题 |
| `heading_font` | 主题默认 | 所有级别标题的字体；空串表示沿用主题 |
| `title_font` | 主题默认 | 封面标题字体；空串表示沿用主题 |
| `body_size_pt` | `0` | 正文字号（pt）；`0` 表示沿用主题 |
| `line_spacing` | `0` | 行距倍数（如 `1.5`）；`0` 表示沿用主题 |
| `image_max_width_cm` | `0` | 图片最大宽度（cm）；`0` 表示占满内容宽度 |
| `formula_mode` | `"omml"` | `omml` 为原生公式；`text` 保留 LaTeX 原文 |
| `strict_formulas` | `false` | `true` 时任一公式转换失败即终止构建 |
| `mermaid_scale` | `2.0` | mermaid 与 SVG/WebP 截图的像素倍率 |
| `toc_depth` | `2` | 目录域包含到第几级标题（1–6） |
| `update_fields` | `true` | 在 `settings.xml` 写入 `w:updateFields`，请 Word 打开时更新域 |

```toml
[docx]
theme = "github"          # 或 "gongwen"
# body_font = "微软雅黑"
# heading_font = "微软雅黑"
# title_font = "微软雅黑"
# body_size_pt = 11
# line_spacing = 1.5
# image_max_width_cm = 14
# formula_mode = "omml"   # 或 "text"
# strict_formulas = false
# mermaid_scale = 2.0
# toc_depth = 2
# update_fields = true
```

## 内置主题

- `gongwen`（默认）：参照 GB/T 9704-2012 的版式要点——A4、页边距上/下/左/右 37/35/28/26 mm、正文三号仿宋、固定行距 28.8 pt、首行缩进 2 字符、标题依次黑体/楷体/仿宋加粗、页脚 `— 页码 —`。
- `github`：简洁的技术文档风格——微软雅黑 / Segoe UI 无衬线标题、11 pt 正文、1.5 倍行距、浅灰表格线、浅灰代码底纹、标题 1/2 带底部分隔线。

主题只指定字体名称，不嵌入字体文件；阅读端使用本机已安装的字体，缺少时可在 `[docx]` 用 `body_font`、`heading_font`、`title_font` 改为本机可用字体。

## 当前限制

HTML 表格的 `colspan`/`rowspan` 未处理；公式与图片所在段落会把主题的固定行距放宽为“最小值”，避免内容被裁切，因此这些段落的分页与纯文字段落略有差异；目录页码依赖 Word 更新域；脚注未支持；复杂 LaTeX 语法取决于上述转换库。
