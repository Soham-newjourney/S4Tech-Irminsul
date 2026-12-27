// Printable invoice for a single order. Visible to the two parties and to admins.
import { api } from "../api.js";
import { commodity, fmtDate, fmtMoney, fmtPerQuintal, fmtQtyBoth } from "../format.js";
import { errorMessage, t } from "../i18n.js";
import { el, errorState, loadingState } from "../ui/dom.js";
import { mountShell } from "../ui/shell.js";

await mountShell({});
const root = document.getElementById("root");
const orderId = new URLSearchParams(location.search).get("order");

function party(label, p) {
  return el(
    "div",
    {},
    el("strong", { text: label }),
    el("p", { text: p?.name ?? "—" }),
    p?.org_name ? el("p", { class: "hint", text: p.org_name }) : null,
    p?.district ? el("p", { class: "hint", text: p.district }) : null,
  );
}

function render(inv) {
  const table = el(
    "table",
    {},
    el("thead", {}, el("tr", {}, ...[t("trust.item"), t("trust.qty"), t("trust.rate"), t("trust.amount")].map((h) => el("th", { text: h })))),
    el(
      "tbody",
      {},
      ...inv.lines.map((l) =>
        el(
          "tr",
          {},
          el("td", { text: `${commodity(l.commodity)}${l.variety ? ` · ${l.variety}` : ""}` }),
          el("td", { text: fmtQtyBoth(l.qty_kg, l.display_unit) }),
          el("td", { text: fmtPerQuintal(l.price_paise_per_quintal) }),
          el("td", { text: fmtMoney(l.total_paise) }),
        ),
      ),
    ),
  );
  root.replaceChildren(
    el(
      "div",
      { class: "row no-print" },
      el("button", { class: "btn btn--primary", type: "button", id: "print-btn", text: t("trust.invoice_print") }),
    ),
    el(
      "article",
      { class: "invoice" },
      el("h1", { text: t("trust.invoice_title") }),
      el("p", { text: `${t("trust.invoice_number")}: ${inv.number}` }),
      el("p", { class: "hint", text: `${t("trust.issued")}: ${fmtDate(inv.issued_on)} · ${t(`status_order.${inv.order_status}`)}` }),
      el("div", { class: "invoice__parties" }, party(t("trust.seller"), inv.seller), party(t("trust.buyer"), inv.buyer)),
      table,
      el("p", { class: "invoice__total", text: `${t("trust.total")}: ${fmtMoney(inv.total_paise)}` }),
      el("p", { class: "hint", text: inv.payment_note }),
    ),
  );
  document.getElementById("print-btn")?.addEventListener("click", () => window.print());
}

async function load() {
  root.replaceChildren(loadingState(t("common.loading")));
  if (!orderId) {
    root.replaceChildren(errorState(t("trust.no_order"), null));
    return;
  }
  try {
    const res = await api(`/orders/${encodeURIComponent(orderId)}/invoice`);
    render(res.data);
  } catch (err) {
    root.replaceChildren(errorState(errorMessage(err), load, t("trust.retry")));
  }
}

load();
