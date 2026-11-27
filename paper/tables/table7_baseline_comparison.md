| approach                                  | model             | typology   |   n | strict_k_n   |   mean_score_% |   strict_pass_% |
|:------------------------------------------|:------------------|:-----------|----:|:-------------|---------------:|----------------:|
| Structured JSON (auto checks)             | claude-sonnet-4-6 | housing    |  15 | 2/15         |           92.1 |            13.3 |
| Structured JSON (auto checks)             | claude-sonnet-4-6 | museum     |  15 | 0/15         |           86   |             0   |
| Structured JSON (auto checks)             | claude-sonnet-4-6 | mall       |  15 | 0/15         |           90   |             0   |
| Structured JSON (auto checks)             | gpt-4o            | housing    |  15 | 3/15         |           90.2 |            20   |
| Structured JSON (auto checks)             | gpt-4o            | museum     |  15 | 2/15         |           89.8 |            13.3 |
| Structured JSON (auto checks)             | gpt-4o            | mall       |  15 | 0/15         |           83.6 |             0   |
| VLM pre-score (0-2 rubric; pending human) | gpt-image-1.5     | housing    |   5 | 3/5          |           98   |            60   |
| VLM pre-score (0-2 rubric; pending human) | gpt-image-1.5     | museum     |   5 | 1/5          |           91   |            20   |
| VLM pre-score (0-2 rubric; pending human) | gpt-image-1.5     | mall       |   5 | 2/5          |           92   |            40   |
