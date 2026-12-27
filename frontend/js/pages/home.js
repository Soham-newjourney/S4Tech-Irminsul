import { t } from "../i18n.js";
import { el } from "../ui/dom.js";
import { icon } from "../ui/nature.js";
import { mountShell, roleTools } from "../ui/shell.js";

const role = document.body.dataset.role;
const me = await mountShell({ role });

const toolIcons = {
  "nav.farms": "sprout",
  "nav.batches": "link",
  "nav.sell": "harvest",
  "nav.storage": "snow",
  "nav.screen": "shield",
  "nav.weather": "wave",
  "nav.prices": "store",
  "nav.market": "store",
  "nav.deals": "link",
  "nav.facilities": "store",
  "nav.bookings": "check",
  "nav.freshtrack": "therm",
  "nav.emergencies": "wave",
};

function render() {
  document.getElementById("welcome").textContent = t("home.welcome", { name: me.name });
  const rows = [
    ["home.email", me.email],
    ["home.role", t(`roles.${me.role}`)],
  ];
  if (me.org) rows.push(["home.org", me.org.name]);
  document.getElementById("account").replaceChildren(
    ...rows.flatMap(([key, value]) => [el("dt", { text: t(key) }), el("dd", { text: value })]),
  );
}

if (me.status === "active") {
  const initials = me.name.trim().split(/\s+/u).slice(0, 2)
    .map((part) => Array.from(part)[0]).join("").toLocaleUpperCase();
  document.getElementById("profile-avatar").textContent = initials || "I";
  document.getElementById("profile-status").append(el("span", {
    class: "badge",
    dataset: { status: me.status, i18n: `status.${me.status}` },
    text: t(`status.${me.status}`),
  }));
  document.getElementById("workspace-links").replaceChildren(...roleTools(role).map(({ href, key }) =>
    el("a", { class: "workspace-card", href },
      icon(toolIcons[key] ?? "link", "i workspace-card__icon"),
      el("span", { "data-i18n": key, text: t(key) }),
      icon("arrow-ur", "i workspace-card__arrow"),
    ),
  ));
  render();
  document.documentElement.addEventListener("langchange", render);
}
