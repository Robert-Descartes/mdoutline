# mdoutline

[English](README.md) | **简体中文**

**Markdown 章节文件 → 一份带精确大纲书签的可印刷 PDF，或一份带内置样式的 Word 文档。**

给它一个 Markdown 文件，或一个装着 `*.md` 章节文件的目录：它把内容拼成一份带样式的 HTML（封面、可点击目录、页眉页脚），用 Chromium 引擎打印成 PDF，并写入 PDF 大纲——每个标题都会出现在 PDF 阅读器的书签面板里，且**按构造保证落在正确的页上**。

## 为什么需要它

Chromium 的打印到 PDF 会丢掉文档大纲：产出的 PDF 没有书签。常见补救办法是按字号反猜标题页码，分页一漂移就失效。

mdoutline 走了另一条路：渲染出的目录由内部超链接组成，Chromium 打印时会把每个链接解析成具体页码。写书签的步骤只是把这些 GoTo 链接标注从 PDF 里读回来——每个标题的目标页本来就存在文件里，因此书签位置精确、不受字体与分页变化影响。只有未进目录的标题才回退到字号启发式。

默认主题开箱即用地支持中英混排（正文衬线、标题无衬线、面向打印的表格与代码块），纯西文文档同样适用。LaTeX 公式与 mermaid 图表同样开箱即用（见[数学公式与图表](#数学公式与图表)）。

同一份 Markdown 还可以用 `mdoutline docx` 导出带内置主题样式的 Word（.docx）文档，公式为可编辑的 Word 原生公式（见[生成 Word 文档](#生成-word-文档docx)）。

## 安装

需要 Python 3.10+。

```bash
pip install .                    # 从本仓库检出版本安装
playwright install chromium      # 一次性浏览器下载（约 170 MB）
```

mdoutline 尚未发布到 PyPI；发布之后 `pip install mdoutline` 即可直接使用。

想用本机已有的 Chrome/Chromium/Edge 而不是内置浏览器：

```bash
export MDOUTLINE_BROWSER="/path/to/chrome"
```

## 快速上手

```bash
mdoutline notes.md                     # 单个 Markdown 文件
mdoutline examples/demo -o demo.pdf    # 装着章节文件的目录
mdoutline docx examples/demo -o demo.docx   # 同一本书导出 Word 文档
```

这一条命令原子地跑完三个阶段——重新渲染不可能留下一份丢书签的 PDF。SRC
可以是：

- **单个 Markdown 文件**：文中每个 `#` 标题充当一章、每个 `##` 充当小节，
  两级都进书签；
- **一本"书"**：一个按文件名排序的章节目录，外加可选的 `book.toml`：

```
mybook/
  book.toml
  chapters/
    01-绪论.md
    02-方法.md
    03-结果.md
```

  运行 `mdoutline mybook/chapters -o mybook.pdf`（或在 `mybook/` 下直接
  `mdoutline chapters`）；在单个文件旁边放一份 `book.toml` 同样生效。

## 配置（book.toml）

所有键放在 `[book]` 下，全部可选：

| 键 | 默认值 | 含义 |
|---|---|---|
| `title` | 目录名 | 封面标题、页眉标题 |
| `subtitle` | — | 封面副标题，页眉右侧 |
| `authors` | — | 封面信息表 |
| `date` | 今天 | 封面信息表 |
| `summary` | — | 封面摘要段 |
| `lang` | `"zh-CN"` | 文档的 `<html lang>` |
| `cover` | `true` | 是否渲染封面页 |
| `toc_title` | `"Contents"` | 目录页标题 |
| `header_left` / `header_right` | `"{title}"` / `"{subtitle}"` | 页眉左右栏；支持 `{title}`、`{subtitle}` 占位符 |
| `footer_format` | `"{page} / {pages}"` | 页脚；支持 `{page}`、`{pages}` 占位符 |
| `page_format` | `"A4"` | 任意 Chromium 页面格式（`A4`、`Letter`…） |
| `margin_top_mm` … `margin_right_mm` | 18/16/16/16 | 四边页距（mm） |
| `css` | — | 追加在主题之后的额外 CSS 文件 |
| `browser_path` | — | Chromium 可执行文件（环境变量 `MDOUTLINE_BROWSER` 优先） |
| `settle_ms` | `500` | 字体加载后的等待毫秒数；分页不稳定时调大 |

## 命令

```
mdoutline SRC [-o OUT.pdf] [--config book.toml] [--keep-html]
    默认命令：拼接 + 打印 + 书签，一次原子完成；
    SRC 为 Markdown 文件、章节目录或书目录

mdoutline build SRC [-o OUT.html] [--config book.toml]
    Markdown → 带样式 HTML（封面、目录、节锚点）

mdoutline render IN.html [-o OUT.pdf] [--config book.toml]
    HTML → PDF（不写书签）

mdoutline bookmarks IN.pdf --html IN.html
    给已有 PDF 写入大纲书签

mdoutline docx SRC [-o OUT.docx] [--config book.toml]
    Markdown → 带内置样式的 Word 文档（公式为原生 OMML）
```

## 标题锚点规则

数字编号标题保留可读锚点：`# 7 标题` → `sec-7`、`## 7.9 小节` →
`sec-7-9`，跨章链接写 `[见 7.9](#sec-7-9)` 即可。其他标题生成 slug 锚点。
若两个标题生成了相同锚点（例如小节号重复），第二个自动加 `-2` 后缀并在
stderr 打警告——重复编号从"悄悄劫持目录链接"降级为"提醒你改编号"。

## 数学公式与图表

行内 LaTeX 公式（`$E = mc^2$`）与块级公式（`$$...$$`）由内置 KaTeX 排版，
```` ```mermaid ```` 围栏块由内置 mermaid.js 绘制。两者都内联进生成的
HTML，全程离线；且只有书中真的用到才会注入——没有公式和图表的书不注入这两个资源包（仅多一个约 2.3 KB 的渲染就绪脚本）。章节里的相对图片路径（`![](pic.png)`）按章节文件所在目录解析并
重写为绝对 file URI，图片不会因 HTML 落在临时目录而断链。会被公式模式误吞的字面美元金额（如价格区间）用反斜杠转义（写成 `\$5-\$10`）。标题里的公式在正文中正常排版；目录与 PDF 大纲中省略公式部分，以保证书签匹配精确。内置资源的版本
钉定、协议与载荷校验和见 [THIRD_PARTY.md](THIRD_PARTY.md)。

## 生成 Word 文档（docx）

```bash
mdoutline docx notes.md                         # 默认输出 notes.docx
mdoutline docx examples/demo -o demo.docx
mdoutline docx mybook --config mybook/book.toml
```

Word 输出与 PDF 共用同一套 Markdown 解析、章节划分、标题锚点与图片路径解析，再映射为 WordprocessingML：

- **标题**：`#` 至 `######` 映射为 Word 内置“标题 1”至“标题 6”，导航窗格与大纲视图自动获得大纲；标题处写入书签，`[见 7.9](#sec-7-9)` 这类站内链接在 Word 中可点击。默认只把 1–2 级标题收进目录，`toc_depth` 可改。
- **公式**：`$...$` 与 `$$...$$` 转成 Word 原生 OMML（Office Math），双击可编辑，不依赖 Microsoft Office 或 MML2OMML.XSL。转换失败时保留 `$...$` 原文并在 stderr 告警；`strict_formulas = true` 时改为失败退出；`formula_mode = "text"` 可整体关闭转换。`aligned` 环境会自动归一化为 `align`；LaTeX 覆盖范围以 latex2mathml 与 mathml-to-omml 两个转换库为准，并非所有宏包语法。
- **图片**：相对路径按章节文件解析；PNG/JPEG/GIF/BMP/TIFF 直接嵌入，SVG/WebP 由 Chromium 光栅化为 PNG；`http(s)` 远程图片会尝试下载（15 秒超时）。默认按内容宽度等比缩放，可用 `image_max_width_cm` 进一步限宽；`alt` 文本写入图片替代文字。
- **mermaid**：```` ```mermaid ```` 围栏由内置 mermaid.js 经 Chromium 渲染后截图为 PNG 嵌入（`mermaid_scale` 控制像素倍率）；渲染失败时该块退回为代码块并告警。
- **封面与目录**：沿用 `[book]` 的 `title`/`subtitle`/`authors`/`date`/`summary`/`cover`/`toc_title`。目录是 Word 的 TOC 域（`TOC \o "1-2" \h \z \u`），默认写入 `w:updateFields`，Word 打开时会更新域；也可以在 Word 中右键目录选择“更新域”或按 F9（WPS/LibreOffice 可能只显示占位提示，需要手动更新）。目录页码由 Word 的排版结果决定，与 PDF 的分页不保证一致；封面页不显示页眉页脚。
- **页眉页脚**：支持 `header_left`、`header_right`、`footer_format` 的 `{title}`、`{subtitle}`、`{page}`、`{pages}` 占位符，其中页码与总页数使用 PAGE / NUMPAGES 域。

### [docx] 配置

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

### 内置主题

- `gongwen`（默认）：参照 GB/T 9704-2012 的版式要点——A4、页边距上/下/左/右 37/35/28/26 mm、正文三号仿宋、固定行距 28.8 pt、首行缩进 2 字符、标题依次黑体/楷体/仿宋加粗、页脚 `— 页码 —`；只命名本机字体（仿宋、黑体、楷体、宋体），不嵌入字体文件。
- `github`：简洁的技术文档风格——微软雅黑 / Segoe UI 无衬线标题、11 pt 正文、1.5 倍行距、浅灰表格线、浅灰代码底纹、标题 1/2 带底部分隔线。

两套主题都是本项目的原创 OOXML 样式定义，没有复制第三方 CSS 或素材，也没有嵌入任何字体文件；阅读端使用本机已安装的字体，缺少时可用 `[docx]` 的 `body_font`、`heading_font`、`title_font` 改为本机可用字体。

当前限制：HTML 表格的 `colspan`/`rowspan` 未处理；公式与图片所在段落会把主题的固定行距放宽为“最小值”，避免内容被裁切，因此这些段落的分页与纯文字段落略有差异；目录页码依赖 Word 更新域；脚注未支持；复杂 LaTeX 语法取决于上述转换库。

## 依赖与协议

mdoutline 本体采用 MIT 协议，Python 源码不含第三方代码拷贝；生成的文档
可能内嵌 vendored 前端资源（见 [THIRD_PARTY.md](THIRD_PARTY.md)）。运行时
依赖七个 PyPI 包（安装时各自拉取）：

| 包 | 协议 | 作用 |
|---|---|---|
| markdown | BSD-3-Clause | Markdown → HTML |
| pymdown-extensions | MIT | `~~删除线~~` 标记、数学解析、mermaid 围栏 |
| playwright | Apache-2.0 | 驱动 Chromium 打印引擎 |
| pymupdf | **AGPL-3.0** | 读目录链接标注、写大纲书签 |
| python-docx | MIT | 生成 Word 文档（WordprocessingML） |
| latex2mathml | MIT | LaTeX → MathML，用于 Word 原生公式 |
| mathml-to-omml | MIT | MathML → OMML，用于 Word 原生公式 |

需要留意的是 PyMuPDF：它本身是 AGPL-3.0（Artifex 提供商业授权）。本地
运行 mdoutline 生成自己的 PDF 不分发任何东西，不触发 AGPL 义务；但若把
mdoutline **连同依赖打包分发**（容器镜像、冻结应用），该分发在 PyMuPDF
环节受 AGPL 条款约束，基于此类打包的网络服务还会落入 AGPL 的源码披露
条款。若需要彻底消除该注意点，欢迎贡献一个宽松协议的 PDF 后端。

## 开发

```bash
pip install -e .
python tests/test_smoke.py    # 端到端：构建示例书并逐个检查书签落页
python tests/test_docx.py     # Word 导出：样式、OMML 公式、图片、mermaid、TOC 域
```

## 协议

[MIT](LICENSE)
