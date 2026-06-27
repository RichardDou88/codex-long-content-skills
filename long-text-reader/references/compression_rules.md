# Context Compression Rules for Long Text Reading

## When to Compress

After every chunk read from a file or knowledge base source. Never accumulate more than one chunk of raw text in context.

## Must Keep

After compressing a chunk, persist the following in the reading summary:

### Structural Info
- File path and name
- Total file scale (lines, size)
- Reading progress (chunks done / total)
- Section boundaries discovered (headings, separators)

### Content Extraction
- Core topic of the chunk (1 sentence, non-verbose)
- Key entities: names, IDs, URLs, email addresses, version numbers, dates
- Configuration values: ports, hosts, paths, thresholds
- Actionable items: TODOs, warnings, constraints, dependencies

### User-Relevant Info
- Lines/sections that directly answer the user's question
- Contradictions or conflicts with previously read chunks
- Gaps that need further investigation

### Cross-Reference
- Links between this chunk and other chunks
- Forward references (mentions of later sections)
- Dependencies on other files in a knowledge base

## Can Drop

Discard the following and do NOT include in the summary:

- Raw text of the chunk (the verbatim content)
- Boilerplate, license headers, auto-generated comments
- Duplicate information already captured in previous summaries
- Log-level details, debug output, stack traces (unless user asked)
- Formatting trivia (exact indentation, whitespace patterns)

## Summary Template

After each chunk, output an updated summary in this format:

```
## Reading Summary: <filename>
Progress: <M>/<N> chunks (<X>%)

### Structure Map
- Chunk 1 (L1-L200): <1-sentence topic>
- Chunk 2 (L201-L400): <1-sentence topic>
- Chunk 3 (L401-L550): <1-sentence topic>

### Key Info
<Bulleted list of extracted facts, entities, configs>

### User Question Relevance
<If user asked "X", note which sections answer it>

### Next
Read Chunk <M+1>: L<start>-L<end>
```


## Cross-Chunk Continuity Rules

### Before Compressing a Chunk, Ask:

1. Does this chunk reference something from a previous chunk?
   - If yes: note the reference in both chunks' summaries
   - If the reference changes meaning of the earlier chunk: flag it for revision

2. Does this chunk introduce a concept that will likely be used later?
   - If yes: add to "Continuity Threads" with placeholder for future occurrences

3. Does this chunk end mid-argument or mid-sentence?
   - If yes: mark it as "continues in next chunk" so the next chunk's overlap can catch the rest

4. Does this chunk contradict or deprecate earlier information?
   - If yes: update earlier summary, note the contradiction explicitly

### Continuity Threads Format

After each chunk, update this section in the reading summary:

```
## Continuity Threads
- Argument flow: [Chunk1: problem] -> [Chunk2: causes] -> [Chunk3: solution]
- Definition "X": defined L150, used L340, L520
- Dependency: feature Y (L300) depends on flag Z (L200)
- Unresolved: L420 mentions "see appendix" but appendix not yet read
```

### Overlap Verification

When overlap reveals that the next chunk's first 25 lines are a direct continuation
of the current chunk's last 25 lines, the compression MUST preserve the connecting
sentence or argument. Do not split a single logical unit across two summaries.

Example:
- Chunk 1 ends at L200: "The system supports three deployment modes:"
- Overlap shows L201: "1. Standalone, 2. Clustered, 3. Edge..."
- Summary for Chunk 1 MUST include: "Introduces three deployment modes (continued in Chunk 2)"
- Summary for Chunk 2 MUST include: "Details the three deployment modes: Standalone, Clustered, Edge"

## Anti-Patterns

DO NOT include in compressed output:
- Verbose narrative like "I just read lines 201-400 and found that..."
- Raw file content re-printed
- python-docx or tool invocation logs
- Intermediate analysis steps

ONLY output the structured summary. The summary itself is the compression.
