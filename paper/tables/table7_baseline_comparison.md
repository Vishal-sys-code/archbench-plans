| approach                      | model             | typology   |   n |   mean_score_% |   strict_pass_% |
|:------------------------------|:------------------|:-----------|----:|---------------:|----------------:|
| Structured JSON (auto checks) | claude-sonnet-4-6 | housing    |  15 |           92.1 |            13.3 |
| Structured JSON (auto checks) | claude-sonnet-4-6 | mall       |  15 |           90   |             0   |
| Structured JSON (auto checks) | claude-sonnet-4-6 | museum     |  15 |           86   |             0   |
| Structured JSON (auto checks) | gemini-3.5-flash  | housing    |   3 |          100   |           100   |
| Structured JSON (auto checks) | gpt-4o            | housing    |  15 |           90.2 |            20   |
| Structured JSON (auto checks) | gpt-4o            | mall       |  15 |           83.6 |             0   |
| Structured JSON (auto checks) | gpt-4o            | museum     |  15 |           89.8 |            13.3 |
| Image Gen (VLM rubric 0-2)    | gpt-image-1.5     | housing    |   5 |           98   |            60   |
| Image Gen (VLM rubric 0-2)    | gpt-image-1.5     | mall       |   5 |           92   |            40   |
| Image Gen (VLM rubric 0-2)    | gpt-image-1.5     | museum     |   5 |           91   |            20   |
