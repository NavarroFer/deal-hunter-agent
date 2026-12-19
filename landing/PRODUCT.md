# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Next.js, deployed on Vercel (user's choice). The landing lives in `landing/`; the agent it sells lives in `fetch-agent/`.

## Users

Small businesses and shops in Argentina. Whoever buys supplies compares quotes by hand today and has no purchasing department.

## Product Purpose

Deal Hunter Agent takes 2 to 5 supplier quotes for one purchase, compares them on equal terms, picks the best one, writes the purchase order and emails it after the buyer confirms. The landing succeeds when a visitor tries the product on `/probar`.

## Positioning

It does not stop at a ranking: it sends the order, and returns the email provider's send ID as proof. Comparison is on equal terms (one currency, VAT included) and the score is a fixed, explainable formula.

## Operating Context

The buyer pastes or attaches quotes in a chat, reads the ranking, and answers "confirmo" or "cancelar". If the quotes are not all in the first message, the chat asks one question at a time and compares when it has at least two. Quotes arrive as free text, `Proveedor: ...` fields, markdown tables, CSV, Excel, PDF, PNG or https links. The agent replies in Spanish (rioplatense).

## Capabilities and Constraints

Confirmed in `fetch-agent/` code:

- 2 to 5 quotes per comparison.
- Currencies converted to one base (rate stated in the message, or open.er-api.com); VAT included, 21% when a quote gives no rate.
- Score: price 50, delivery 25, payment terms 15, completeness 10. Expired or short-quantity quotes cannot win.
- Missing data and risks are listed per supplier.
- The order is only sent after explicit confirmation; a pending order expires after 30 minutes.
- Recipients are restricted to an allowlist or a test inbox set by whoever runs the agent. The public agent does not email arbitrary suppliers.
- Limit of 3 sends per user per hour and 20 per day.

The agent's public ASI:One chat is `agentUrl` in `lib/data.ts` (default `https://asi1.ai/ai/deal-hunter-mdp`). The Agentverse profile remains `agentProfileUrl`.

## Brand Commitments

Name: Deal Hunter Agent. Voice: Spanish, voseo. No logo exists.

## Evidence on Hand

- A worked example: 200 reams of A4, three quotes, in `fetch-agent/examples/`. Supplier names and emails are fictitious (`.example`).
- The public repo: https://github.com/NavarroFer/deal-hunter-agent
- No customers, testimonials, usage numbers, time savings or pricing. Do not invent any.

## Product Principles

1. Show the comparison happening; do not describe it.
2. The buyer decides. Nothing is sent without confirmation.
3. Say what is missing in a quote instead of guessing it.
4. Every figure on screen comes from the agent's real calculation.
