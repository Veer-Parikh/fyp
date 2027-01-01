# ADR 0006 — Local ranked retrieval and cited excerpts

The knowledge assistant ranks approved defensive references using weighted phrase matches, a BM25 lexical score and bounded character-trigram matching for misspellings. Reviewed aliases provide common paraphrases. Index construction produces stable sentence chunk IDs derived from source revision, digest and ordinal.

A question can return up to three references when distinct clauses have credible matches. Each answer section uses text from the selected source and identifies its source and chunk IDs. Weak and ambiguous matches abstain. The API stays stateless between questions.

Fixed keyword lookup missed misspellings and additional relevant sources. A model-backed generator would require separate grounding, safety and privacy evaluation. Extractive composition allows local operation and auditable evidence. The comparison runner evaluates both methods on the same corpus.
