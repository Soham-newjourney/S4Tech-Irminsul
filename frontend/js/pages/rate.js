// Farmer or distributor: rate the other party once an order is closed. Ratings are final.
import { api } from "../api.js";
import { commodity, fmtMoney, fmtQtyBoth } from "../format.js";
import { errorMessage, t } from "../i18n.js";
import { el, errorState, loadingState, toast } from "../ui/dom.js";
import { mountShell } from "../ui/shell.js";

await mountShell({});
const root = document.getElementById("root");
const orderId = new URLSearchParams(location.search).get("order");

function partyLine(label, party) {
  return el("p", { class: "hint" }, `${label}: `, party ? `${party.name}${party.org_name ? ` (${party.org_name})` : ""}` : "—");
}

function summary(order) {
  return el(
    "section",
    { class: "card stack" },
    el("h2", { text: `${commodity(order.commodity)}${order.variety ? ` · ${order.variety}` : ""}` }),
    el("p", { text: fmtQtyBoth(order.qty_kg, order.display_unit) }),
    el("p", { text: `${t("trust.total")}: ${fmtMoney(order.total_paise)}` }),
    partyLine(t("trust.seller"), order.farmer),
    partyLine(t("trust.buyer"), order.distributor),
    el("a", { class: "btn btn--ghost", href: `/invoice.html?order=${encodeURIComponent(order.id)}`, text: t("trust.view_invoice") }),
  );
}

function ratingForm(order, onDone) {
  const form = el("form", { class: "card stack" });
  const group = el("fieldset", { class: "trust-stars" }, el("legend", { text: t("trust.score") }));
  for (let n = 1; n <= 5; n += 1) {
    group.append(el("label", {}, el("input", { type: "radio", name: "score", value: String(n), required: true }), ` ${n}`));
  }
  const comment = el("textarea", { class: "input", name: "comment", maxlength: "300", rows: "3" });
  const submit = el("button", { class: "btn btn--primary", type: "submit", text: t("trust.submit") });
  form.append(
    el("h2", { text: t("trust.rate_title") }),
    el("p", { class: "hint", text: t("trust.rate_intro") }),
    group,
    el("label", {}, el("span", { text: t("trust.comment") }), comment),
    submit,
  );
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const score = form.elements.score?.value;
    if (!score) return;
    submit.disabled = true;
    try {
      await api(`/orders/${encodeURIComponent(order.id)}/rating`, {
        method: "POST",
        body: { score: Number(score), comment: comment.value.trim() || null },
      });
      toast(t("trust.done"), "ok");
      onDone();
    } catch (err) {
      toast(errorMessage(err), "error");
      submit.disabled = false;
    }
  });
  return form;
}

function render(order, state, reload) {
  const parts = [summary(order)];
  if (order.status !== "closed") {
    parts.push(el("div", { class: "alert alert--info", text: t("trust.not_closed") }));
  } else if (state.mine) {
    parts.push(
      el(
        "div",
        { class: "alert alert--ok" },
        el("strong", { text: t("trust.your_rating", { score: state.mine.score }) }),
        state.mine.comment ? el("p", { text: state.mine.comment }) : null,
      ),
    );
  } else {
    parts.push(ratingForm(order, reload));
  }
  if (state.counterparty_rated) {
    parts.push(el("p", { class: "hint", text: t("trust.counterparty_rated") }));
  }
  root.replaceChildren(...parts);
}

async function load() {
  root.replaceChildren(loadingState(t("common.loading")));
  if (!orderId) {
    root.replaceChildren(errorState(t("trust.no_order"), null));
    return;
  }
  try {
    const id = encodeURIComponent(orderId);
    const [order, state] = await Promise.all([api(`/orders/${id}`), api(`/orders/${id}/rating`)]);
    render(order.data, state.data, load);
  } catch (err) {
    root.replaceChildren(errorState(errorMessage(err), load, t("trust.retry")));
  }
}

load();
