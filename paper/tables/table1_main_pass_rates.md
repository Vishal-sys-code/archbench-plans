| model             | typology   |   attempted |   api_errors |   evaluated |   schema_valid_rate |   strict_pass_rate |   mean_overall |   geometry |   circulation |   adjacency |   typology_score |
|:------------------|:-----------|------------:|-------------:|------------:|--------------------:|-------------------:|---------------:|-----------:|--------------:|------------:|-----------------:|
| claude-sonnet-4-6 | ALL        |          90 |            0 |          90 |               100   |                2.2 |           87.3 |       88   |          81.9 |        95.8 |             84.7 |
| claude-sonnet-4-6 | housing    |          30 |            0 |          30 |               100   |                6.7 |           89.7 |       92.8 |          85   |        96.7 |             85.7 |
| claude-sonnet-4-6 | mall       |          30 |            0 |          30 |               100   |                0   |           88.5 |       87.2 |          79.2 |        94.2 |             91.2 |
| claude-sonnet-4-6 | museum     |          30 |            0 |          30 |               100   |                0   |           83.6 |       83.9 |          81.7 |        96.7 |             77.1 |
| gemini-3.5-flash  | ALL        |          90 |           86 |           4 |               100   |               75   |           98.8 |      100   |         100   |       100   |             96.4 |
| gemini-3.5-flash  | housing    |          30 |           26 |           4 |               100   |               75   |           98.8 |      100   |         100   |       100   |             96.4 |
| gemini-3.5-flash  | mall       |          30 |           30 |         nan |               nan   |              nan   |          nan   |      nan   |         nan   |       nan   |            nan   |
| gemini-3.5-flash  | museum     |          30 |           30 |         nan |               nan   |              nan   |          nan   |      nan   |         nan   |       nan   |            nan   |
| gpt-4o            | ALL        |          90 |            0 |          90 |                96.7 |                5.6 |           84.6 |       80   |          81.1 |        98.1 |             82.8 |
| gpt-4o            | housing    |          30 |            0 |          30 |               100   |               10   |           87   |       82.2 |          85.8 |        95   |             87.1 |
| gpt-4o            | mall       |          30 |            0 |          30 |                90   |                0   |           82.3 |       76.1 |          75.8 |        99.2 |             81.7 |
| gpt-4o            | museum     |          30 |            0 |          30 |               100   |                6.7 |           84.4 |       81.7 |          81.7 |       100   |             79.5 |
