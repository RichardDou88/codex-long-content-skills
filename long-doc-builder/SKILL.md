---
name: long-doc-builder
description: >-
  Long document (.docx / .pdf) page-by-page construction workflow with mandatory context compression.
  Use when: (1) User asks to create a long, multi-page, extensive, or comprehensive document,
  (2) The agent estimates the document will exceed 3 pages,
  (3) Context window pressure is detected during document creation, or auto-compression has failed.
  This skill works alongside the documents skill and enforces a checkpoint-and-compress discipline
  to prevent context overflow that would otherwise stall the conversation.
---

# Long Document Builder

## 概述

本 skill 强制在构建多页 .docx / .pdf 文档时采用「逐页保存 + 上下文压缩」的工作流，
防止长时间对话中上下文溢出导致模型卡死。它不替代 documents skill，而是作为其
上下文管理层叠加使用。

## 何时激活

满足以下任一条件时，必须在开始构建文档前激活本 skill：

- 用户明确要求创建「长」「多页」「详细」「完整报告」「综合」等文档
- 根据文档大纲预估会超过 **3 个物理渲染页**
- 构建过程中发现上下文窗口紧张或自动压缩失败

若不确定是否需要，**默认激活**——宁可多存一个 checkpoint，也好过半途崩溃。

## 核心工作流

### 阶段一：规划

在写入任何文档内容之前完成以下步骤，并将结果存入「持久摘要」：

1. **输出文档大纲**：章节结构 + 每章节预估页数。
2. **选择设计预设**：读取 documents skill 的 references/design_presets.md，选定一个预设，
   提取其风格令牌（字体、字号、颜色、间距等）。
3. **初始化持久摘要**：将大纲和风格令牌整理为一张简洁的摘要表，这是跨越所有页面
   压缩后唯一保留的结构化信息。

**持久摘要格式**：

`
## 文档大纲
- 章节1 (预估 P1-P2): <内容概要>
- 章节2 (预估 P3-P5): <内容概要>
...

## 风格令牌
- 预设: standard_business_brief
- 正文字体: Calibri 11pt
- 标题字体: Calibri 16pt Bold
...

## 页面摘要
P1: [待构建]
P2: [待构建]
...
`

### 阶段二：逐页构建循环

对每一页重复以下循环，直到所有页面完成：

#### Step 1: 回复进度

在新的一轮对话中，先根据「持久摘要」回复当前进度，让模型理解已完成和待完成的内容。

#### Step 2: 写入该页内容

使用 python-docx 将当前页的内容追加到文档中。注意：
- 使用 documents skill 规定的 OOXML 级别操作
- 严格遵循持久摘要中的风格令牌
- 确保页面内容在物理边界内不溢出

#### Step 3: 渲染验证

运行 documents skill 的 render_docx.py 将当前文档渲染为 PNG：

`ash
python <path-to-documents-skill>/render_docx.py <docx-path> --output_dir <output-dir>
`

检查当前页（最后一页）的 PNG：
- 文本是否被裁切
- 表格是否对齐
- 页眉页脚是否正确
- 整体布局是否合理

如有问题，修复后重新渲染，直到该页通过验证。

#### Step 4: 保存 Checkpoint

运行 scripts/checkpoint.py 将当前文档保存为检查点：

`ash
python scripts/checkpoint.py save --docx <docx-path> --page <N> --output-dir <checkpoint-dir> --summary "<1-2句页面摘要>"
`

这会将 DOCX 复制到 <checkpoint-dir>/page-<N>.docx，并记录元数据。

#### Step 5: 压缩上下文

读取 references/compression_rules.md，按照规则对该页内容执行压缩：

- **保留**：更新持久摘要中的 P<N> 条目为 1-2 句概述
- **丢弃**：该页的原始文本、渲染日志、构建细节
- **输出**：仅输出更新后的持久摘要，作为下一轮对话的基础

#### Step 6: 进入下一页

