"""Rebuild the six-chain matching audit, ticker rotations and ranking comparison."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


MONTHS = ("202608", "202609", "202610")
CHAINS = (
    ("FIBS", "NFSC"),
    ("CRFN", "HOOD"),
    ("AEFA", "HRBF"),
    ("STSH", "APCC"),
    ("TPTG", "APCC"),
    ("FUTM", "FUTC"),
)
KEY = ["Symbol", "LotSizeFlag", "OrderSize", "OrderType"]
SPREADS = [
    "AvgRealSprd50millisec", "AvgRealSprd1sec", "AvgRealSprd15sec",
    "AvgRealSprd1min", "AvgRealSprd5min",
]
VOLUMES = ["CvrdOrderCnt", "CvrdOrderQty", "CvrdOrderCnclQty", "executed_shares"]
SIGNATURE = VOLUMES + SPREADS
TOLERANCES = np.array([0, 1e-5, 1e-5, 1e-5] + [1.001e-6] * 5)
TIME_FIELDS = {
    "ExctdPIOrdersQty": "ExctdPIOrdWghtdAvgTime",
    "ExctdOrderAtQuotQty": "ExctdAtQuotOrdWghtdAvgTime",
    "ExctdOrderOutQuotQty": "ExctdOutQuotOrdWghtdAvgTime",
}
READ_COLUMNS = (
    KEY + ["RptDate", "RprtEntityCd", "ExctdOrderMidPtAvg", "CvrdOrderExctdQty",
           "CvrdOrderExctdAwayQty"] + VOLUMES[:3] + SPREADS
    + list(TIME_FIELDS) + list(TIME_FIELDS.values())
)


def load_report(raw_dir, entity, month):
    """Keep eligible signatures and calculate the disclosed share-weighted mean."""
    path = raw_dir / f"{entity}{month}.zip"
    chunks = []
    with pd.read_csv(path, sep="|", usecols=READ_COLUMNS, chunksize=100_000,
                     dtype={"Symbol": str, "RptDate": str}, float_precision="round_trip",
                     keep_default_na=False, na_values=[""]) as reader:
        for rows in reader:
            if not (rows.RptDate.eq(month) & rows.RprtEntityCd.eq(entity)).all():
                raise ValueError(f"Unexpected reporting entity or month in {path.name}")
            rows = rows.loc[rows.OrderType.eq("MXXNN") & rows.CvrdOrderCnt.ge(50)
                            & rows.ExctdOrderMidPtAvg.ge(5)].copy()
            rows["executed_shares"] = rows.CvrdOrderExctdQty + rows.CvrdOrderExctdAwayQty
            rows = rows.loc[rows.executed_shares.gt(0)].dropna(subset=KEY + SIGNATURE)
            quantity_sum = rows[list(TIME_FIELDS)].fillna(0).sum(axis=1)
            time_available = quantity_sum.sub(rows.executed_shares).abs().le(0.001)
            time_mass = pd.Series(0., index=rows.index)
            for quantity, elapsed in TIME_FIELDS.items():
                shares = rows[quantity].fillna(0)
                time_available &= shares.eq(0) | rows[elapsed].notna()
                time_mass += shares * rows[elapsed].fillna(0)
            rows["mean_ms"] = (time_mass / rows.executed_shares).where(time_available)
            chunks.append(rows[KEY + SIGNATURE + ["mean_ms"]])
    eligible = pd.concat(chunks, ignore_index=True)
    if eligible.duplicated(KEY).any():
        raise ValueError(f"Repeated stock, lot, size and order-type key in {path.name}")
    return eligible


def join_entities(upstream, downstream):
    return upstream.merge(downstream, on=KEY, suffixes=("_up", "_down"),
                          validate="one_to_one").sort_values(KEY, ignore_index=True)


def signature_arrays(joined):
    return tuple(joined[[name + suffix for name in SIGNATURE]].to_numpy(dtype=float)
                 for suffix in ("_up", "_down"))


def matches(left, right):
    return (np.abs(left - right) <= TOLERANCES).all(axis=1)


def rotate_tickers(joined, month, chain):
    """Repeat the original 20 nonidentity rotations within each lot/size stratum."""
    left, right = signature_arrays(joined)
    trials = hits = 0
    for indices in joined.groupby(["LotSizeFlag", "OrderSize"], sort=False).indices.values():
        # Rows are sorted by ticker; a stratum contains at most one row per ticker.
        n = len(indices)
        first, second = left[indices], right[indices]
        for shift in range(1, min(21, n)):
            hits += int(matches(first, np.roll(second, shift, axis=0)).sum())
            trials += n
    return dict(month=month, chain=chain, same_ticker_candidates=len(joined),
                same_ticker_matches=int(matches(left, right).sum()),
                wrong_ticker_comparisons=trials, wrong_ticker_matches=hits)


def compare_speeds(fidelity, robinhood, month):
    if not robinhood.mean_ms_up.eq(robinhood.mean_ms_down).all():
        raise ValueError("The two Robinhood reports must agree to use a single reference")
    columns = KEY + ["mean_ms_up", "mean_ms_down"]
    combined = fidelity[columns].merge(
        robinhood[KEY + ["mean_ms_up"]].rename(columns={"mean_ms_up": "robinhood_ms"}),
        on=KEY, validate="one_to_one",
    ).sort_values(KEY, ignore_index=True)
    cells = combined.rename(columns={
        "Symbol": "symbol", "LotSizeFlag": "lot", "OrderSize": "size_floor_usd",
        "mean_ms_up": "brokerage_ms", "mean_ms_down": "clearing_ms",
    }).drop(columns="OrderType")
    cells.insert(0, "month", month)
    a = cells["brokerage_minus_robinhood_ms"] = cells.brokerage_ms - cells.robinhood_ms
    b = cells["clearing_minus_robinhood_ms"] = cells.clearing_ms - cells.robinhood_ms
    cells["reversal_50ms"] = (a.ge(50) & b.le(-50)) | (a.le(-50) & b.ge(50))
    summary = dict(month=month, eligible_cells=len(cells), symbols=cells.symbol.nunique(),
                   reversals_50ms=int(cells.reversal_50ms.sum()),
                   reversal_share=cells.reversal_50ms.mean(),
                   median_brokerage_ms=cells.brokerage_ms.median(),
                   median_clearing_ms=cells.clearing_ms.median(),
                   median_robinhood_ms=cells.robinhood_ms.median())
    return cells, summary


def match_example(cells, fidelity):
    # Deterministic illustration: first reversal in the first month, in key order.
    example = cells.loc[cells.reversal_50ms].iloc[0]
    row = fidelity.set_index(KEY).loc[
        (example.symbol, example.lot, example.size_floor_usd, "MXXNN")]
    records = []
    for suffix, entity in [("_up", "FIBS"), ("_down", "NFSC")]:
        records.append(dict(month=example.month, entity=entity, symbol=example.symbol,
                            lot=example.lot, size_floor_usd=example.size_floor_usd,
                            order_type="MXXNN",
                            **{field: row[field + suffix] for field in SIGNATURE},
                            mean_ms=row["mean_ms" + suffix], robinhood_ms=example.robinhood_ms))
    return pd.DataFrame(records)


def analyze(raw_dir, out_dir):
    chains, controls, ranks, cell_frames = [], [], [], []
    for month in MONTHS:
        print(f"Reading detailed reports for {month}...", flush=True)
        reports = {entity: load_report(raw_dir, entity, month)
                   for entity in sorted({entity for chain in CHAINS for entity in chain})}
        ranked_chains = {}
        for up, down in CHAINS:
            chain = f"{up}-{down}"
            joined = join_entities(reports[up], reports[down])
            # Rotations use the original fingerprint-eligible population, before
            # requiring timing fields. No timing value enters a fingerprint.
            if month in MONTHS[:2] and (up, down) in CHAINS[:2]:
                controls.append(rotate_tickers(joined, month, chain))
            pair = joined.loc[matches(*signature_arrays(joined))].dropna(
                subset=["mean_ms_up", "mean_ms_down"])
            gap = pair.mean_ms_up - pair.mean_ms_down
            chains.append(dict(month=month, chain=chain, matched_cells=len(pair),
                               symbols=pair.Symbol.nunique(), speed_equal_cells=int(gap.eq(0).sum()),
                               median_upstream_minus_downstream_ms=gap.median()))
            if (up, down) in CHAINS[:2]:
                ranked_chains[up] = pair
        cells, summary = compare_speeds(ranked_chains["FIBS"], ranked_chains["CRFN"], month)
        cell_frames.append(cells)
        ranks.append(summary)
        if month == MONTHS[0]:
            example = match_example(cells, ranked_chains["FIBS"])

    tables = {
        "chain_summary": pd.DataFrame(chains), "negative_control": pd.DataFrame(controls),
        "rank_summary": pd.DataFrame(ranks), "rank_cells": pd.concat(cell_frames),
        "match_example": example,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, frame in tables.items():
        frame.to_csv(out_dir / f"{name}.csv", index=False, float_format="%.9f", lineterminator="\n")
    print(tables["rank_summary"].to_string(index=False))
    print(tables["negative_control"].to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--out-dir", type=Path, default=Path("results"))
    args = parser.parse_args()
    analyze(args.raw_dir, args.out_dir)
