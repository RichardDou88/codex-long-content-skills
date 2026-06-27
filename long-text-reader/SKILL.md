---
name: long-text-reader
description: >-
  Chunked reading with mandatory context compression for long text files and knowledge bases.
  Use when: (1) Reading or analyzing a large file (.txt, .md, .json, .csv, .log, .xml, etc.),
  (2) Searching or browsing a knowledge base or reference collection,
  (3) The agent detects a file is too large to load entirely into context (>500 lines or >50KB),
  (4) Context overflow or auto-compression failure is detected during reading.
  This skill prevents context window exhaustion by enforcing a read-chunk-then-compress discipline.
---

# Long Text Reader

## Overview

This skill enforces a chunked-reading plus immediate-compression workflow
when consuming long text files (knowledge bases, reference docs, logs, data files),
preventing context overflow from loading entire files at once.

Complements long-doc-builder: that skill builds documents, this one reads any long text.

## When to Activate

Activate before reading when ANY of these are true:

- Reading/analyzing/searching a large file of any format
- User mentions knowledge base, reference docs, long text, logs, data files
- File exceeds 500 lines or 50KB (check with wc -l or Get-Content | Measure-Object)
- User pastes a large block of text (more than one screen)
- Context output starts slowing or auto-compression fires during reading

Default rule: when in doubt, activate. Chunked reading costs far less than a context crash.

## Core Workflow

### Phase 0: Assessment

Before touching content, measure the target:

```bash
# Line count and file size (Linux/macOS)
wc -l <file>
# PowerShell
(Get-Content <file> | Measure-Object -Line).Lines
```

Choose chunk strategy:

| File size | Chunk size | Method |
|-----------|-----------|--------|
| < 300 lines | Read all at once (no skill needed) | cat / Get-Content |
| 300-1000 lines | 200 lines per chunk | chunk_reader.py |
| 1000-5000 lines | 150 lines per chunk | chunk_reader.py |
| > 5000 lines | 100 lines per chunk + search first | chunk_reader.py search then read |

### Phase 1: Chunked Read Loop

Repeat per chunk:

#### Step 1: Read current chunk

```bash
python scripts/chunk_reader.py read --file <path> --start <line> --lines <N> --overlap <O>
```

Outputs line range and text content with optional overlap markers for continuity.

#### Step 2: Extract and understand

After reading the chunk, extract:
- Core topic: what is this chunk about (1 sentence)
- Key entities: names, terms, numbers, dates
- Structure markers: headings, section boundaries, list items
- Relevance to user question (if any)

#### Step 3: Compress and store

Compress the chunk into a structured summary. Discard raw text.

Reading summary format:

```
## File Summary: <filename>
Source: <path>
Scope: <N lines / M KB>, read: <done>/<total>

### Structure
- [Chunk 1, L1-L200] Project overview and tech stack
- [Chunk 2, L201-L400] API definitions
...

### Key Info Extracted
- Tech: React 18, Node.js, PostgreSQL
- Contact: admin@example.com
- Config: PORT=8080, DB_HOST=localhost
...

### Areas for Deep Read
- L450-500: Security config needs attention
- L1200-1400: Deployment flow
```

#### Step 4: Continue

Proceed to next chunk with compressed summary only. Never keep raw chunk text in context.

### Phase 2: Finalize

After all chunks read:
1. Consolidate the complete reading summary
2. Answer user question from the summary
3. If a specific area needs deep re-read, jump to it with chunk_reader


## Continuity Preservation

Chunked reading is inherently lossy. These rules prevent knowledge fragmentation.

### Overlap Strategy

Every chunk read MUST use overlap to capture cross-boundary content:

```bash
python scripts/chunk_reader.py read --file <path> --start <N> --lines 150 --overlap 25
```

The overlap does two things:
- **Pre-overlap** (25 lines before the chunk): recaps the tail of the previous chunk,
  allowing the model to see transitional sentences and arguments that span boundaries.
- **Post-overlap** (25 lines after the chunk): previews the start of the next chunk,
  capturing forward references and conclusions that relate back.

