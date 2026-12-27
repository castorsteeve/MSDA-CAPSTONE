# pip install requests pandas
import zipfile
from pathlib import Path

import pandas as pd
import requests

URL = ("https://transtats.bts.gov/PREZIP/"
       "On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_{month}.zip")
OUT = Path("bts_data")
OUT.mkdir(exist_ok=True)

COLS = ["FlightDate", "Reporting_Airline", "Origin", "Dest",
        "CRSDepTime", "Distance", "ArrDel15", "Cancelled", "Diverted"]

def download(month):
    path = OUT / f"ontime_2025_{month:02d}.zip"
    if path.exists():
        return path
    tmp = path.with_suffix(".part")
    with requests.get(URL.format(month=month), stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    if not zipfile.is_zipfile(tmp):
        raise RuntimeError(f"Month {month}: download is not a valid zip")
    tmp.rename(path)
    return path

def load(path):
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.endswith(".csv"))
        with z.open(name) as f:
            return pd.read_csv(f, usecols=COLS, parse_dates=["FlightDate"])

frames = []
for month in range(1, 13):
    print(f"Month {month}...")
    frames.append(load(download(month)))

df = pd.concat(frames, ignore_index=True)
raw_rows = len(df)

# Filters
df = df[(df.Cancelled == 0) & (df.Diverted == 0)].dropna(subset=["ArrDel15"])
df = df.drop(columns=["Cancelled", "Diverted"])

# Derived features
df["DayOfWeek"] = df["FlightDate"].dt.dayofweek   # 0 = Monday
df["DepHour"] = (df["CRSDepTime"] // 100) % 24
df["ArrDel15"] = df["ArrDel15"].astype(int)

df.to_csv(OUT / "flights_2025.csv.gz", index=False)

print(f"Rows: {raw_rows:,} raw, {len(df):,} after filtering")
print(f"Delay rate: {df.ArrDel15.mean():.1%}")