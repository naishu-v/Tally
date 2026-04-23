const THEME_KEY = "finance-tracker-theme";
const RADIUS_KEY = "finance-tracker-radius";
const DENSITY_KEY = "finance-tracker-density";

const themeSelect = document.querySelector("#theme-select");
const radiusRange = document.querySelector("#radius-range");
const densitySelect = document.querySelector("#density-select");
const themeToggle = document.querySelector("#theme-toggle");
const themeDrawer = document.querySelector("#theme-drawer");
const themeClose = document.querySelector("#theme-close");
const budgetToggle = document.querySelector("#budget-toggle");
const budgetFormPanel = document.querySelector("#budget-form-panel");

function applyThemeSettings() {
  const theme = localStorage.getItem(THEME_KEY) || "aurora";
  const radius = localStorage.getItem(RADIUS_KEY) || "24";
  const density = localStorage.getItem(DENSITY_KEY) || "comfortable";
  document.body.dataset.theme = theme;
  document.body.dataset.density = density;
  document.documentElement.style.setProperty("--radius", `${radius}px`);
  if (themeSelect) themeSelect.value = theme;
  if (radiusRange) radiusRange.value = radius;
  if (densitySelect) densitySelect.value = density;
}

function setDrawerOpen(isOpen) {
  if (!themeDrawer || !themeToggle) return;
  themeDrawer.hidden = !isOpen;
  themeToggle.setAttribute("aria-expanded", String(isOpen));
}

function setBudgetPanelOpen(isOpen) {
  if (!budgetFormPanel || !budgetToggle) return;
  budgetFormPanel.hidden = !isOpen;
  budgetToggle.setAttribute("aria-expanded", String(isOpen));
}

themeSelect?.addEventListener("change", (event) => {
  localStorage.setItem(THEME_KEY, event.target.value);
  applyThemeSettings();
});
radiusRange?.addEventListener("input", (event) => {
  localStorage.setItem(RADIUS_KEY, event.target.value);
  applyThemeSettings();
});
densitySelect?.addEventListener("change", (event) => {
  localStorage.setItem(DENSITY_KEY, event.target.value);
  applyThemeSettings();
});
themeToggle?.addEventListener("click", () => setDrawerOpen(themeDrawer?.hidden ?? true));
themeClose?.addEventListener("click", () => setDrawerOpen(false));
budgetToggle?.addEventListener("click", () => setBudgetPanelOpen(budgetFormPanel?.hidden ?? true));
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    setDrawerOpen(false);
    setBudgetPanelOpen(false);
  }
});
applyThemeSettings();
setDrawerOpen(false);
if (budgetFormPanel && budgetToggle) {
  const expanded = budgetToggle.getAttribute("aria-expanded") === "true";
  setBudgetPanelOpen(expanded);
}
