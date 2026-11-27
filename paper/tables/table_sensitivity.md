| profile          |   area_tol_pct |   overlap_tol_m2 |   min_adj_m | model             |   n |   strict_pass_count |   strict_pass_rate |   mean_overall_score |
|:-----------------|---------------:|-----------------:|------------:|:------------------|----:|--------------------:|-------------------:|---------------------:|
| Loose            |             25 |            1     |         0.2 | claude-sonnet-4-6 |  90 |                   3 |                3.3 |                 88   |
| Loose            |             25 |            1     |         0.2 | gpt-4o            |  90 |                   5 |                5.6 |                 84.9 |
| Moderate         |             20 |            0.25  |         0.5 | claude-sonnet-4-6 |  90 |                   3 |                3.3 |                 87.5 |
| Moderate         |             20 |            0.25  |         0.5 | gpt-4o            |  90 |                   5 |                5.6 |                 84.7 |
| Strict (Default) |             15 |            1e-06 |         0.8 | claude-sonnet-4-6 |  90 |                   2 |                2.2 |                 87.3 |
| Strict (Default) |             15 |            1e-06 |         0.8 | gpt-4o            |  90 |                   5 |                5.6 |                 84.6 |
