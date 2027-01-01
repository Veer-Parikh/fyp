# Phase 3 implementation plan — Knowledge retrieval and generation

**Depends on** Phase 1. **Requirements** F4, N1, N2.

**Verified increment** Ten versioned references, stable evidence chunks, typo-tolerant ranked retrieval, multi-source answers and explicit abstention. The [evaluation guide](../../guides/evaluation.md) includes the original and comparative fixtures. Model-based semantic retrieval and external generation are separate evaluation tracks.

- [ ] Audit the prototype ingestion script, prompts and provider adapters. Record source rights and approved remediation content. Create a curated manifest with document IDs, version, source locator and content hash.
- [ ] Extract deterministic chunks with revisioned IDs. Make ingestion resumable and idempotent. Stage and validate a new index before switching the reader. Demonstrate removal of retired chunks.
- [ ] Compare keyword and vector retrieval against the same labeled questions. Track retrieval recall, source relevance, latency and cost. Choose embedding, index and generation providers using measured results.
- [ ] Build the chatbot service around retrieved source evidence, explicit abstention and isolated user conversations. Validate returned citation IDs against the retrieved set. Treat corpus text as data and test injection resistance, question isolation, provider timeouts and retry bounds.
- [ ] Check groundedness, citation accuracy and abstention on an unseen evaluation set. Add offline adapter tests and document any optional provider checks separately.

**Exit criteria** Re-ingesting the same manifest leaves stable chunk IDs. Supported answers cite the retrieved revision, unsupported queries abstain, and conversations remain isolated. Publish reproducible comparison and regression evidence.
