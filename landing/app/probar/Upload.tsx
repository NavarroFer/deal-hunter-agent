"use client";

import { Download, FileSpreadsheet, FileText, FileUp, X } from "lucide-react";
import { accept, extension, MAX_FILES } from "./files";

const size = (bytes: number) => (bytes < 1_000_000 ? `${Math.max(1, Math.round(bytes / 1000))} KB` : `${(bytes / 1_000_000).toFixed(1)} MB`);

export function Upload({
  files,
  onAdd,
  onRemove,
}: {
  files: File[];
  onAdd: (added: File[]) => void;
  onRemove: (index: number) => void;
}) {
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
        <p><strong>Arrastrá acá lo que te mandaron los proveedores</strong></p>
        <p className="hint">Subí de 2 a {MAX_FILES} archivos: PDF, Excel, CSV, Markdown o texto.</p>
        <label htmlFor="files" className="btn secondary small">Elegir archivos</label>
      </div>

      <div className="actions">
        <a className="btn secondary small" href="/ejemplos/presupuestos-de-ejemplo.zip" download>
          Descargar 5 ejemplos <Download aria-hidden="true" />
        </a>
        <p className="hint">¿No tenés presupuestos a mano? Descomprimí el .zip y subí los archivos.</p>
      </div>

      {files.length > 0 && (
        <ul className="files">
          {files.map((file, i) => {
            const Icon = ["xlsx", "csv"].includes(extension(file.name)) ? FileSpreadsheet : FileText;
            return (
              <li key={`${file.name}-${i}`}>
                <Icon aria-hidden="true" />
                <span>{file.name}</span>
                <small>{size(file.size)}</small>
                <button type="button" className="icon-btn" aria-label={`Quitar ${file.name}`} onClick={() => onRemove(i)}>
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
