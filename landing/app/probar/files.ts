import { translator, type Locale } from "../../lib/i18n";

// Turns what suppliers send into the attachments the agent reads. The agent takes
// text, CSV and PDF, so Excel is converted to text here, in the browser.

export type Attachment = { name: string; mime: string; data: string };

export const MAX_FILES = 5;
export const MAX_DATA = 3_800_000; // base64 characters; the proxy takes 4 MB
export const accept = ".pdf,.xlsx,.csv,.txt,.md";

const MIME_TYPES: Record<string, string> = { pdf: "application/pdf", csv: "text/csv", md: "text/markdown" };

export const extension = (name: string) => name.split(".").pop()!.toLowerCase();

/** Why this file cannot be read, or "" when it can. */
export function rejection(file: File, locale: Locale): string {
  const t = translator(locale);
  const ext = extension(file.name);
  if (accept.split(",").includes(`.${ext}`)) return "";
  if (ext === "xls") return t(`${file.name} es un Excel viejo. Guardalo como .xlsx y volvé a subirlo.`, `${file.name} uses an older Excel format. Save it as .xlsx and upload it again.`);
  return t(`${file.name}: por ahora leo PDF, Excel (.xlsx), CSV, Markdown o texto.`, `${file.name}: supported formats are PDF, Excel (.xlsx), CSV, Markdown and text.`);
}

const LABEL = /:$|^(proveedor|[ií]tem|producto|cantidad|precio unitario|precio|total|moneda|iva|entrega|plazo|pago|forma de pago|condiciones de pago|validez|v[aá]lido hasta|e?-?mail)$/i;

function rowText(row: unknown[]): string {
  const cells = row
    .filter((cell) => cell !== null && cell !== "")
    .map((cell) => {
      if (cell instanceof Date) return cell.toISOString().slice(0, 10);
      // Three decimals would read as thousands on the other side.
      if (typeof cell === "number") return String(Number.isInteger(cell) ? cell : cell.toFixed(2));
      return String(cell).replace(/\s+/g, " ").trim();
    });
  // A label next to its value ("Proveedor" | "OfiMax") reads as one line.
  const itemRow = /^([ií]tem|producto)$/i.test(cells[0] ?? "") && /^\d/.test(cells[2] ?? "");
  if (cells.length > 1 && LABEL.test(cells[0]) && (cells.length === 2 || cells[0].endsWith(":") || itemRow)) {
    return `${cells[0].replace(/\s*:$/, "")}: ${cells.slice(1).join(" | ")}`;
  }
  return cells.join(" | ");
}

async function excelText(file: File, locale: Locale): Promise<string> {
  const { default: readExcel } = await import("read-excel-file/browser");
  try {
    const sheets = await readExcel(file);
    return sheets.flatMap((sheet) => sheet.data.map(rowText)).filter(Boolean).join("\n");
  } catch {
    throw new Error(translator(locale)(`No pude leer ${file.name}. Abrilo y volvé a guardarlo como .xlsx.`, `Could not read ${file.name}. Open it and save it again as .xlsx.`));
  }
}

function base64(blob: Blob, name: string, locale: Locale): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1] ?? "");
    reader.onerror = () => reject(new Error(translator(locale)(`No pude leer ${name}.`, `Could not read ${name}.`)));
    reader.readAsDataURL(blob);
  });
}

export async function attach(file: File, locale: Locale): Promise<Attachment> {
  const ext = extension(file.name);
  const blob = ext === "xlsx" ? new Blob([await excelText(file, locale)]) : file;
  const mime = MIME_TYPES[ext] || "text/plain";
  return { name: file.name, mime, data: await base64(blob, file.name, locale) };
}
