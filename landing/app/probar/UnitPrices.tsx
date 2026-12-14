import { numberLocale, translator, type Locale } from "../../lib/i18n";
import { localizeResult } from "./resultCopy";

type Offer = {
  quoted: number;
  with_iva: number;
  currency?: string;
  quantity?: number | null;
  description?: string;
};

export type UnitPriceMatrix = {
  suppliers: { name: string; iva_included: boolean | null }[];
  items: { description: string; quantity: number | null; offers: (Offer | null)[] }[];
};

// Pesos read like the rest of the page ($5.200); other currencies keep their code.
function price(amount: number, currency: string, locale: Locale) {
  if (currency !== "ARS") {
    return new Intl.NumberFormat(numberLocale(locale), { style: "currency", currency, currencyDisplay: "code" }).format(amount);
  }
  const decimals = Number.isInteger(amount) ? 0 : 2;
  const prefix = locale === "en" ? "ARS " : "$";
  return prefix + amount.toLocaleString(numberLocale(locale), {
    minimumFractionDigits: decimals, maximumFractionDigits: 2,
  });
}

function vatLabel(included: boolean | null, locale: Locale) {
  const t = translator(locale);
  if (included === null) return t("IVA sin aclarar", "VAT not specified");
  return included ? t("IVA incluido", "VAT included") : t("Sin IVA", "Excl. VAT");
}

export function UnitPrices({ matrix, currency, locale, demo }: { matrix: UnitPriceMatrix; currency: string; locale: Locale; demo: boolean }) {
  const t = translator(locale);
  if (!matrix.items.length) return null;

  return (
    <>
      <h3>{t("Precios unitarios por ítem", "Unit prices by item")}</h3>
      <p className="hint">{t("Se resalta el menor precio con IVA de cada artículo.", "The lowest price including VAT is highlighted for each item.")}</p>
      <div className="scroll unit-prices" role="region" aria-label={t("Precios unitarios por ítem", "Unit prices by item")} tabIndex={0}>
        <table className="rank">
          <thead>
            <tr>
              <th scope="col">{t("Artículo", "Item")}</th>
              <th scope="col" className="num">{t("Cantidad", "Quantity")}</th>
              {matrix.suppliers.map((supplier, index) => (
                <th scope="col" className="num" key={index}>
                  {supplier.name}<small>{vatLabel(supplier.iva_included, locale)}</small>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {matrix.items.map((item, index) => {
              const lowest = Math.min(...item.offers.flatMap((offer) => offer ? [offer.with_iva] : []));
              return (
                <tr key={index}>
                  <td>{demo ? localizeResult(item.description, locale) : item.description}</td>
                  <td className="num">{item.quantity ?? "—"}</td>
                  {item.offers.map((offer, column) => {
                    if (!offer) return <td className="num" key={column}>—</td>;
                    const quotedCurrency = offer.currency ?? currency;
                    return (
                      <td
                        key={column}
                        className={offer.with_iva === lowest ? "num lowest" : "num"}
                        title={offer.description}
                      >
                        {price(offer.quoted, quotedCurrency, locale)}
                        {(quotedCurrency !== currency || offer.quoted !== offer.with_iva) && (
                          <small>{price(offer.with_iva, currency, locale)} {t("con IVA", "incl. VAT")}</small>
                        )}
                        {item.quantity === null && offer.quantity != null && (
                          <small>{t("Cant.", "Qty.")} {offer.quantity}</small>
                        )}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
