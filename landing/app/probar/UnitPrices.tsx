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
function price(amount: number, currency: string) {
  if (currency !== "ARS") {
    return new Intl.NumberFormat("es-AR", { style: "currency", currency, currencyDisplay: "code" }).format(amount);
  }
  const decimals = Number.isInteger(amount) ? 0 : 2;
  return `$${amount.toLocaleString("es-AR", { minimumFractionDigits: decimals, maximumFractionDigits: 2 })}`;
}

function vatLabel(included: boolean | null) {
  if (included === null) return "IVA sin aclarar";
  return included ? "IVA incluido" : "Sin IVA";
}

export function UnitPrices({ matrix, currency }: { matrix: UnitPriceMatrix; currency: string }) {
  if (!matrix.items.length) return null;

  return (
    <>
      <h3>Precios unitarios por ítem</h3>
      <p className="hint">Se resalta el menor precio con IVA de cada artículo.</p>
      <div className="scroll unit-prices" role="region" aria-label="Precios unitarios por ítem" tabIndex={0}>
        <table className="rank">
          <thead>
            <tr>
              <th scope="col">Artículo</th>
              <th scope="col" className="num">Cantidad</th>
              {matrix.suppliers.map((supplier, index) => (
                <th scope="col" className="num" key={index}>
                  {supplier.name}<small>{vatLabel(supplier.iva_included)}</small>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {matrix.items.map((item, index) => {
              const lowest = Math.min(...item.offers.flatMap((offer) => offer ? [offer.with_iva] : []));
              return (
                <tr key={index}>
                  <td>{item.description}</td>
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
                        {price(offer.quoted, quotedCurrency)}
                        {(quotedCurrency !== currency || offer.quoted !== offer.with_iva) && (
                          <small>{price(offer.with_iva, currency)} con IVA</small>
                        )}
                        {item.quantity === null && offer.quantity != null && (
                          <small>Cant. {offer.quantity}</small>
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
