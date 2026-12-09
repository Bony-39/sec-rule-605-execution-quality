# Does the choice of reporting entity change the apparent execution-speed ranking?

**Yes. Switching from Fidelity Brokerage Services to its clearing firm, National Financial Services (NFS), reversed Fidelity’s ranking against Robinhood in 3,130 of 4,118 comparable market-order groups (76.0%) across August–October 2026.** In every counted reversal, Fidelity Brokerage Services reported at least 50 ms more than Robinhood and NFS reported at least 50 ms less.

![Paired execution-time differences against Robinhood, with reversals in 1,026 of 1,328 August groups, 931 of 1,311 September groups, and 1,173 of 1,479 October groups.](figures/ranking-reversal.png)

Each observation is one **month × stock × order-value band × lot category**. Each eligible group gets one vote. Within a group, the time measure is a **share-weighted mean** in milliseconds. The scatterplot zooms in on 3,742 groups so the 50 ms thresholds are readable. The monthly fractions include all 4,118. [Monthly results](results/rank_summary.csv) · [Every plotted group, including points outside the zoom](results/rank_cells.csv)

## One group you can check

In August, the two Fidelity reports each recorded **77** ordinary market orders for **AAOI** in the **round-lot, $5,000 to under $10,000** band. Both recorded 7,702.613 covered shares, zero cancelled shares and 7,702.613 executed shares. The five realized spreads, in dollars per share at 50 ms, 1 s, 15 s, 1 min and 5 min after execution, agreed to six decimals in both rows.

| Report | Mean time | Difference from Robinhood |
| --- | ---: | ---: |
| Fidelity Brokerage Services | 518.85 ms | +326.03 ms |
| National Financial Services | 93.89 ms | −98.93 ms |
| Robinhood Financial | 192.82 ms | Reference |

This is the first August reversal in ticker, lot and size order. The two-row extract contains all nine matching fields. Robinhood supplies a separate comparison group for the same stock and order band. [Inspect the AAOI fingerprint](results/match_example.csv)

## How the comparison works

1. **Start with the detailed reports.** The sample contains 33 public monthly ZIP files from 11 reporting entities. Keep ordinary market orders (`MXXNN`), at least 50 covered orders per report row, positive executed shares and an average midpoint of at least $5 in each report. [Publisher URLs and SHA-256 hashes](data/sources.csv) · [SEC field definitions](https://www.sec.gov/files/rules/sro/nms/2025/34-103939-appendix.pdf)
2. **Match within each broker–clearing pair.** Join on month, symbol, order type, lot category and order-value band. Require identical covered-order counts, covered, cancelled and executed share totals within 0.00001 share, and five post-execution dollar realized spreads within $0.000001001 per share at each horizon. Execution times and speed-bin counts play no role in the fingerprint. [Matching code](scripts/analyze.py)
3. **Hold Robinhood fixed.** Intersect the eligible Fidelity–NFS and Robinhood Financial–Robinhood Securities matches by group. Recover each report’s mean time from shares and mean times for executions with price improvement, at the quote and outside the quote. Require usable timing fields and category shares that reconcile to total executed shares within 0.001 share. Compare each Fidelity time with Robinhood Financial’s time. The two Robinhood reports agree on mean time throughout this matched sample. A reversal requires opposite signs and at least 50 ms on **each** side.
4. **Deliberately mismatch stocks.** For the August and September Fidelity and Robinhood pairs, sort by ticker and rotate the clearing-side rows by up to 20 nonzero offsets within each month, lot and value band. **Zero of 2,058,806 wrong-ticker comparisons passed** the same fingerprint. This is the observed result of these rotations. They reuse report rows and do not estimate the probability that a genuine-looking match is false. [Negative-control counts](results/negative_control.csv)

<details>
<summary>All six broker–clearing relationships and their matched group counts</summary>

| Brokerage | Clearing entity | Reporting codes | Matched groups, Aug–Oct |
| --- | --- | --- | ---: |
| Fidelity Brokerage Services | National Financial Services | FIBS / NFSC | 10,618 |
| Robinhood Financial | Robinhood Securities | CRFN / HOOD | 26,334 |
| Ameriprise Financial Services | American Enterprise Investment Services | AEFA / HRBF | 5,743 |
| Stash Capital | Apex Clearing | STSH / APCC | 106 |
| Cash App Investing | Apex Clearing | TPTG / APCC | 40 |
| Moomoo Financial | Futu Clearing | FUTM / FUTC | 34 |

The ranking analysis uses the groups shared by the first two pairs. Apex appears in two pairs, so six relationships require eleven reporting entities. [Results by relationship and month](results/chain_summary.csv)

</details>

## What the evidence establishes

Reporting-entity choice can change a speed comparison even after close agreement on volume and post-execution prices. A trading analyst using these data to benchmark brokers needs to specify the entity, comparison broker, and weighting. The public reports aggregate executions and omit order IDs and event-level timestamps. They cannot identify individual orders, recover routing latency or establish which broker actually executed a customer’s order faster. The 76.0% applies to the eligible matched groups against Robinhood. Extrapolation to all orders, market share or a broker’s published monthly average would require evidence on unmatched flow. [SEC Rule 605 staff FAQ](https://www.sec.gov/rules-regulations/staff-guidance/trading-markets-frequently-asked-questions/frequently-asked-questions-rule-605-regulation-nms)

## Reproduce from the public reports

Run from the repository root in a Python 3.10 virtual environment. To create one, run `python -m venv .venv`, then activate it with `.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on macOS/Linux.

```sh
python -m pip install -r requirements.txt
python scripts/download_data.py
python scripts/analyze.py
python scripts/plot_rankings.py
```

The downloader retrieves about 362 MB into `data/raw/` and verifies each file against the manifest. If a publisher revises a ZIP, the checksum check stops the run. To use archived publisher files, substitute `python scripts/download_data.py --from-dir /path/to/archives` for the download command. The last two commands rebuild the five CSVs in `results/` and the PNG in `figures/`. In a fresh clone, `git diff --exit-code -- results/` checks the rebuilt tables against the published ones.

Independent empirical research by **Rongbang Peng**, Business Analytics, Macau University of Science and Technology.
