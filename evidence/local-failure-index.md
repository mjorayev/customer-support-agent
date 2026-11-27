# Current offline failure trace index

Generated from the current checkout’s local fault-injection evidence, not AWS traces.

| Failure | Trace ID | Failure span ID | Cause |
|---|---|---|---|
| TOOL_TIMEOUT | `ebababf914ca9e57fe4dc6bf0c08ce04` | `ed8d3d37612f70cd` | Injected lost response after commit; retry |
| HTTP_500 | `8510530c53655a73553d5a547a323033` | `6bc75a81c63e89d0` | Injected transient error after commit; retry |
| INVALID_PARAMETERS | `00e20ecbdd258f922c5bacc44c998c98` | `f0a2fc79270d2f77` | Non-integer refund amount |
| WRONG_TOOL | `110040d7a582c460bf9e5922b7eaf120` | `0296360d67c53383` | Unknown tool |
| LLM_LOOP | `9cc006f52e5bb54851f91efe06daeef8` | `742df86a9ee9b7e3` | Model-call budget exceeded |
