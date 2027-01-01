# 6. An assistant that searches on this computer

**1 January 2027 · Accepted**

**Problem** The prototype had a security chatbot. Version 1 replaced it with questions about one investigation, and the owner wanted the chatbot back. They had also improved it in a separate project, WebSec-Advisor.

**Decision** Bring it back as an assistant beside every page, built on what WebSec-Advisor does better than the prototype: local search, exact CVE lookup that never guesses, visible evidence and answers without a cloud key. Three searches run on this computer: by CVE number, by words (SQLite FTS5) and by meaning (the BGE-small English model, run with NumPy). Word and meaning results are merged by rank. Gemini can write the answer if the person switches it on. Its answer is checked against the evidence and marked where it goes beyond it.

**What was left out** Pinecone, because it needs an account and sends each question out. The intent classifiers, because all they chose was one of eight openings for the prompt, and Gemini can be told to match the kind of answer to the question.

**Consequences** The repository grows by about 36 MB, for the model and the wider CVE archive. Without Gemini, answers are passages from the library, and an unusual question can get a poor one. The BGE model is by BAAI, under the MIT licence; the notice is in [`backend/data/encoder/LICENSE`](../../backend/data/encoder/LICENSE).
