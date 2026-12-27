// Admin: analytics, CSV exports (no names or contact details) and chain anchors.
import { api } from "../api.js";
import { commodity, fmtMoney, fmtQty } from "../format.js";
import { errorMessage, fmtDateTime, t } from "../i18n.js";
import { actionButton, el, emptyState, errorState, loadingState, toast } from "../ui/dom.js";
import { mountShell } from "../ui/shell.js";

await mountShell({ role: "admin" });
const root = document.getElementById("root");

const EXPORTS = ["orders", "batches", "bookings", "ratings"];

function countList(title, counts, keyPrefix) {
  const entries = Object.entries(counts ?? {});
  return el(
    "section",
    { class: "card stack" },
    el("h3", { text: title }),
    entries.length
      ? el("ul", { class: "item-list" }, ...entries.map(([k, n]) => el("li", { text: `${t(`${keyPrefix}.${k}`)}: ${n}` })))
      : el("p", { class: "hint", text: t("trust.none") }),
  );
}

function analyticsView(a) {
  const stat = (label, value) => el("div", { class: "card trust-stat" }, el("b", { text: value }), el("span", { text: label }));
  return el(
    "section",
    { class: "stack" },
    el("h2", { text: t("trust.analytics") }),
    el(
      "div",
      { class: "trust-grid" },
      stat(t("trust.completed_orders"), String(a.completed_orders)),
      stat(t("trust.completed_value"), fmtMoney(a.completed_value_paise)),
      stat(
        t("trust.ratings_avg", { count: a.ratings.count }),
        a.ratings.average === null ? "—" : `${a.ratings.average} / 5`,
      ),
    ),
    el(
      "div",
      { class: "trust-grid" },
      countList(t("trust.orders_by_status"), a.orders_by_status, "status_order"),
      countList(t("trust.batches_by_status"), a.batches_by_status, "status_batch"),
      countList(t("trust.bookings_by_status"), a.bookings_by_status, "status_booking"),
      countList(t("trust.users_by_role"), a.active_users_by_role, "roles"),
    ),
    el(
      "section",
      { class: "card stack" },
      el("h3", { text: t("trust.by_commodity") }),
      a.orders_by_commodity.length
        ? el(
            "table",
            {},
            el("thead", {}, el("tr", {}, ...[t("trust.item"), t("trust.orders"), t("trust.qty"), t("trust.amount")].map((h) => el("th", { text: h })))),
            el(
              "tbody",
              {},
              ...a.orders_by_commodity.map((r) =>
                el("tr", {}, el("td", { text: commodity(r.commodity) }), el("td", { text: String(r.orders) }), el("td", { text: fmtQty(r.kg, "kg") }), el("td", { text: fmtMoney(r.paise) })),
              ),
            ),
          )
        : el("p", { class: "hint", text: t("trust.none") }),
    ),
  );
}

function exportsView() {
  return el(
    "section",
    { class: "card stack" },
    el("h2", { text: t("trust.exports") }),
    el("p", { class: "hint", text: t("trust.exports_note") }),
    el(
      "div",
      { class: "row" },
      ...EXPORTS.map((kind) =>
        el("a", { class: "btn", href: `/api/v1/admin/exports/${kind}.csv`, download: "", text: t(`trust.export_${kind}`) }),
      ),
    ),
  );
}

function anchorRow(a) {
  const verdict = !a.digest_intact
    ? t("trust.anchor_digest_broken")
    : a.valid
      ? t("trust.anchor_valid")
      : t("trust.anchor_broken", { n: a.changed_batches.length + a.missing_batches.length });
  const external = a.external_status === "published" ? t("trust.anchor_published") : t("trust.anchor_local");
  return el(
    "li",
    { class: "card" },
    el("strong", { text: fmtDateTime(a.created_at) }),
    el("p", { text: t("trust.anchor_batches", { n: a.batch_count }) }),
    el("p", { class: a.valid ? "hint" : "alert alert--error", text: verdict }),
    el("p", { class: "hint", text: external }),
  );
}

function anchorsView(rows) {
  const list = rows.length ? el("ul", { class: "item-list" }, ...rows.map(anchorRow)) : emptyState(t("trust.anchor_none"));
  const create = actionButton(
    t("trust.anchor_now"),
    async () => {
      const res = await api("/admin/chain/anchors", { method: "POST" });
      toast(t("trust.anchor_done", { n: res.data.batch_count }), "ok");
      await load();
    },
    { onError: (err) => toast(errorMessage(err), "error") },
  );
  return el(
    "section",
    { class: "card stack" },
    el("h2", { text: t("trust.anchors") }),
    el("p", { class: "hint", text: t("trust.anchors_note") }),
    el("div", { class: "row no-print" }, create),
    list,
  );
}

async function load() {
  root.replaceChildren(loadingState(t("common.loading")));
  try {
    const [analytics, anchors] = await Promise.all([
      api("/admin/analytics"),
      api("/admin/chain/anchors?limit=20"),
    ]);
    root.replaceChildren(
      el("h1", { text: t("trust.reports_title") }),
      analyticsView(analytics.data),
      exportsView(),
      anchorsView(anchors.data),
    );
  } catch (err) {
    root.replaceChildren(errorState(errorMessage(err), load, t("trust.retry")));
  }
}

load();
