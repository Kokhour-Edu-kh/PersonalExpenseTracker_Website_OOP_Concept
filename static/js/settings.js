/* Finora Settings — Preferences, Sample Data & Danger Zone */

(() => {
  const ui = window.FinoraUI;
  const form = document.getElementById("settingsForm");
  if (!form) return;

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      currency: document.getElementById("settingCurrency").value,
      date_format: document.getElementById("settingDateFormat").value,
      theme: document.getElementById("settingTheme").value,
      monthly_budget_alert_pct: Number(document.getElementById("settingAlertPct").value),
    };
    try {
      const res = await ui.apiFetch("/api/settings", {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      ui.setTheme(res.settings.theme);
      window.FINORA.currencySymbol = res.settings.currency_symbol;
      window.FINORA.dateFormat = res.settings.date_format;
      window.FINORA.alertPct = Number(res.settings.monthly_budget_alert_pct);
      ui.showToast("Preferences saved to SQLite.");
    } catch (err) {
      ui.showToast(err.message, "error");
    }
  });

  document.getElementById("settingsLoadSampleBtn")?.addEventListener("click", async () => {
    try {
      const res = await ui.apiFetch("/api/settings/sample-data", { method: "POST" });
      ui.showToast(`Loaded ${res.loaded.transactions} transactions & ${res.loaded.budgets} budgets!`);
    } catch (err) {
      ui.showToast(err.message, "warning");
    }
  });

  document.getElementById("clearTransactionsBtn")?.addEventListener("click", async () => {
    const ok = await ui.confirmAction({
      title: "Clear Entire Ledger",
      message: "This permanently deletes ALL transactions from your local database. Your categories and settings will remain.",
      okLabel: "Clear Everything",
    });
    if (!ok) return;
    try {
      const res = await ui.apiFetch("/api/settings/transactions", { method: "DELETE" });
      ui.showToast(`Deleted ${res.deleted_count} transactions.`);
    } catch (err) {
      ui.showToast(err.message, "error");
    }
  });

  // Keep Settings dropdown synced if user flips theme from sidebar/topbar
  window.addEventListener("finora:themechange", (e) => {
    const themeSel = document.getElementById("settingTheme");
    if (themeSel) themeSel.value = e.detail.theme;
  });
})();
