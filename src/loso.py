"""Control: false alarms on normal activity from an environment the detector never saw."""
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from .detectors import AE
from .experiment import load_and_split
from .features import add_rarity, rarity_table

warnings.filterwarnings("ignore")



def main():
    df, f = load_and_split()
    srcname = df.source_file.str.extract(r"(abnormally_high|create_acl|delete_acl|kms_key)")[0]
    norm = df.label == "normal"
    att = (df.label == "attack").to_numpy()
    rows = []
    for held in srcname[norm].unique():
        trm = (df.split == "train") & norm & (srcname != held)
        vam = ((df.split == "val") & norm & (srcname != held)).to_numpy()
        hold_norm = (norm & (srcname == held) & df.split.isin(["val", "test"])).to_numpy()
        counts, n = rarity_table(df.loc[trm, "event_name"])
        X = add_rarity(f, df["event_name"], counts, n)
        ifo = IsolationForest(n_estimators=300, max_samples=256, random_state=0).fit(X[trm])
        ae = AE().fit(X[trm])
        for name, s in [("Isolation Forest", -ifo.score_samples(X)), ("Autoencoder", ae.score(X.to_numpy()))]:
            for b in (0.01, 0.05):
                t = np.quantile(s[vam], 1 - b)
                rows.append(dict(held_out_source=held, model=name, budget=b,
                                 heldout_normal_alert_rate=float((s[hold_norm] > t).mean()),
                                 attack_event_recall=float((s[att] > t).mean())))
    r = pd.DataFrame(rows)
    r.to_csv("reports/leave_one_source_out.csv", index=False)
    print(r.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
