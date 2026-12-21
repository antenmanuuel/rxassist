# Phase 5: Advanced retrieval

## What happens to a question

1. `match_medications` looks for medication names and limits the search to their labels.
2. Two searches run at the same time: by meaning in PostgreSQL, by words in OpenSearch.
3. `fuse` combines both lists by position.
4. The text of the best 20 is read from PostgreSQL.
5. The reranker reads each one with the question, and the best five are returned.

The [pipeline diagram](../architecture/hybrid-rag-pipeline.md) shows it in one picture.

## Ideas worth knowing

**BM25.** A score for word matches. Rare words count more than common ones, repeating a
word helps less each time, and long passages get no advantage for their length.

**Reciprocal rank fusion.** Each list gives a section 1 / (60 + position) points, and the
points are added. First place in one list gives 1/61. BM25 scores and cosine scores cannot
be compared, but positions can.

**Embedding model and cross-encoder.** An embedding model reads the question and the passage
separately, so passages can be prepared in advance. A cross-encoder reads both together. It
judges better but has to run for every pair, so it only sees 20 candidates.

**Retrieve, then rerank.** A fast step finds candidates and a slow one orders them. The slow
step cannot repair a section that the fast step never found.

**Fallback.** When OpenSearch is down, users still get results by meaning, and are told that
some may be missing. Quietly returning less would be worse.

**Switching an index.** The new index is built next to the old one. A name that points to
the index is then moved in one step, so searches never see a half-built index.

**Validation questions.** A second set, written before the code. It showed that meaning
search does miss questions, which the first set could not show.

## Interview questions

**Did hybrid search help?** Not alone. Fusion was worse than meaning only, because it trusts
a weaker word search equally. With reranking, 18 of 53 questions were ordered better and 12
worse. That is a modest gain on small sets that we wrote ourselves.

**Then why keep it?** It finds exact terms that meaning search misses, and 160 ms is quick
enough for a person. The decision record says when to undo it: if the larger question set
does not confirm the gain.

**Why not choose the best numbers from all experiments?** With about 25 questions per set,
one question moves the hit rate by 4 points. The best of many tests would mostly be luck.

**Why does OpenSearch not return the text?** PostgreSQL is the source of truth. An outdated
copy may suggest a passage, but it is dropped if it is no longer current.

**What is the risk of the medication filter?** It can hide useful labels, for example an
antibiotic label that warns about warfarin. So the page says that it filtered and offers all
labels.

**What would you improve next?** More questions, reviewed by a person. Without them, further
tuning cannot be trusted.
