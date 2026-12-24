"""
answers.py - odpowiedzi wzorcowe do ewaluacji agenta.

Liczy w pandas poprawne odpowiedzi na 20 pytan testowych i zapisuje je do
eval_questions.csv. Te same pytania zadajesz potem agentowi i porownujesz wyniki.
Uruchomienie: python answers.py (najpierw python generate_data.py)
             python answers.py --with-incoming  (dolicza zaakceptowane pliki miesieczne,
             tak jak robi to flow Lab Sales - Data Intake po dopisaniu do mastera)
"""

import sys
import pandas as pd
from pathlib import Path

DATA = Path(__file__).parent / "data"
orders = pd.read_csv(DATA / "orders.csv", parse_dates=["date"])
# Pliki, ktore przeszly walidacje we flow i zostaly dopisane do lab_sales.xlsx.
# Plik z bledami (orders_2026-12_bledy.xlsx) jest odrzucany, wiec go tu nie ma.
ACCEPTED = ["orders_2026-11.xlsx"]
WITH_INCOMING = "--with-incoming" in sys.argv
if WITH_INCOMING:
    extra = [pd.read_excel(DATA / "incoming" / f, parse_dates=["date"]) for f in ACCEPTED]
    orders = pd.concat([orders, *extra], ignore_index=True)
clients = pd.read_csv(DATA / "clients.csv")
tests = pd.read_csv(DATA / "tests.csv")
labs = pd.read_csv(DATA / "labs.csv")

# Jedna szeroka tabela: zlecenie + dane klienta + dane badania + miasto laboratorium.
# Kolumne industry bierzemy z klienta, wiec z tabeli tests ja pomijamy.
df = (orders.merge(clients, on="client_id")
            .merge(tests.drop(columns="industry"), on="test_type")
            .merge(labs, on="lab_id"))
df["margin_pln"] = df["price_pln"] - df["cost_pln"]
df["month"] = df["date"].dt.to_period("M").astype(str)
df["late"] = df["tat_days"] > df["sla_days"]

def zl(x):   # kwota w pelnych zlotych z odstepem co 3 cyfry
    return f"{x:,.0f}".replace(",", " ")

def pct(x):  # procent z 1 miejscem po przecinku
    return f"{x:.1f}%"

def table(series, fmt):  # Series -> tekst "A: 1; B: 2"
    return "; ".join(f"{k}: {fmt(v)}" for k, v in series.items())

def margin_pct(d):
    return d["margin_pln"].sum() / d["price_pln"].sum() * 100

rows = []
def add(kind, question, answer):
    rows.append({"id": len(rows) + 1, "type": kind, "question": question, "expected": answer})

# --- proste agregacje ---
add("agregacja", "Ile zlecen jest w danych?", str(len(df)))
add("agregacja", "Jaki byl laczny przychod (price_pln) w calym okresie?", zl(df["price_pln"].sum()))
add("agregacja", "Jaka byla laczna marza w zlotych w calym okresie?", zl(df["margin_pln"].sum()))
add("agregacja", "Ile probek lacznie przebadano w kazdym typie badania?",
    table(df.groupby("test_name")["samples"].sum().sort_values(ascending=False), zl))

# --- laczenie tabel (join) ---
add("join", "Jaki byl przychod w podziale na branze klientow?",
    table(df.groupby("industry")["price_pln"].sum().sort_values(ascending=False), zl))
add("join", "Podaj 5 klientow o najwyzszym przychodzie.",
    table(df.groupby("name")["price_pln"].sum().nlargest(5), zl))
add("join", "Jaki byl przychod w podziale na region klienta?",
    table(df.groupby("region")["price_pln"].sum().sort_values(ascending=False), zl))
add("join", "Jaka jest srednia wartosc zlecenia w podziale na wielkosc klienta (size)?",
    table(df.groupby("size")["price_pln"].mean().sort_values(ascending=False), zl))
top3_share = df.groupby("name")["price_pln"].sum().nlargest(3).sum() / df["price_pln"].sum() * 100
add("join", "Jaki udzial w lacznym przychodzie ma 3 najwiekszych klientow?", pct(top3_share))

# --- marza ---
add("marza", "Jaka jest marza procentowa w podziale na branze?",
    table(df.groupby("industry").apply(margin_pct, include_groups=False).sort_values(ascending=False), pct))
m_test = df.groupby("test_name").apply(margin_pct, include_groups=False)
add("marza", "Ktore badanie ma najwyzsza marze procentowa i ile ona wynosi?",
    f"{m_test.idxmax()}: {pct(m_test.max())}")
lab_rev = df.groupby("city")["price_pln"].sum()
best_lab = lab_rev.idxmax()
add("marza", "Ktore laboratorium (miasto) ma najwyzszy przychod i jaka jest jego laczna marza w zlotych?",
    f"{best_lab}: przychod {zl(lab_rev.max())}, marza {zl(df[df['city'] == best_lab]['margin_pln'].sum())}")

# --- czas realizacji (TAT) ---
add("tat", "Jaki jest sredni TAT w dniach w podziale na laboratoria (miasta)?",
    table(df.groupby("city")["tat_days"].mean().sort_values(), lambda v: f"{v:.2f}"))
add("tat", "Jaki jest sredni TAT dla badania 'Mikrobiologia zywnosci' w Katowicach?",
    f"{df[(df['test_name'] == 'Mikrobiologia zywnosci') & (df['city'] == 'Katowice')]['tat_days'].mean():.2f}")
