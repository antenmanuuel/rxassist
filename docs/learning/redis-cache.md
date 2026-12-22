# The Redis cache

## In one paragraph

Reranking takes most of a search, and handles one search at a time. When 20 people search at once, they
queue. We now keep each result for an hour in Redis, a very fast store in memory that every copy of the
API can use. The second person to ask the same question gets the stored result.

## Words to know

- **Hit / miss:** the result was in the cache / it had to be computed.
- **P95:** 95 of 100 requests were at least this fast. It shows what slow requests feel like.
- **TTL:** time to live. After it, Redis deletes the entry.
- **Invalidation:** making sure an old result is not used after the data changed.
- **Stampede:** many callers miss at the same moment and all do the same slow work.
- **Fail open:** when the cache is broken, go on without it.

## The path of a search

```
question -> hash of question, filters, versions -> in Redis?
   yes -> return it
   no  -> can I get the lock?
            yes -> search, store for an hour, release the lock
            no  -> wait for the caller that has it
Redis broken -> search without it, and try Redis again after 5 seconds
```

Code: `cache.py` (Redis, lock, failures) and `retrieval/cached_search.py` (the key), both in
`packages/core/src/rxassist_core`. Tests: `packages/core/tests/test_cache.py`.

## Results

| 20 people, P95 | Before | After |
|---|---|---|
| Repeated questions | 1,958 ms | 114 ms |
| New questions | 1,958 ms | 1,880 ms |

## Interview questions

1. How do you avoid old results? *The newest label version is part of the key. New labels make a new
   key, so old entries are never found and expire. The index command also raises a generation number.*
2. What if Redis is down? *Search works without it. Calls stop after 0.25 seconds, and after an error we
   leave Redis alone for 5 seconds, so not every request waits.*
3. What is a cache stampede, and how did you prevent it? *One caller takes a lock with a time limit and
   computes; the others wait for the result. A test with 20 callers and two caches does the work once.*
4. Why did new questions not get faster? *A cache only helps repeats. New questions still queue for the
   model. That needs more copies of the API or a faster model.*
5. Why hash the question? *It can be about someone's health. Redis does not need to read it.*
