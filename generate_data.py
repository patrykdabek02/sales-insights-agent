"""
generate_data.py - generator fikcyjnych danych sprzedazowych laboratorium badawczego.

Tworzy 4 powiazane tabele (labs, tests, clients, orders) i zapisuje je jako:
  - data/labs.csv, data/tests.csv, data/clients.csv, data/orders.csv
  - data/lab_sales.xlsx (plik calosciowy: 4 arkusze, kazdy jako tabela Excela tblOrders/tblClients/tblTests/tblLabs)

W dane sa celowo wbudowane 3 "historie" (trendy), ktore agent ma potem odkryc:
  H1: duzy klient C003 od 2026-07-01 zamawia ok. 35% mniej niz w poprzednich 4 miesiacach
  H2: w laboratorium L2 (Gliwice) od 2026-09-01 rosnie czas realizacji (TAT)
  H3: branza pharma ma najwyzsza marze, ale jako jedyna nie rosnie (lekko spada)

Wszystkie firmy i liczby sa zmyslone. Uruchomienie: python generate_data.py
"""

import numpy as np
import pandas as pd
from pathlib import Path

from excel_utils import write_tables

# Stale ziarno losowosci: kazde uruchomienie daje identyczne dane.
# Dzieki temu odpowiedzi wzorcowe w ewaluacji nie zmieniaja sie miedzy uruchomieniami.
rng = np.random.default_rng(42)

OUT = Path(__file__).parent / "data"
OUT.mkdir(exist_ok=True)

START = pd.Timestamp("2025-11-01")
END = pd.Timestamp("2026-10-31")
N_CANDIDATES = 6000  # liczba zlecen przed "przerzedzaniem" (patrz sekcja 3)

# ---------------------------------------------------------------------------
# 1. SLOWNIKI (male tabele opisujace laboratoria, badania i klientow)
# ---------------------------------------------------------------------------

labs = pd.DataFrame({
    "lab_id": ["L1", "L2", "L3", "L4"],
    "city": ["Katowice", "Gliwice", "Krakow", "Wroclaw"],
})

# Kazde badanie nalezy do jednej branzy. margin_pct to docelowa marza,
# standard_tat_days to typowy czas realizacji, sla_days to termin obiecany klientowi.
tests = pd.DataFrame({
    "test_type": ["T1", "T2", "T3", "T4", "T5", "T6"],
    "test_name": [
        "Mikrobiologia zywnosci",
        "Pozostalosci pestycydow",
        "Analiza wody",
        "Metale ciezkie w glebie",
        "Badania stabilnosci lekow",
        "Czystosc mikrobiologiczna lekow",
    ],
    "industry": ["food", "food", "environment", "environment", "pharma", "pharma"],
    "base_price_pln": [180, 420, 150, 310, 950, 640],   # cena za 1 probke
    "margin_pct": [0.28, 0.33, 0.25, 0.30, 0.45, 0.42],  # H3: pharma najwyzej
    "standard_tat_days": [3, 5, 4, 6, 10, 7],
})
tests["sla_days"] = tests["standard_tat_days"] + 2

# 30 fikcyjnych klientow: 14 food, 9 environment, 7 pharma.
client_names = [
    # food
    "Zielona Dolina Foods", "Mleczna Kraina", "Piekarnie Podbeskidzkie", "Smak Slaska",
    "Owocowy Sad", "Wedliny Jurajskie", "Chlodnia Polnoc", "Tlocznia Sokow Rosa",
    "Makarony Babuni", "Przetwory Lesne", "Ser i Maslo", "Bio Spizarnia",
    "Rybne Delikatesy", "Mlyn Gorny",
    # environment
    "Wodociagi Dolina", "Eko Monitoring", "Kopalnia Kruszyw Skala", "Oczyszczalnia Nurt",
    "Geo Serwis", "Zielony Recykling", "Stacja Uzdatniania Zrodlo", "Rekultywacja Plus",
    "Aqua Kontrola",
    # pharma
    "Farma Silesia", "Medica Lab", "Apteka Naturalna Produkcja", "Biotech Wawel",
    "Suplementy Vita", "Leki Odra", "Kosmofarm",
]
industries = ["food"] * 14 + ["environment"] * 9 + ["pharma"] * 7