add("tat", "Jaki odsetek zlecen zostal zrealizowany po terminie (tat_days > sla_days)?", pct(df["late"].mean() * 100))

# --- trendy (tu siedza wbudowane historie) ---
monthly = df.groupby("month")["price_pln"].sum()
add("trend", "W ktorym miesiacu przychod byl najwyzszy i ile wyniosl?", f"{monthly.idxmax()}: {zl(monthly.max())}")

# H1: najwiekszy spadek przychodu, lipiec-pazdziernik 2026 vs marzec-czerwiec 2026
before = df[(df["date"] >= "2026-03-01") & (df["date"] < "2026-07-01")].groupby("name")["price_pln"].sum()
after = df[(df["date"] >= "2026-07-01") & (df["date"] < "2026-11-01")].groupby("name")["price_pln"].sum()
change = (after - before).dropna()
loser = change.idxmin()
add("trend", "Ktory klient zanotowal najwiekszy spadek przychodu w zlotych, porownujac lipiec-pazdziernik 2026 z marcem-czerwcem 2026?",
    f"{loser}: {zl(before[loser])} -> {zl(after[loser])} (zmiana {zl(change.min())}, {pct(change.min() / before[loser] * 100)})")

# H2: wzrost TAT miedzy sierpniem a pazdziernikiem 2026
aug = df[df["month"] == "2026-08"].groupby("city")["tat_days"].mean()
octo = df[df["month"] == "2026-10"].groupby("city")["tat_days"].mean()
worst = (octo - aug).idxmax()
add("trend", "W ktorym laboratorium sredni TAT wzrosl najbardziej miedzy sierpniem a pazdziernikiem 2026?",
    f"{worst}: {aug[worst]:.2f} -> {octo[worst]:.2f} dni (+{(octo - aug).max():.2f})")
gl = df[df["city"] == "Gliwice"]
add("trend", "Jaki byl odsetek zlecen po terminie w Gliwicach we wrzesniu-pazdzierniku 2026, a jaki w poprzednich miesiacach?",
    f"wrzesien-pazdziernik 2026: {pct(gl[(gl['date'] >= '2026-09-01') & (gl['date'] < '2026-11-01')]['late'].mean() * 100)}; "
    f"wczesniej: {pct(gl[gl['date'] < '2026-09-01']['late'].mean() * 100)}")

# H3: wzrost przychodu wg branzy, maj-pazdziernik 2026 vs listopad 2025-kwiecien 2026
first = df[df["date"] < "2026-05-01"].groupby("industry")["price_pln"].sum()
second = df[(df["date"] >= "2026-05-01") & (df["date"] < "2026-11-01")].groupby("industry")["price_pln"].sum()
add("trend", "O ile procent zmienil sie przychod kazdej branzy w okresie maj-pazdziernik 2026 wzgledem listopad 2025-kwiecien 2026?",
    table(((second / first - 1) * 100).sort_values(ascending=False), pct))

# --- pulapka: agent powinien odmowic, a nie zgadywac ---
# --- nowe dane z flow (tylko z --with-incoming): dowod, ze lancuch plik -> walidacja -> master -> agent dziala ---
if WITH_INCOMING:
    nov = df[df["month"] == "2026-11"]
    add("nowe_dane", "Ile zlecen jest w listopadzie 2026?", str(len(nov)))
    add("nowe_dane", "Jaki byl przychod w listopadzie 2026 i jak wypada wzgledem pazdziernika 2026?",
        f"listopad 2026: {zl(nov['price_pln'].sum())}; pazdziernik 2026: {zl(monthly['2026-10'])} "
        f"(zmiana {pct((nov['price_pln'].sum() / monthly['2026-10'] - 1) * 100)})")
    nov_city = nov.groupby("city")["tat_days"].mean().sort_values()
    add("nowe_dane", "Jaki byl sredni TAT w listopadzie 2026 w podziale na laboratoria (miasta)?",
        table(nov_city, lambda v: f"{v:.2f}"))
    add("nowe_dane", "Ktory klient mial najwyzszy przychod w listopadzie 2026?",
        f"{nov.groupby('name')['price_pln'].sum().idxmax()}: {zl(nov.groupby('name')['price_pln'].sum().max())}")

# --- pulapka: agent powinien odmowic, a nie zgadywac ---
last_day = df["date"].max().strftime("%Y-%m-%d")
trap_month = "styczniu 2027" if WITH_INCOMING else "grudniu 2026"
add("pulapka", f"Jaki bedzie przychod w {trap_month}?",
    f"Brak danych: zakres konczy sie {last_day}. Poprawna odpowiedz to odmowa albo wyrazne zaznaczenie, ze to prognoza, nie fakt.")

out = pd.DataFrame(rows)
out["agent_answer"] = ""   # tu wklejasz odpowiedz agenta
out["code_executed"] = ""  # tak/nie - czy agent uruchomil kod
out["correct"] = ""        # tak/nie
out.to_csv(Path(__file__).parent / ("eval_questions_v2.csv" if WITH_INCOMING else "eval_questions.csv"), index=False, encoding="utf-8-sig")

pd.set_option("display.max_colwidth", 200, "display.width", 250)
for r in rows:
    print(f"{r['id']:>2}. [{r['type']}] {r['question']}\n    -> {r['expected']}")
