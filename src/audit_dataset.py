"""Week-1 dataset audit: how much normal activity exists, per-source counts,
time spans and technique coverage. Writes reports/dataset_audit.md."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

df = pd.read_parquet("data/interim/events.parquet")
out = []
w = out.append

w("# Dataset audit\n")
w(f"Total parsed events: **{len(df):,}** from **{df['source_file'].nunique()}** files, "
  f"{df['event_time'].min():%Y-%m-%d} to {df['event_time'].max():%Y-%m-%d}\n")

g = (df.groupby(["collection", "source_file"])
       .agg(events=("event_name", "size"), users=("user", "nunique"),
            ips=("source_ip", "nunique"), failures=("result", lambda s: (s == "failure").sum()),
            start=("event_time", "min"), end=("event_time", "max"),
            technique=("technique_id", "first"))
       .reset_index())
g["source_file"] = g["source_file"].str.replace("splunk/attack_techniques_", "", regex=False).str.slice(0, 70)
g["start"] = g["start"].dt.strftime("%Y-%m-%d")
g["end"] = g["end"].dt.strftime("%Y-%m-%d")
w("## Per-file counts\n")
w(g.drop(columns=["collection"]).to_markdown(index=False) if hasattr(g, "to_markdown") else g.to_string(index=False))
w("")

w("## By collection\n")
c = df.groupby("collection").agg(events=("event_name", "size"), users=("user", "nunique"),
                                 accounts=("account_id", "nunique"), days=("event_time", lambda s: s.dt.date.nunique()))
w(c.to_string())
w("")

w("## Technique coverage (Splunk, folder-tagged)\n")
t = df[df.technique_id.notna()].groupby("technique_id").size().sort_values(ascending=False)
w(t.to_string())
w("")

inv = df[df.collection == "invictus"]
w("## Invictus / Stratus\n")
w(f"Events: {len(inv):,}; events carrying a stratus-red-team marker (user agent or role name): "
  f"{int(inv.stratus_marker.sum()):,} ({inv.stratus_marker.mean():.1%})\n")
w("Top event names:\n")
w(inv.event_name.value_counts().head(15).to_string())
w("")

w("## Most common event names overall\n")
w(df.event_name.value_counts().head(15).to_string())
w("")

w("## Leakage check: how separable are collections by environment fields?\n")
for col in ["account_id", "user_agent"]:
    n = df.groupby(col)["collection"].nunique()
    w(f"- {col}: {len(n):,} distinct values, {int((n == 1).sum()):,} appear in only one collection "
      f"({(n == 1).mean():.0%}) -> must be masked before training")
w("")

Path("reports").mkdir(exist_ok=True)
Path("reports/dataset_audit.md").write_text("\n".join(out))
print("\n".join(out))