clients = pd.DataFrame({
    "client_id": [f"C{i:03d}" for i in range(1, 31)],
    "name": client_names,
    "industry": industries,
})
# Wielkosc klienta decyduje o tym, jak czesto zamawia (waga) i jaki ma rabat.
clients["size"] = rng.choice(["small", "medium", "large"], size=30, p=[0.5, 0.35, 0.15])
# C003 musi byc duzym klientem z branzy food, bo to bohater historii H1.
clients.loc[clients["client_id"] == "C003", "size"] = "large"
clients["region"] = rng.choice(
    ["slaskie", "malopolskie", "dolnoslaskie", "opolskie"], size=30, p=[0.45, 0.25, 0.2, 0.1]
)

size_weight = {"small": 1, "medium": 2.5, "large": 6}       # jak czesto klient zamawia
size_discount = {"small": 0.00, "medium": 0.05, "large": 0.10}  # rabat od ceny bazowej
region_home_lab = {"slaskie": ["L1", "L2"], "malopolskie": ["L3"],
                   "dolnoslaskie": ["L4"], "opolskie": ["L2"]}
# Kazdy klient ma jedno "domowe" laboratorium w swoim regionie.
clients["home_lab"] = [rng.choice(region_home_lab[r]) for r in clients["region"]]

# ---------------------------------------------------------------------------
# 2. ZLECENIA - najpierw losujemy "kandydatow"
# ---------------------------------------------------------------------------

dates = pd.date_range(START, END)  # wszystkie dni w okresie

# Klient losowany z wagami: duzy klient trafia sie 6 razy czesciej niz maly.
w = clients["size"].map(size_weight).to_numpy()
client_idx = rng.choice(len(clients), size=N_CANDIDATES, p=w / w.sum())
picked = clients.iloc[client_idx].reset_index(drop=True)

orders = pd.DataFrame({
    "date": rng.choice(dates, size=N_CANDIDATES),
    "client_id": picked["client_id"],
})
orders["industry"] = picked["industry"]  # kolumna pomocnicza, na koncu ja usuwamy

# Badanie musi pasowac do branzy klienta (firma spozywcza nie zleca badan lekow).
tests_by_industry = tests.groupby("industry")["test_type"].apply(list).to_dict()
orders["test_type"] = [rng.choice(tests_by_industry[ind]) for ind in orders["industry"]]

# Laboratorium: w 80% przypadkow domowe, w 20% dowolne inne.
use_home = rng.random(N_CANDIDATES) < 0.8
random_lab = rng.choice(labs["lab_id"], size=N_CANDIDATES)
orders["lab_id"] = np.where(use_home, picked["home_lab"], random_lab)

# Liczba probek: wiekszosc zlecen jest mala, czasem trafia sie duze (rozklad geometryczny).
orders["samples"] = np.clip(rng.geometric(p=0.18, size=N_CANDIDATES), 1, 40)

# ---------------------------------------------------------------------------
# 3. HISTORIE H3 i H1 - "przerzedzanie" zlecen
# ---------------------------------------------------------------------------

# t = pozycja zlecenia w czasie: 0 na poczatku okresu, 1 na koncu.
t = (orders["date"] - START).dt.days / (END - START).days

# H3: kazda branza ma inne tempo wzrostu liczby zlecen w ciagu roku.
# Zlecenie zostaje z prawdopodobienstwem rosnacym w czasie; im wieksze growth,
# tym wiecej zlecen przezywa pod koniec okresu. Pharma rosnie prawie wcale.
growth = {"food": 0.35, "environment": 0.25, "pharma": 0.03}
g = orders["industry"].map(growth)
keep_prob = (1 + g * t) / (1 + max(growth.values()))
orders = orders[rng.random(len(orders)) < keep_prob].copy()

# H1: klient C003 od 1 lipca 2026 traci losowo polowe zlecen. Poniewaz branza food
# w tym czasie rosnie, widoczny spadek wzgledem poprzednich 4 miesiecy to ok. 35%.
h1_mask = (orders["client_id"] == "C003") & (orders["date"] >= "2026-07-01")
drop = h1_mask & (rng.random(len(orders)) < 0.50)
orders = orders[~drop].copy()

# ---------------------------------------------------------------------------
# 4. CENA, KOSZT, TAT
# ---------------------------------------------------------------------------

