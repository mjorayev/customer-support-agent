# Original archive offline trace index
These are actual IDs from the original Ollama archive run, not AWS traces.
Regenerate evidence on the Git checkout with scripts.local_evidence.

| Failure | Trace ID | Span ID | Root cause |
|---|---|---|---|
| TOOL_TIMEOUT | bb2b3170206818c7bb68a250b2da9072 | 19873dde02b71421 | Injected response loss after commit |
| HTTP_500 | d221fe492cb7e728d2ffcbcbc3f50d33 | 53b35ad00443e874 | Injected transient failure after commit |
| INVALID_PARAMETERS | 67a5bbc37f85ced396c4c7485f437763 | 425e5074184a7368 | String instead of integer amount |
| WRONG_TOOL | 19b3f2269ee7f3b7a63451c2a2675f44 | 9640d10f0358c6fe | Unknown tool name |
| LLM_LOOP | 4c66347de2b26f4aacb2b14e5f84b09f | bb92fc4589d31dae | Model-call budget exceeded |
