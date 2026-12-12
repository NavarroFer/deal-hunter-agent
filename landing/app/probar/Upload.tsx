"use client";

import { FileSpreadsheet, FileText, FileUp, X } from "lucide-react";
import { accept, extension, MAX_FILES } from "./files";

const size = (bytes: number) => (bytes < 1_000_000 ? `${Math.max(1, Math.round(bytes / 1000))} KB` : `${(bytes / 1_000_000).toFixed(1)} MB`);

export function Upload({
  files,
  onAdd,
  onRemove,
  onExample,
}: {
  files: File[];
  onAdd: (added: File[]) => void;
  onRemove: (index: number) => void;
  onExample: () => void;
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
        <p className="hint">PDF o Excel, hasta {MAX_FILES} archivos. También CSV, Markdown y texto.</p>
        <label htmlFor="files" className="btn secondary small">Elegir archivos</label>
      </div>

      {files.length > 0 ? (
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
      ) : (
        <p className="example">
          ¿No tenés ninguno a mano? <button type="button" onClick={onExample}>Cargar tres presupuestos de ejemplo</button>
        </p>
      )}
    </>
  );
}