orders = orders.merge(tests[["test_type", "base_price_pln", "margin_pct", "standard_tat_days"]],
                      on="test_type", how="left")
orders = orders.merge(clients[["client_id", "size"]], on="client_id", how="left")
n = len(orders)

# Cena = cena bazowa * liczba probek * (1 - rabat) * maly szum (+/- 3%).
discount = orders["size"].map(size_discount)
orders["price_pln"] = (orders["base_price_pln"] * orders["samples"] * (1 - discount)
                       * rng.uniform(0.97, 1.03, n)).round(2)

# Koszt wynika z marzy badania, z szumem +/- 5%. Marza zl = price_pln - cost_pln.
orders["cost_pln"] = (orders["price_pln"] * (1 - orders["margin_pct"])
                      * rng.uniform(0.95, 1.05, n)).round(2)

# TAT = standardowy czas badania + losowe odchylenie, minimum 1 dzien.
tat = orders["standard_tat_days"] + rng.normal(0, 0.8, n)

# H2: w L2 (Gliwice) od 1 wrzesnia 2026 TAT rosnie o 0.4 dnia z kazdym tygodniem.
h2_start = pd.Timestamp("2026-09-01")
weeks_since = ((orders["date"] - h2_start).dt.days / 7).clip(lower=0)
tat = tat + np.where(orders["lab_id"] == "L2", weeks_since * 0.4, 0)
orders["tat_days"] = np.clip(tat, 1, None).round(1)

# ---------------------------------------------------------------------------
# 5. PORZADKI I ZAPIS
# ---------------------------------------------------------------------------

orders = orders.sort_values("date").reset_index(drop=True)
orders["order_id"] = [f"ORD{i:05d}" for i in range(1, len(orders) + 1)]
orders = orders[["order_id", "date", "client_id", "lab_id", "test_type",
                 "samples", "price_pln", "cost_pln", "tat_days"]]
clients_out = clients[["client_id", "name", "industry", "size", "region"]]

# utf-8-sig = UTF-8 z naglowkiem BOM, dzieki czemu Excel poprawnie czyta plik CSV.
for name, df in [("labs", labs), ("tests", tests), ("clients", clients_out), ("orders", orders)]:
    df.to_csv(OUT / f"{name}.csv", index=False, encoding="utf-8-sig")

# Plik calosciowy: 4 arkusze, kazdy jako tabela Excela (tblOrders itd.),
# bo do tabeli tblOrders Power Automate bedzie dopisywal nowe zlecenia.
write_tables(OUT / "lab_sales.xlsx", [
    ("orders", orders, "tblOrders"),
    ("clients", clients_out, "tblClients"),
    ("tests", tests, "tblTests"),
    ("labs", labs, "tblLabs"),
])

# ---------------------------------------------------------------------------
# 6. KONTROLA - czy historie faktycznie widac w danych
# ---------------------------------------------------------------------------

orders["month"] = orders["date"].dt.to_period("M")
full = orders.merge(clients_out, on="client_id").merge(tests.drop(columns="industry"), on="test_type")

print(f"Zlecen: {len(orders)}, okres: {orders['date'].min().date()} - {orders['date'].max().date()}")

print("\nH1: liczba zlecen klienta C003 na miesiac (spadek od 2026-07)")
print(orders[orders["client_id"] == "C003"].groupby("month").size().to_string())

print("\nH2: sredni TAT na miesiac wg laboratorium (L2 rosnie od 2026-09)")
print(orders.groupby(["month", "lab_id"])["tat_days"].mean().unstack().round(2).tail(5).to_string())

print("\nH3: marza % i wzrost przychodu wg branzy (druga polowa okresu vs pierwsza)")
full["half"] = np.where(full["date"] < "2026-05-01", "H1", "H2")
rev = full.groupby(["industry", "half"])["price_pln"].sum().unstack()
summary = pd.DataFrame({
    "marza_pct": ((full["price_pln"] - full["cost_pln"]).groupby(full["industry"]).sum()
                  / full.groupby("industry")["price_pln"].sum() * 100).round(1),
    "wzrost_pct": ((rev["H2"] / rev["H1"] - 1) * 100).round(1),
})
print(summary.to_string())