以压缩后的持久摘要为起点，进入下一页的 Step 1。

## 跨页连续性保障

逐页构建 + 压缩同样存在知识断裂的风险。以下机制确保跨页内容连贯。

### 页面 Overlap 感知

构建当前页时，必须通过持久摘要感知上下页的衔接关系：

- **上页尾部**：持久摘要中 `P<N-1>` 的最后一句必须写明该页以什么结尾
  （例如「P3 结尾：列出三种方案，尚未选定」）
- **下页头部**：构建 `P<N>` 时，先检查上页结尾，确保本页开头自然衔接
- 如果上页结尾是「以下是三个要点：1.」而本页从「4. 总结」开始，说明中间缺失——
  立即回退修正

### 两轮构建策略

对复杂长文档，采用两轮构建：

**第一轮 — 骨架构建**：快速完成全部页面，内容精简到要点级别。
目标：验证结构合理、页数预估准确、无重大设计失误。

**第二轮 — 血肉填充**：回到第一页，逐页补充详细信息。
此时已有完整文档结构，不会出现前后矛盾。

判断是否需要两轮：
- 文档 > 8 页：强烈建议
- 文档涉及复杂交叉引用：必须
- 用户要求「详实」「完整」：建议

### 后页修正前页

构建后面的页面时，如果发现前面的内容需要调整：

1. **立即标记**：在持久摘要中附注
   ```
   P2: [需修正] 引言中的范围描述与P5实际内容不匹配，需扩大范围
   ```

2. **判断严重程度**：
   - 轻微（措辞微调）：继续构建，收尾阶段统一修正
   - 中等（内容矛盾）：构建完当前页后立即回修正
   - 严重（结构性问题）：停止当前页，先修正前页再继续

3. **回退执行**：
   ```bash
   python scripts/checkpoint.py restore --page <N> --checkpoint-dir <dir> --output <docx>
   ```
   回退到出问题的检查点，修正后重新构建后续页面

### 跨页逻辑线索

持久摘要中必须新增「跨页线索」区，追踪：

```
## 跨页线索
- 术语定义: 「目标市场」在P2定义 -> P4、P6使用
- 论述链: P3 提出问题 -> P5 分析原因 -> P7 给出方案
- 数据交叉引用: P4 表1 的市场数据 -> P6 分析中引用
- 未关闭项: P5 提到「详见附录」但附录尚未构建
```

每完成一页后更新此区，确保不会出现「前文说过 X，后文却说非 X」的矛盾。

### 收尾一致性检查

阶段三（收尾）在渲染全文档后，额外检查：

1. 术语一致性：同一概念在全文中使用相同名称
2. 编号连续性：图表、章节编号无跳号
3. 引用完整性：所有「详见第X章」「如上表所示」都能找到目标
4. 风格一致性：标题层级、列表样式、表格格式前后统一

### 阶段三：收尾

所有页面构建完成后：

1. **全文档渲染**：运行 render_docx.py 渲染全部页面，逐一检查所有 PNG
2. **修复问题**：如有跨页不一致（字体漂移、间距偏差），修复后重新渲染
3. **清理 Checkpoint**：运行 scripts/checkpoint.py clean --checkpoint-dir <dir> 删除中间文件
4. **交付**：仅交付最终的 .docx 文件，不附带 checkpoint 或 PNG

## 回退机制

如果某一页出现严重问题需要回退：

`ash
python scripts/checkpoint.py restore --page <N> --checkpoint-dir <dir> --output <target-docx>
`

这将把 page-<N>.docx 复制为当前工作文档，并从该检查点继续构建。

## 长文档读取

读取已有长文档时也适用分页压缩原则：

1. 运行 render_docx.py 获取总页数
2. **一次只读取一页的内容**
3. 读完后立即压缩为 1-2 句摘要
4. 将摘要追加到持久摘要中
5. 继续读取下一页
6. 全部读取完成后，用持久摘要回复用户

避免一次性加载整个文档的全部文本进入上下文。
