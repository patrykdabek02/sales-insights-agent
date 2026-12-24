"""
new_month.py - generuje plik z NOWYMI zleceniami za jeden miesiac, tak jakby
przyszedl z systemu laboratorium. Ten plik wrzucasz do folderu Incoming w SharePoincie,
a przeplyw Power Automate dokleja go do pliku calosciowego lab_sales.xlsx.

Uzycie:
  python new_month.py 2026-11            -> data/incoming/orders_2026-11.xlsx (poprawny plik)
  python new_month.py 2026-12 --errors   -> data/incoming/orders_2026-12_bledy.xlsx
                                            (celowe bledy do przetestowania walidacji)

Nowe zlecenia kontynuuja trendy z generate_data.py:
  H1 klient C003 nadal zamawia o polowe mniej, H2 TAT w Gliwicach rosnie dalej,
  H3 pharma nie rosnie. Numery zlecen sa ciagla kontynuacja (po ORD04944 jest ORD04945).
"""

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

from excel_utils import write_tables

DATA = Path(__file__).parent / "data"
INCOMING = DATA / "incoming"
INCOMING.mkdir(exist_ok=True)

# Te same parametry co w generate_data.py, zeby nowe dane mialy ten sam "charakter".
START, END = pd.Timestamp("2025-11-01"), pd.Timestamp("2026-10-31")  # okres bazowy (do liczenia trendu)
CANDIDATES_PER_MONTH = 500
SIZE_WEIGHT = {"small": 1, "medium": 2.5, "large": 6}
SIZE_DISCOUNT = {"small": 0.00, "medium": 0.05, "large": 0.10}
GROWTH = {"food": 0.35, "environment": 0.25, "pharma": 0.03}

parser = argparse.ArgumentParser()
parser.add_argument("month", help="miesiac w formacie RRRR-MM, np. 2026-11")
parser.add_argument("--errors", action="store_true", help="wstaw celowe bledy do testu walidacji")
args = parser.parse_args()

month_start = pd.Timestamp(f"{args.month}-01")
month_end = month_start + pd.offsets.MonthEnd(0)

# Ziarno zalezy od miesiaca: ten sam miesiac zawsze daje ten sam plik.
rng = np.random.default_rng(int(args.month.replace("-", "")))

clients = pd.read_csv(DATA / "clients.csv")
tests = pd.read_csv(DATA / "tests.csv")
orders_hist = pd.read_csv(DATA / "orders.csv")

# "Domowe" laboratorium klienta nie jest zapisane w clients.csv, wiec odtwarzamy je
# z historii: laboratorium, w ktorym klient zlecal najczesciej.
home_lab = orders_hist.groupby("client_id")["lab_id"].agg(lambda s: s.mode()[0])
clients["home_lab"] = clients["client_id"].map(home_lab)

# Ostatni numer zlecenia: z historii i z plikow wygenerowanych wczesniej w incoming/.
ids = list(orders_hist["order_id"])
for f in INCOMING.glob("orders_*.xlsx"):
    ids += list(pd.read_excel(f)["order_id"].dropna())
last_id = max(int(re.sub(r"\D", "", i)) for i in ids)

# --- losowanie zlecen (ta sama logika co w generate_data.py) ---
w = clients["size"].map(SIZE_WEIGHT).to_numpy()
picked = clients.iloc[rng.choice(len(clients), CANDIDATES_PER_MONTH, p=w / w.sum())].reset_index(drop=True)
days = pd.date_range(month_start, month_end)

o = pd.DataFrame({
    "date": rng.choice(days, CANDIDATES_PER_MONTH),
    "client_id": picked["client_id"],
    "industry": picked["industry"],
})
by_ind = tests.groupby("industry")["test_type"].apply(list).to_dict()
o["test_type"] = [rng.choice(by_ind[i]) for i in o["industry"]]
o["lab_id"] = np.where(rng.random(len(o)) < 0.8, picked["home_lab"],
                       rng.choice(["L1", "L2", "L3", "L4"], len(o)))
o["samples"] = np.clip(rng.geometric(0.18, len(o)), 1, 40)

# H3: trend wzrostu branz liczony tak samo jak w okresie bazowym (t > 1 = po okresie bazowym)
t = (o["date"] - START).dt.days / (END - START).days
keep = (1 + o["industry"].map(GROWTH) * t) / (1 + max(GROWTH.values()))
o = o[rng.random(len(o)) < keep]
# H1: klient C003 nadal traci polowe zlecen
o = o[~((o["client_id"] == "C003") & (rng.random(len(o)) < 0.5))].copy()

o = o.merge(tests[["test_type", "base_price_pln", "margin_pct", "standard_tat_days"]], on="test_type")
o = o.merge(clients[["client_id", "size"]], on="client_id")
n = len(o)
o["price_pln"] = (o["base_price_pln"] * o["samples"] * (1 - o["size"].map(SIZE_DISCOUNT))
                  * rng.uniform(0.97, 1.03, n)).round(2)
o["cost_pln"] = (o["price_pln"] * (1 - o["margin_pct"]) * rng.uniform(0.95, 1.05, n)).round(2)
tat = o["standard_tat_days"] + rng.normal(0, 0.8, n)
# H2: w Gliwicach (L2) TAT dalej rosnie o 0.4 dnia na tydzien od 2026-09-01
weeks = ((o["date"] - pd.Timestamp("2026-09-01")).dt.days / 7).clip(lower=0)
o["tat_days"] = np.clip(tat + np.where(o["lab_id"] == "L2", weeks * 0.4, 0), 1, None).round(1)

o = o.sort_values("date").reset_index(drop=True)
o["order_id"] = [f"ORD{last_id + i:05d}" for i in range(1, len(o) + 1)]
o = o[["order_id", "date", "client_id", "lab_id", "test_type", "samples", "price_pln", "cost_pln", "tat_days"]]

# --- celowe bledy do testu walidacji ---
errors = []
if args.errors:
    o.loc[10, "order_id"] = o.loc[9, "order_id"];   errors.append(f"zdublowany order_id {o.loc[9, 'order_id']} (zlecenia nr 10 i 11 w pliku)")
    o.loc[20, "price_pln"] = np.nan;                errors.append(f"pusta cena w zleceniu {o.loc[20, 'order_id']}")
    o.loc[30, "client_id"] = "C099";                errors.append(f"nieznany klient C099 w zleceniu {o.loc[30, 'order_id']}")
    o.loc[40, "date"] = month_start - pd.Timedelta(days=40)
    errors.append(f"data spoza miesiaca w zleceniu {o.loc[40, 'order_id']}")

name = f"orders_{args.month}" + ("_bledy" if args.errors else "") + ".xlsx"
# Tabela w pliku przychodzacym ma zawsze te sama nazwe: tblIncoming. Przeplyw jej szuka.
write_tables(INCOMING / name, [("orders", o, "tblIncoming")])

print(f"Zapisano {INCOMING / name}: {len(o)} zlecen, {o['order_id'].iloc[0]} - {o['order_id'].iloc[-1]}")
print(f"Przychod: {o['price_pln'].sum():,.0f} zl".replace(",", " "))
print("Sredni TAT wg laboratorium:", o.groupby("lab_id")["tat_days"].mean().round(2).to_dict())
for e in errors:
    print("  BLAD:", e)
