# Sales Insights Agent

**Polski** | [English](README.en.md)

Agent w Copilot Studio, któremu można zadać pytanie o sprzedaż laboratorium i dostać konkretną liczbę. Do tego flow w Power Automate, który co miesiąc sam wrzuca nowe dane.

![demo](docs/demo.gif)

## Jak to działa

1. Wrzucasz plik z zamówieniami za miesiąc do folderu na SharePoincie.
2. Flow go sprawdza. Jeśli są błędy, odrzuca cały plik i wysyła maila z listą złych wierszy. Jeśli jest ok, dopisuje dane do głównego pliku Excela.
3. Agent liczy odpowiedzi w Pythonie na całych danych. Dzięki temu nie zgaduje.
4. Agent ma też narzędzie do sprawdzania statusu importu, więc możesz go zapytać "czy listopad już jest?".

Dane są wymyślone, wygenerowałem je w Pythonie.

## Wyniki

Napisałem 25 pytań, policzyłem poprawne odpowiedzi w pandas i porównałem z tym, co odpowiedział agent.

- Za pierwszym razem wyszło 23/25.
- Poprawiłem dwie rzeczy: agent czytał nieaktualny zakres dat, a do tego zaokrąglał procenty dwa razy.
- Potem puściłem cały test jeszcze raz i wyszło 25/25, bez ani jednej zmyślonej liczby.

Automatyczne oceny z Copilot Studio dały 96%. Dwa "błędy" sprawdziłem ręcznie i to nie były błędy. W jednym agent przetłumaczył nazwy regionów, a w drugim słusznie odmówił odpowiedzi o przyszłości.

W danych schowałem 3 trendy (klient, który przestaje zamawiać, coraz wolniejsze laboratorium i branża z dobrą marżą, która nie rośnie). Agent znalazł wszystkie.

## Co poszło nie tak po drodze

- Pierwsza wersja agenta zmyślała liczby. Dopiero interpreter kodu to naprawił.
- Flow wywalał się na przenoszeniu pliku, bo SharePoint trzymał na nim blokadę. Wbudowany retry tego nie łapie, więc zrobiłem własną pętlę z odczekaniem minuty.
- Uruchamianie skryptu w Excelu nie działało, bo wpisałem ścieżkę do pliku zamiast wybrać go z listy (akcja potrzebuje ID pliku).

## Ograniczenia

- Agent odpowiada po angielsku, chociaż w instrukcji ma po polsku.
- Excel jako baza wystarczy do demo. Przy większej skali dałbym SQL albo Dataverse.

## Co jest w repo

- `generate_data.py`, `new_month.py` - generują dane i kolejne miesiące (`--errors` daje plik z błędami do testu)
- `office_scripts/appendOrders.ts` - skrypt, który dopisuje dane do Excela i nie robi duplikatów
- `agent_instructions.txt`, `kpi_definitions.txt` - instrukcje i definicje dla agenta
- `answers.py` - liczy poprawne odpowiedzi do testów
- `eval_results_v3.csv` - wyniki testu pytanie po pytaniu
- `data/` - wygenerowane dane

## Jak odpalić dane

```
pip install pandas numpy openpyxl
python generate_data.py
python new_month.py 2026-11
python answers.py --with-incoming
```

Agenta i flow trzeba postawić w Copilot Studio i Power Automate. Wszystko, czego do tego potrzeba, jest w plikach powyżej.
