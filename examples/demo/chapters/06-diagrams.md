# 6 Diagrams

A fenced `mermaid` block is drawn by an inlined mermaid.js when the page is
printed; the fence source itself never reaches the PDF.

## 6.1 Pipeline

```mermaid
graph TD
  Write[Write Markdown] --> Stitch[mdoutline stitches html]
  Stitch --> Print[Chromium prints pdf]
  Print --> Bookmarks[TOC links to outline]
  Bookmarks --> Reader[Reader jumps exactly]
```

## 6.2 Sequence

```mermaid
sequenceDiagram
  participant U as User
  participant M as mdoutline
  U->>M: mdoutline mybook
  M-->>U: mybook.pdf with exact bookmarks
```