The overlap is shown with `~~~ PRE-OVERLAP ~~~` / `~~~ POST-OVERLAP ~~~` markers,
visually distinct from the main chunk (marked with `>` prefix).

### Two-Pass Strategy

For important or complex texts, use a two-pass approach:

**Pass 1 — Structure Scan**: Read all chunks with light compression.
Goal: build a structure map and identify critical sections.
Keep summaries at the section level, not line level.

**Pass 2 — Deep Read**: Re-read critical sections WITHOUT compression
(or with the minimum chunk size), using full content for analytical precision.

Critical sections are those where:
- The user's question is directly answered
- Technical decisions or constraints are stated
- Cross-references from other sections point here
- The first-pass summary noted ambiguity or gaps

### When Later Chunks Change Earlier Understanding

A common failure mode: chunk 5 reveals that chunk 2 was describing a deprecated API.
The model, having compressed chunk 2, now holds a wrong summary.

Rules for handling this:

1. **Back-reference detection**: When a later chunk says "as noted in section 2",
   "unlike the previous approach", or "deprecated since v3", flag it.

2. **Summary revision**: Go back and update the earlier chunk's summary entry:
   ```
   [Chunk 2, L201-L400] API definitions (DEPRECATED - see Chunk 5 for replacement)
   ```

3. **Conflict escalation**: If two chunks contradict each other, do NOT resolve by guessing.
   Mark both positions in the summary and note the contradiction for the user.

4. **Threshold for full re-read**: If more than 3 earlier summaries need revision,
   do a full re-read of the file without compression (only if file < 1000 lines).
   Otherwise, do targeted re-reads of the affected chunks.

### Logical Thread Tracking

When compressing, explicitly track these continuity elements:

- **Argument chains**: "Chunk 1 claims X, Chunk 2 provides evidence for X, Chunk 3 concludes Y"
- **Definition-use pairs**: "Term Z defined in L150, used in L340 and L520"
- **Temporal/narrative order**: "Steps: L100 init -> L250 config -> L400 deploy"
- **Conditional dependencies**: "L300 config option depends on L200 flag being enabled"

Add these as a separate "## Continuity Threads" section in the reading summary:
```
## Continuity Threads
- Argument: Chunk 1 (problem statement) -> Chunk 3 (solution) -> Chunk 5 (evaluation)
- Definition: "rate_limit" defined L150, referenced L340, L520
- Dependency: L300 feature-gate requires L200 experimental flag = true
```

### Full Read Trigger

Abandon chunked reading and do a full read when:
- File is < 1000 lines AND user question requires holistic understanding
- The text is a single continuous argument (essay, proposal, legal document)
- Cross-chunk revision count exceeds 3
- The user explicitly asks "read the whole thing"

## Smart Skip

When the user has a specific question (e.g. "what port is configured?"):

1. Search for keywords first with rg or Select-String
2. Use chunk_reader to read only the matched area plus context
3. Compress and answer

```bash
# Search then targeted read
rg -n "keyword" <file>
python scripts/chunk_reader.py read --file <file> --start <match_line - 10> --lines 30
```

## Multi-File Knowledge Bases

When reading a directory of knowledge base files:

1. List files first (ls / Get-ChildItem)
2. Prioritize index files (README, INDEX, TOC)
3. Chunk-read each file independently, compress to summary
4. Maintain a cross-file knowledge base summary

## Relationship with long-doc-builder

- This skill: read existing text -> understand content
- long-doc-builder: create new document -> output content
- Both can chain: read knowledge base with this skill, build document with long-doc-builder

## Scripts

### chunk_reader.py

```bash
# Read line range with line numbers
python scripts/chunk_reader.py read --file <path> --start <N> --lines <M>

# Estimate file scale
python scripts/chunk_reader.py estimate --file <path>

# Search with context
python scripts/chunk_reader.py search --file <path> --pattern <regex> [--context <lines>]
```

## Context Compression Rules

See references/compression_rules.md for detailed keep-vs-drop rules when compressing each chunk.
