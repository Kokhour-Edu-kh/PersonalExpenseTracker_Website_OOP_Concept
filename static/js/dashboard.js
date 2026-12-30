/* Finora Dashboard — KPIs, Cashflow Chart, Expense Donut, Recent Tx, Budgets Snapshot */

(() => {
  const ui = window.FinoraUI;
  const picker = document.getElementById("dashboardPeriodPicker");
  if (!picker) return;

  let year = Number(picker.dataset.year);
  let month = Number(picker.dataset.month);
  let cashflowChart = null;
  let categoryChart = null;
  let latestData = null;

  function renderTrendPill(el, value, { invertColor = false } = {}) {
    if (!el) return;
    if (value == null) {
      el.className = "trend-pill neutral";
      el.textContent = "—";
      return;
    }
    const sign = value > 0 ? "+" : "";
    el.textContent = `${sign}${value}%`;
    if (value === 0) {
      el.className = "trend-pill neutral";
    } else if (invertColor) {
      el.className = value > 0 ? "trend-pill down" : "trend-pill up";
    } else {
      el.className = value > 0 ? "trend-pill up" : "trend-pill down";
    }
  }

  function renderCashflowChart(series) {
    const canvas = document.getElementById("dashboardCashflowChart");
    if (!canvas || typeof Chart === "undefined") return;
    const c = ui.chartThemeColors();
    if (cashflowChart) cashflowChart.destroy();

    cashflowChart = new Chart(canvas, {
      type: "bar",
      data: {
        labels: series.map((s) => s.label),
        datasets: [
          {
            label: "Income",
            data: series.map((s) => s.income),
            backgroundColor: c.incomeFill,
            borderRadius: 6,
            borderSkipped: false,
            maxBarThickness: 28,
          },
          {
            label: "Expenses",
            data: series.map((s) => s.expense),
            backgroundColor: c.expenseFill,
            borderRadius: 6,
            borderSkipped: false,
            maxBarThickness: 28,
          },
          {
            label: "Net Savings",
            type: "line",
            data: series.map((s) => s.net),
            borderColor: c.net,
            backgroundColor: c.net,
            borderWidth: 2.5,
            pointRadius: 3.5,
            pointHoverRadius: 5,
            tension: 0.35,
            fill: false,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: {
            position: "top",
            align: "end",
            labels: {
              color: c.text,
              usePointStyle: true,
              boxWidth: 8,
              padding: 16,
              font: { family: "Inter, sans-serif", size: 12, weight: "500" },
            },
          },
          tooltip: {
            backgroundColor: c.tooltipBg,
            titleColor: c.tooltipText,
            bodyColor: c.tooltipText,
            padding: 12,
            cornerRadius: 10,
            callbacks: {
              label: (ctx) => `${ctx.dataset.label}: ${window.FINORA.currencySymbol}${Number(ctx.raw).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`,
            },
          },
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: { color: c.text, font: { size: 11.5 } },
          },
          y: {
            grid: { color: c.grid },
            border: { display: false },
            ticks: {
              color: c.text,
              font: { size: 11.5 },
              callback: (v) => `${window.FINORA.currencySymbol}${Number(v).toLocaleString()}`,
            },
          },
        },
      },
    });
  }

  function renderCategoryDonut(items, totalLabel) {
    document.getElementById("donutCenterTotal").textContent = totalLabel;
    const legend = document.getElementById("dashboardCategoryLegend");
    const canvas = document.getElementById("dashboardCategoryChart");
    if (!canvas || typeof Chart === "undefined") return;
    if (categoryChart) categoryChart.destroy();

    const c = ui.chartThemeColors();
    if (!items || items.length === 0) {
      categoryChart = new Chart(canvas, {
        type: "doughnut",
        data: {
          labels: ["No expenses"],
          datasets: [{ data: [1], backgroundColor: [c.isDark ? "#1E293B" : "#E2E8F0"], borderWidth: 0 }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          cutout: "72%",
          plugins: { legend: { display: false }, tooltip: { enabled: false } },
        },
      });
      legend.innerHTML = `<p class="text-muted" style="font-size:0.82rem; text-align:center;">No expenses recorded for this month yet.</p>`;
      return;
    }

    const top = items.slice(0, 5);
    categoryChart = new Chart(canvas, {
      type: "doughnut",
      data: {
        labels: top.map((i) => i.name),
        datasets: [
          {
            data: top.map((i) => i.total_amount),
            backgroundColor: top.map((i) => i.color),
            borderWidth: 0,
            hoverOffset: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "72%",
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: c.tooltipBg,
            padding: 10,
            cornerRadius: 8,
            callbacks: {
              label: (ctx) => {
                const item = top[ctx.dataIndex];
                return `${item.name}: ${item.formatted_total} (${item.share_pct}%)`;
              },
            },
          },
        },
      },
    });

    legend.innerHTML = top
      .map(
        (item) => `
        <div class="legend-row">
          <div class="legend-name">
            <span class="legend-swatch" style="background:${ui.escapeHtml(item.color)}"></span>
            <span style="overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">${ui.escapeHtml(item.name)}</span>
          </div>
          <span class="tabular font-semibold">${ui.escapeHtml(item.formatted_total)} <span class="text-muted" style="font-weight:400;">(${item.share_pct}%)</span></span>
        </div>`
      )
      .join("");
  }

  function renderRecentTransactions(items) {
    const host = document.getElementById("recentTxContainer");
    if (!items || items.length === 0) {
      host.innerHTML = `
        <div class="empty-state" style="padding:36px 20px;">
          <div class="empty-icon">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M7 10h14l-4-4M17 14H3l4 4"/></svg>
          </div>
          <div class="empty-title">No transactions yet</div>
          <p class="empty-desc">Add your first income or expense entry to start seeing live analytics.</p>
        </div>`;
      return;
    }

    host.innerHTML = `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Description</th>
              <th>Category</th>
              <th class="hide-xs">Date</th>
              <th style="text-align:right;">Amount</th>
            </tr>
          </thead>
          <tbody>
            ${items
              .map(
                (t) => `
                <tr>
                  <td>
                    <div class="tx-title-cell">
                      <div class="cat-dot-badge" style="background:${ui.escapeHtml(t.category_color)}22; color:${ui.escapeHtml(t.category_color)};">
                        ${ui.renderCategoryIconLetter(t.category_name)}
                      </div>
                      <div>
                        <div class="tx-desc">${ui.escapeHtml(t.description)}</div>
                        <div class="tx-notes">${ui.escapeHtml(t.payment_method_label)}</div>
                      </div>
                    </div>
                  </td>
                  <td>
                    <span class="badge badge-neutral">
                      <span class="badge-dot" style="background:${ui.escapeHtml(t.category_color)}"></span>
                      ${ui.escapeHtml(t.category_name)}
                    </span>
                  </td>
                  <td class="hide-xs text-muted tabular">${ui.escapeHtml(ui.formatDateLabel(t.transaction_date))}</td>
                  <td style="text-align:right;" class="tabular font-bold ${t.type === "income" ? "text-income" : "text-expense"}">
                    ${ui.escapeHtml(t.formatted_amount)}
                  </td>
                </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>`;
  }

  function renderBudgetSnapshot(summary) {
    const host = document.getElementById("dashboardBudgetList");
    const sub = document.getElementById("budgetCardSubtitle");
    if (!summary || summary.items.length === 0) {
      sub.textContent = "No monthly limits configured yet";
      host.innerHTML = `
        <div class="empty-state" style="padding:28px 16px;">
          <p class="empty-desc">Set spending limits for categories like Food & Dining or Shopping to track progress automatically.</p>
          <a href="/budgets" class="btn btn-secondary btn-sm">Set First Budget</a>
        </div>`;
      return;
    }

    sub.textContent = `${summary.formatted_total_spent} of ${summary.formatted_total_limit} spent (${summary.overall_pct}%)`;
    host.innerHTML = summary.items
      .slice(0, 5)
      .map(
        (b) => `
        <div class="budget-mini-row">
          <div class="budget-mini-head">
            <span class="font-semibold" style="display:flex; align-items:center; gap:7px;">
              <span class="legend-swatch" style="background:${ui.escapeHtml(b.category_color)}; border-radius:50%;"></span>
              ${ui.escapeHtml(b.category_name)}
            </span>
            <span class="tabular ${b.status === "exceeded" ? "text-expense font-semibold" : "text-muted"}">
              ${ui.escapeHtml(b.formatted_spent)} / ${ui.escapeHtml(b.formatted_limit)}
            </span>
          </div>
          <div class="progress-track">
            <div class="progress-fill ${b.status}" style="width:${b.progress_bar_pct}%"></div>
          </div>
        </div>`
      )
      .join("");
  }

  async function loadDashboard() {
    try {
      const data = await ui.apiFetch(`/api/dashboard?year=${year}&month=${month}`);
      latestData = data;
      const s = data.summary;

      document.getElementById("dashboardPeriodLabel").textContent = s.period_label;
      document.getElementById("kpiTotalBalance").textContent = s.formatted_total_balance;
      document.getElementById("kpiTotalCount").textContent = `${s.total_transaction_count} total entries`;
      document.getElementById("kpiIncome").textContent = s.formatted_income;
      document.getElementById("kpiExpense").textContent = s.formatted_expense;

      const netEl = document.getElementById("kpiNet");
      netEl.textContent = s.formatted_net;
      netEl.className = `kpi-value ${s.net_cents >= 0 ? "text-income" : "text-expense"}`;

      const rateEl = document.getElementById("kpiSavingsRate");
      rateEl.textContent = `${s.savings_rate_pct}% saved`;
      rateEl.className = `trend-pill ${s.savings_rate_pct > 0 ? "up" : s.savings_rate_pct < 0 ? "down" : "neutral"}`;

      renderTrendPill(document.getElementById("kpiIncomeTrend"), s.income_change_pct);
      renderTrendPill(document.getElementById("kpiExpenseTrend"), s.expense_change_pct, { invertColor: true });

      const banner = document.getElementById("welcomeBanner");
      if (banner) banner.style.display = s.total_transaction_count === 0 ? "flex" : "none";

      renderCashflowChart(data.cashflow);
      renderCategoryDonut(data.expense_breakdown, s.formatted_expense);
      renderRecentTransactions(data.recent_transactions);
      renderBudgetSnapshot(data.budget_summary);
    } catch (err) {
      ui.showToast(err.message, "error");
    }
  }

  picker.querySelectorAll("button").forEach((btn) => {
    btn.addEventListener("click", () => {
      const next = ui.shiftPeriod(year, month, Number(btn.dataset.step));
      year = next.year;
      month = next.month;
      loadDashboard();
    });
  });

  document.getElementById("loadSampleBtn")?.addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    btn.disabled = true;
    try {
      const res = await ui.apiFetch("/api/settings/sample-data", { method: "POST" });
      ui.showToast(`Loaded ${res.loaded.transactions} transactions & ${res.loaded.budgets} budgets!`);
      loadDashboard();
    } catch (err) {
      ui.showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  window.addEventListener("finora:data-changed", loadDashboard);
  window.addEventListener("finora:themechange", () => {
    if (latestData) {
      renderCashflowChart(latestData.cashflow);
      renderCategoryDonut(latestData.expense_breakdown, latestData.summary.formatted_expense);
    }
  });

  loadDashboard();
})();
