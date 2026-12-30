/* Finora Budgets — Monthly spending limits & utilization cards */

(() => {
  const ui = window.FinoraUI;
  const picker = document.getElementById("budgetPeriodPicker");
  if (!picker) return;

  let year = Number(picker.dataset.year);
  let month = Number(picker.dataset.month);
  let latestBudgets = [];

  function openBudgetModal(budget = null) {
    const catSelect = document.getElementById("budgetCategory");
    const limitInput = document.getElementById("budgetLimit");
    if (budget) {
      document.getElementById("budgetModalTitle").textContent = `Edit ${budget.category_name} Budget`;
      catSelect.value = String(budget.category_id);
      limitInput.value = (budget.limit_cents / 100).toFixed(2);
    } else {
      document.getElementById("budgetModalTitle").textContent = "Set Monthly Budget";
      limitInput.value = "";
    }
    ui.openModal("budgetModal");
    setTimeout(() => limitInput.focus(), 80);
  }

  function renderCards(items) {
    const grid = document.getElementById("budgetCardsGrid");
    if (!items.length) {
      grid.innerHTML = `
        <div class="card empty-state" style="grid-column: 1 / -1;">
          <div class="empty-icon">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 3"/></svg>
          </div>
          <div class="empty-title">No budgets set for ${ui.escapeHtml(ui.formatPeriodLabel(year, month))}</div>
          <p class="empty-desc">Create category limits to track spending progress automatically and get alerted before overspending.</p>
          <div class="empty-actions">
            <button type="button" class="btn btn-primary btn-sm" id="emptyBudgetBtn">Set First Budget</button>
          </div>
        </div>`;
      document.getElementById("emptyBudgetBtn")?.addEventListener("click", () => openBudgetModal());
      return;
    }

    const statusBadge = (status) => {
      if (status === "exceeded") return `<span class="badge badge-expense">Exceeded</span>`;
      if (status === "warning") return `<span class="badge badge-warning">Near Limit</span>`;
      return `<span class="badge badge-income">On Track</span>`;
    };

    grid.innerHTML = items
      .map(
        (b) => `
        <article class="budget-card-item">
          <div style="display:flex; align-items:center; justify-content:space-between; gap:10px;">
            <div style="display:flex; align-items:center; gap:11px; min-width:0;">
              <div class="cat-dot-badge" style="background:${ui.escapeHtml(b.category_color)}22; color:${ui.escapeHtml(b.category_color)};">
                ${ui.renderCategoryIconLetter(b.category_name)}
              </div>
              <div style="min-width:0;">
                <div class="font-bold" style="white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${ui.escapeHtml(b.category_name)}</div>
                <div class="text-muted" style="font-size:0.78rem;">${ui.escapeHtml(b.period_label)}</div>
              </div>
            </div>
            ${statusBadge(b.status)}
          </div>

          <div>
            <div style="display:flex; justify-content:space-between; font-size:0.86rem; margin-bottom:7px;">
              <span class="tabular font-bold">${ui.escapeHtml(b.formatted_spent)} <span class="text-muted" style="font-weight:400;">of ${ui.escapeHtml(b.formatted_limit)}</span></span>
              <span class="tabular font-semibold ${b.status === "exceeded" ? "text-expense" : b.status === "warning" ? "text-warning" : "text-income"}">${b.utilization_pct}%</span>
            </div>
            <div class="progress-track" style="height:10px;">
              <div class="progress-fill ${b.status}" style="width:${b.progress_bar_pct}%"></div>
            </div>
          </div>

          <div style="display:flex; align-items:center; justify-content:space-between; padding-top:4px;">
            <span class="text-muted tabular" style="font-size:0.82rem;">
              ${b.remaining_cents >= 0
                ? `<strong class="text-income">${ui.escapeHtml(b.formatted_remaining)}</strong> left`
                : `<strong class="text-expense">${ui.escapeHtml(b.formatted_remaining.replace("-", ""))}</strong> over budget`}
            </span>
            <div class="row-actions">
              <button type="button" class="btn btn-ghost btn-sm" data-edit-budget="${b.id}">Edit</button>
              <button type="button" class="btn btn-ghost btn-sm text-expense" data-delete-budget="${b.id}">Delete</button>
            </div>
          </div>
        </article>`
      )
      .join("");

    grid.querySelectorAll("[data-edit-budget]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const b = latestBudgets.find((item) => item.id === Number(btn.dataset.editBudget));
        if (b) openBudgetModal(b);
      });
    });

    grid.querySelectorAll("[data-delete-budget]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = Number(btn.dataset.deleteBudget);
        const b = latestBudgets.find((item) => item.id === id);
        const ok = await ui.confirmAction({
          title: "Delete Budget",
          message: `Remove the monthly budget for "${b ? b.category_name : "this category"}"? Your transactions will stay untouched.`,
          okLabel: "Delete",
        });
        if (!ok) return;
        try {
          await ui.apiFetch(`/api/budgets/${id}`, { method: "DELETE" });
          ui.showToast("Budget deleted.");
          loadBudgets();
        } catch (err) {
          ui.showToast(err.message, "error");
        }
      });
    });
  }

  async function loadBudgets() {
    document.getElementById("budgetPeriodLabel").textContent = ui.formatPeriodLabel(year, month);
    try {
      const data = await ui.apiFetch(`/api/budgets?year=${year}&month=${month}`);
      const s = data.summary;
      latestBudgets = s.items || [];

      document.getElementById("bTotalLimit").textContent = s.formatted_total_limit;
      document.getElementById("bCountLabel").textContent = `${s.count} ${s.count === 1 ? "category limit" : "category limits"}`;
      document.getElementById("bTotalSpent").textContent = s.formatted_total_spent;
      document.getElementById("bOverallPct").textContent = `${s.overall_pct}% used`;
      document.getElementById("bOverallPct").className = `trend-pill ${s.overall_pct > 100 ? "down" : s.overall_pct >= window.FINORA.alertPct ? "neutral" : "up"}`;

      const remEl = document.getElementById("bRemaining");
      remEl.textContent = s.formatted_remaining;
      remEl.className = `kpi-value ${s.remaining_cents >= 0 ? "text-income" : "text-expense"}`;

      const alertTotal = s.warning_count + s.exceeded_count;
      document.getElementById("bAlertsCount").textContent = String(alertTotal);
      document.getElementById("bAlertsDetail").textContent =
        alertTotal === 0
          ? "All budgets healthy"
          : `${s.exceeded_count} exceeded, ${s.warning_count} near limit`;

      renderCards(latestBudgets);
    } catch (err) {
      ui.showToast(err.message, "error");
    }
  }

  picker.querySelectorAll("button").forEach((btn) => {
    btn.addEventListener("click", () => {
      const next = ui.shiftPeriod(year, month, Number(btn.dataset.step));
      year = next.year;
      month = next.month;
      loadBudgets();
    });
  });

  document.getElementById("openBudgetModalBtn").addEventListener("click", () => openBudgetModal());

  document.getElementById("budgetForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await ui.apiFetch("/api/budgets", {
        method: "POST",
        body: JSON.stringify({
          category_id: Number(document.getElementById("budgetCategory").value),
          year,
          month,
          limit_amount: document.getElementById("budgetLimit").value,
        }),
      });
      ui.closeModal("budgetModal");
      ui.showToast("Budget saved.");
      loadBudgets();
    } catch (err) {
      ui.showToast(err.message, "error");
    }
  });

  window.addEventListener("finora:data-changed", loadBudgets);
  loadBudgets();
})();
