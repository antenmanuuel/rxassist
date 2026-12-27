# Main decisions

| Decision | Why | What it costs |
|---|---|---|
| **Check every quote in code.** The model returns statements with quotes, and code removes any whose quote or number is not in the label | A model can write a convincing sentence with a source that does not say it | Some correct statements are lost. A real quote still does not prove the sentence around it |
| **Search by meaning and by words, then rerank** | Meaning misses exact terms, and words miss paraphrases | Slower, and only slightly better than meaning alone. The simpler search should win if a larger test does not confirm the gain |
| **Fixed steps with LangGraph for label questions** | The order of the safety checks never depends on the model. Comparisons cite both labels | Cannot answer questions that nobody planned a path for |
| **A separate LangChain assistant that chooses its own tools** | Answers questions with several parts, using the MCP tools | About three times the cost, and the steps can differ between runs |
| **Fixed rules for symptoms and emergencies**, before any model | The app must not diagnose, recommend or give a dose | Knows 26 symptoms in English and lists no product for someone who takes another medicine, if the rules notice it. No clinician has reviewed them |
| **Correct one wrong letter in an ingredient name**, and say which medicine was searched | "Ibuprofin" searched every label | Misses worse misspellings and brand names, because two letters would turn prednisolone into prednisone. Amounts still need the exact name |
| **Never change a stored label version** | Old citations must stay checkable | More storage. A parser fix reaches stored labels only when someone runs `rxassist-reparse --apply` |
| **Cache reranked searches in Redis for an hour** | Only search was slow with many users | New questions are not faster |
| **Stay one application.** No message queue, copies or accounts | Loading is rare, and several copies on one computer were measured and not faster | If the computer stops, the site stops |
| **Let the API key choose the company:** Claude, OpenAI or Google | People can use the account they have. The spending limit and quote checks stay the same | Only Claude was measured. Three SDKs to keep up to date |
