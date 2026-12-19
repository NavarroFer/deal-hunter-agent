import { useId } from "react";
import { scoreWeights, toPreference, type Priority, type ScoreWeights } from "../../lib/data";
import { translator, type Locale } from "../../lib/i18n";

export function PriorityPicker({ locale, priority, custom, disabled, onPriority, onCustom }: {
  locale: Locale;
  priority: Priority;
  custom: ScoreWeights;
  disabled: boolean;
  onPriority: (priority: Priority) => void;
  onCustom: (weights: ScoreWeights) => void;
}) {
  const t = translator(locale);
  const group = useId();
  const options = [
    ["balanced", t("Equilibrado", "Balanced")],
    ["price", t("Menor precio final", "Lowest total price")],
    ["delivery", t("Entrega rápida", "Fastest delivery")],
    ["custom", t("Personalizar", "Customize")],
  ] as const;
  const applied = toPreference("custom", custom);

  return (
    <fieldset className="priority-picker" disabled={disabled}>
      <legend>{t("¿Qué priorizás en esta compra?", "What matters most for this purchase?")}</legend>
      <div className="priority-options">
        {options.map(([value, label]) => (
          <label key={value}>
            <input type="radio" name={group} checked={priority === value} onChange={() => onPriority(value)} />
            <span>{label}</span>
          </label>
        ))}
      </div>
      {priority === "custom" && (
        <div className="priority-custom">
          <p className="hint">{t("Subí lo que más te importa. El puntaje se reparte en 100 puntos.", "Raise what matters most. The score is scaled to 100 points.")}</p>
          {scoreWeights(locale).map(({ apiKey, label }) => (
            <label key={apiKey}>
              <span>{label}</span>
              <input
                type="range" min={0} max={100} step={5} value={custom[apiKey]}
                onChange={(event) => onCustom({ ...custom, [apiKey]: Number(event.target.value) })}
                aria-valuetext={t(`${applied?.[apiKey] ?? 0} puntos de 100`, `${applied?.[apiKey] ?? 0} out of 100 points`)}
              />
              <output>{applied?.[apiKey] ?? 0}%</output>
            </label>
          ))}
          {!applied && <p className="note bad">{t("Dale importancia al menos a un criterio.", "Give at least one criterion some weight.")}</p>}
        </div>
      )}
    </fieldset>
  );
}
