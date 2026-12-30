/* Finora Analytics — Deep charts for trends, daily spending & payment methods */

(() => {
  const ui = window.FinoraUI;
  const picker = document.getElementById("analyticsPeriodPicker");
  if (!picker) return;

  let year = Number(picker.dataset.year);
  let month = Number(picker.dataset.month);
  let monthsRange = 6;
  let latestData = null;

  let cashflowChart = null;
  let dailyChart = null;
  let paymentChart = null;

  function renderCashflow(series) {
    const canvas = document.getElementById("analyticsCashflowChart");
    if (!canvas || typeof Chart === "undefined") return;
    if (cashflowChart) cashflowChart.destroy();
    const c = ui.chartThemeColors();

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
            label: "Net Cash Flow",
            type: "line",
            data: series.map((s) => s.net),
            borderColor: c.net,
            backgroundColor: c.net,
            borderWidth: 2.5,
            pointRadius: 3.5,
            tension: 0.35,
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
            labels: { color: c.text, usePointStyle: true, boxWidth: 8 },
          },
          tooltip: {
            backgroundColor: c.tooltipBg,
            padding: 12,
            cornerRadius: 10,
            callbacks: {
              label: (ctx) => `${ctx.dataset.label}: ${window.FINORA.currencySymbol}${Number(ctx.raw).toLocaleString(undefined, { minimumFractionDigits: 2 })}`,
            },
          },
        },
        scales: {
          x: { grid: { display: false }, ticks: { color: c.text } },
          y: {
            grid: { color: c.grid },
            border: { display: false },
            ticks: {
              color: c.text,
              callback: (v) => `${window.FINORA.currencySymbol}${Number(v).toLocaleString()}`,
            },
          },
        },
      },
    });
  }

  function renderDaily(series) {
    const canvas = document.getElementById("analyticsDailyChart");
    if (!canvas || typeof Chart === "undefined") return;
    if (dailyChart) dailyChart.destroy();
    const c = ui.chartThemeColors();

    dailyChart = new Chart(canvas, {
      type: "bar",
      data: {
        labels: series.map((d) => d.label),
        datasets: [
          {
            label: "Daily Spend",
            data: series.map((d) => d.amount),
            backgroundColor: c.isDark ? "rgba(96, 165, 250, 0.72)" : "rgba(37, 99, 235, 0.78)",
            borderRadius: 4,
            borderSkipped: false,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: c.tooltipBg,
            cornerRadius: 8,
            callbacks: {
              title: (items) => `Day ${items[0].label}`,
              label: (ctx) => `${window.FINORA.currencySymbol}${Number(ctx.raw).toLocaleString(undefined, { minimumFractionDigits: 2 })}`,
            },
          },
        },
        scales: {
          x: { grid: { display: false }, ticks: { color: c.text, maxRotation: 0, autoSkip: true, maxTicksLimit: 12 } },
          y: {
            grid: { color: c.grid },
            border: { display: false },
            ticks: {
              color: c.text,
              callback: (v) => `${window.FINORA.currencySymbol}${Number(v).toLocaleString()}`,
            },
          },
        },
      },
    });
  }

  function renderPaymentMethods(items) {
    const canvas = document.getElementById("analyticsPaymentChart");
    const legend = document.getElementById("analyticsPaymentLegend");
    if (!canvas || typeof Chart === "undefined") return;
    if (paymentChart) paymentChart.destroy();

    const palette = ["#2563EB", "#10B981", "#F59E0B", "#8B5CF6", "#64748B"];
    const c = ui.chartThemeColors();

    if (!items.length) {
      paymentChart = new Chart(canvas, {
        type: "doughnut",
        data: { labels: ["None"], datasets: [{ data: [1], backgroundColor: [c.isDark ? "#1E293B" : "#E2E8F0"], borderWidth: 0 }] },
        options: { responsive: true, maintainAspectRatio: false, cutout: "70%", plugins: { legend: { display: false }, tooltip: { enabled: false } } },
      });
      legend.innerHTML = `<p class="text-muted" style="font-size:0.82rem; text-align:center;">No expense payments this month.</p>`;
      return;
    }

    paymentChart = new Chart(canvas, {
      type: "doughnut",
      data: {
        labels: items.map((i) => i.label),
        datasets: [{ data: items.map((i) => i.total_amount), backgroundColor: palette.slice(0, items.length), borderWidth: 0 }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "70%",
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: c.tooltipBg,
            callbacks: { label: (ctx) => `${items[ctx.dataIndex].label}: ${items[ctx.dataIndex].formatted_total}` },
          },
        },
      },
    });

    legend.innerHTML = items
      .map(
        (item, idx) => `
        <div class="legend-row">
          <div class="legend-name">
            <span class="legend-swatch" style="background:${palette[idx % palette.length]}"></span>
            <span>${ui.escapeHtml(item.label)}</span>
          </div>
          <span class="tabular font-semibold">${ui.escapeHtml(item.formatted_total)} <span class="text-muted" style="font-weight:400;">(${item.share_pct}%)</span></span>
        </div>`
      )
      .join("");
  }

  function renderBreakdownList(containerId, items, emptyText) {
    const host = document.getElementById(containerId);
    if (!items.length) {
      host.innerHTML = `<p class="text-muted" style="font-size:0.85rem; padding:12px 0;">${emptyText}</p>`;
      return;
    }
    host.innerHTML = items
      .map(
        (item) => `
        <div class="budget-mini-row">
          <div class="budget-mini-head">
            <span class="font-semibold" style="display:flex; align-items:center; gap:8px;">
              <span class="legend-swatch" style="background:${ui.escapeHtml(item.color)}; border-radius:50%;"></span>
              ${ui.escapeHtml(item.name)}
              <span class="text-muted" style="font-weight:400; font-size:0.76rem;">(${item.tx_count})</span>
            </span>
            <span class="tabular font-semibold">${ui.escapeHtml(item.formatted_total)} <span class="text-muted" style="font-weight:400;">${item.share_pct}%</span></span>
          </div>
          <div class="progress-track">
            <div class="progress-fill" style="width:${item.share_pct}%; background:${ui.escapeHtml(item.color)};"></div>
          </div>
        </div>`
      )
      .join("");
  }

  async function loadAnalytics() {
    document.getElementById("analyticsPeriodLabel").textContent = ui.formatPeriodLabel(year, month);
    document.getElementById("analyticsTrendSubtitle").textContent = `${monthsRange}-month historical comparison ending ${ui.formatPeriodLabel(year, month)}`;
    try {
      const data = await ui.apiFetch(`/api/analytics?year=${year}&month=${month}&months=${monthsRange}`);
      latestData = data;
      renderCashflow(data.cashflow);
      renderDaily(data.daily_spending);
      renderPaymentMethods(data.payment_methods);
      renderBreakdownList("analyticsExpenseList", data.expense_breakdown, "No expenses recorded for this month.");
      renderBreakdownList("analyticsIncomeList", data.income_breakdown, "No income recorded for this month.");
    } catch (err) {
      ui.showToast(err.message, "error");
    }
  }

  picker.querySelectorAll("button").forEach((btn) => {
    btn.addEventListener("click", () => {
      const next = ui.shiftPeriod(year, month, Number(btn.dataset.step));
      year = next.year;
      month = next.month;
      loadAnalytics();
    });
  });

  document.querySelectorAll("#rangeSelector button").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#rangeSelector button").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      monthsRange = Number(btn.dataset.months);
      loadAnalytics();
    });
  });

  window.addEventListener("finora:data-changed", loadAnalytics);
  window.addEventListener("finora:themechange", () => {
    if (latestData) {
      renderCashflow(latestData.cashflow);
      renderDaily(latestData.daily_spending);
      renderPaymentMethods(latestData.payment_methods);
    }
  });

  loadAnalytics();
})();
