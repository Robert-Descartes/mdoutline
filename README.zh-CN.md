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
pip install mdoutline            # 从 PyPI 安装
playwright install chromium      # 一次性浏览器下载（约 170 MB）
```

需要隔离的 CLI 安装时，也可以使用 `pipx install mdoutline` 或 `uv tool install mdoutline`。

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

Word 输出把 `$...$` / `$$...$$` 写成可编辑的 Word 原生公式（OMML），嵌入图片（PNG/JPEG/GIF/BMP/TIFF 直接嵌入，SVG/WebP 经 Chromium 光栅化），把 mermaid 图表转成图片，使用 Word 内置“标题 1”至“标题 6”样式并写入书签与站内超链接，同时生成 TOC 域与页眉页脚域。`book.toml` 的 `[docx]` 表提供 `gongwen`（默认）与 `github` 两套内置主题；完整配置、主题说明与当前限制见 [docs/word.zh-CN.md](docs/word.zh-CN.md)。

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

PyMuPDF 采用 AGPL-3.0（Artifex 提供商业授权）；再分发包含该依赖的打包产物前请核对其条款。依赖许可与再分发注意事项见 [THIRD_PARTY.md](THIRD_PARTY.md)。

## 开发

```bash
pip install -e .              # 从本仓库检出版本做 editable 安装
python tests/test_smoke.py    # 端到端：构建示例书并逐个检查书签落页
python tests/test_docx.py     # Word 导出：样式、OMML 公式、图片、mermaid、TOC 域
```

## 协议

[MIT](LICENSE)
