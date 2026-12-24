// appendOrders - Office Script wywolywany z flow "Lab Sales - Data Intake" (akcja Append to master).
// Dopisuje zaakceptowane wiersze z miesiecznego pliku do tblOrders w lab_sales.xlsx.
// Idempotentny: order_id, ktore juz sa w masterze, sa pomijane (ochrona przed podwojnym importem).
// Uwaga: w edytorze Excel kazda funkcja jest w jednej linii, bo auto-domykanie nawiasow psulo wklejanie.
interface AppendResult { added: number; skipped: number; }

function main(workbook: ExcelScript.Workbook, rowsJson: string): AppendResult {
  const table = workbook.getTable("tblOrders");
  const headers = table.getHeaderRowRange().getValues()[0].map(h => String(h));
  const existing = new Set<string>();
  if (table.getRowCount() > 0) {
    table.getColumnByName("order_id").getRangeBetweenHeaderAndTotal().getValues()
      .forEach(r => existing.add(String(r[0])));
  }
  const rows = JSON.parse(rowsJson) as { [key: string]: string | number }[];
  const toAdd: (string | number)[][] = [];
  let skipped = 0;
  for (const r of rows) {
    const id = r["order_id"] === undefined ? "" : String(r["order_id"]);
    if (id === "" || existing.has(id)) { skipped++; continue; }
    existing.add(id);
    toAdd.push(headers.map(h => convertValue(h, r[h])));
  }
  if (toAdd.length > 0) { table.addRows(-1, toAdd); }
  return { added: toAdd.length, skipped: skipped };
}

// Excel connector zwraca wszystko jako tekst: daty ISO -> numer seryjny Excela, liczby -> number, ID zostaja tekstem.
function convertValue(header: string, value: string | number | undefined): string | number {
  if (value === undefined || value === null || value === "") { return ""; }
  if (header === "date") {
    const parts = String(value).substring(0, 10).split("-").map(p => Number(p));
    return (Date.UTC(parts[0], parts[1] - 1, parts[2]) - Date.UTC(1899, 11, 30)) / 86400000;
  }
  const n = Number(value);
  if (header.endsWith("_id") || header === "test_type" || isNaN(n)) { return String(value); }
  return n;
}
