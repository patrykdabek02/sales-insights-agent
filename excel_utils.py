"""
excel_utils.py - zapis DataFrame'ow do Excela jako prawdziwe tabele Excela.

Dlaczego tabele: Power Automate (lacznik Excel Online Business) potrafi czytac
i dopisywac wiersze tylko do obiektow typu Tabela, nie do zwyklych zakresow komorek.
"""

from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
import pandas as pd


def _cell(v):
    """Wartosc do komorki: daty bez godziny, brak danych jako pusta komorka."""
    if isinstance(v, pd.Timestamp):
        return v.date()
    if not isinstance(v, str) and pd.isna(v):
        return None
    return v


def write_tables(path, sheets):
    """sheets: lista krotek (nazwa_arkusza, DataFrame, nazwa_tabeli)."""
    wb = Workbook()
    wb.remove(wb.active)  # usuwamy pusty arkusz tworzony domyslnie

    for sheet_name, df, table_name in sheets:
        ws = wb.create_sheet(sheet_name)
        ws.append(list(df.columns))  # naglowki
        for row in df.itertuples(index=False):
            # daty zapisujemy jako date (bez godziny), reszta bez zmian
            ws.append([_cell(v) for v in row])

        n_rows, n_cols = len(df) + 1, len(df.columns)
        ref = f"A1:{get_column_letter(n_cols)}{n_rows}"
        table = Table(displayName=table_name, ref=ref)
        table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
        ws.add_table(table)

        # format daty i szerokosc kolumn, zeby plik dalo sie czytac po otwarciu
        for i, col in enumerate(df.columns, start=1):
            letter = get_column_letter(i)
            if pd.api.types.is_datetime64_any_dtype(df[col]):
                for cell in ws[letter][1:]:
                    cell.number_format = "yyyy-mm-dd"
            width = max(len(str(col)), *(len(str(v)) for v in df[col].head(200))) + 2
            ws.column_dimensions[letter].width = min(width, 40)
        ws.freeze_panes = "A2"

    wb.save(path)
