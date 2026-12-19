"use client";

import { numberLocale, translator, type Locale } from "../../lib/i18n";
import { Download, FileSpreadsheet, FileText, FileUp, X } from "lucide-react";
import { accept, extension, MAX_FILES } from "./files";

const size = (bytes: number, locale: Locale) => (bytes < 1_000_000 ? `${Math.max(1, Math.round(bytes / 1000))} KB` : `${(bytes / 1_000_000).toLocaleString(numberLocale(locale), { minimumFractionDigits: 1, maximumFractionDigits: 1 })} MB`);

export function Upload({
  locale,
  files,
  onAdd,
  onRemove,
}: {
  locale: Locale;
  files: File[];
  onAdd: (added: File[]) => void;
  onRemove: (index: number) => void;
}) {
  const t = translator(locale);
  return (
    <>
      <div className="drop">
        <input
          id="files"
          className="sr-only"
          type="file"
          multiple
          accept={accept}
          onChange={(e) => {
            onAdd([...(e.target.files ?? [])]);
            e.target.value = "";
          }}
        />
        <FileUp aria-hidden="true" />
        <p><strong>{t("Arrastrá acá lo que te mandaron los proveedores", "Drag supplier quotes here")}</strong></p>
        <p className="hint">{t(`Subí de 2 a ${MAX_FILES} archivos: PDF, Excel, PNG, CSV, Markdown o texto.`, `Upload 2 to ${MAX_FILES} files in PDF, Excel, PNG, CSV, Markdown or plain text.`)}</p>
        <label htmlFor="files" className="btn secondary small">{t("Elegir archivos", "Choose files")}</label>
      </div>

      <div className="actions">
        <a className="btn secondary small" href="/ejemplos/presupuestos-de-ejemplo.zip" download>
          {t("Descargar 5 ejemplos", "Download 5 sample quotes")} <Download aria-hidden="true" />
        </a>
        <p className="hint">{t("¿No tenés presupuestos a mano? Descomprimí el .zip y subí los archivos.", "Need quotes to try? Unzip the sample files and upload them here. The documents are in Spanish.")}</p>
      </div>

      {files.length > 0 && (
        <ul className="files">
          {files.map((file, i) => {
            const Icon = ["xlsx", "xls", "csv"].includes(extension(file.name)) ? FileSpreadsheet : FileText;
            return (
              <li key={`${file.name}-${i}`}>
                <Icon aria-hidden="true" />
                <span>{file.name}</span>
                <small>{size(file.size, locale)}</small>
                <button type="button" className="icon-btn" aria-label={`${t("Quitar", "Remove")} ${file.name}`} onClick={() => onRemove(i)}>
                  <X aria-hidden="true" />
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </>
  );
}
