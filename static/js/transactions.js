/* Finora Transactions — Live search, filtering, CRUD table, and CSV export */

(() => {
  const ui = window.FinoraUI;
  const host = document.getElementById("txTableContainer");
  if (!host) return;

  const searchEl = document.getElementById("filterSearch");
  const typeEl = document.getElementById("filterType");
  const catEl = document.getElementById("filterCategory");
  const paymentEl = document.getElementById("filterPayment");
  const startEl = document.getElementById("filterStartDate");
  const endEl = document.getElementById("filterEndDate");
  const sortEl = document.getElementById("filterSort");
  const exportBtn = document.getElementById("exportCsvBtn");

  let cachedTransactions = [];
  let debounceTimer = null;

  function buildParams() {
    const params = new URLSearchParams();
    if (searchEl.value.trim()) params.set("search", searchEl.value.trim());
    if (typeEl.value) params.set("type", typeEl.value);
    if (catEl.value) params.set("category_id", catEl.value);
    if (paymentEl.value) params.set("payment_method", paymentEl.value);
    if (startEl.value) params.set("start_date", startEl.value);
    if (endEl.value) params.set("end_date", endEl.value);
    if (sortEl.value) params.set("sort", sortEl.value);
    return params;
  }

  function renderTable(items) {
    if (!items.length) {
      host.innerHTML = `
        <div class="empty-state">
          <div class="empty-icon">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><path d="M21 21l-4.35-4.35"/></svg>
          </div>
          <div class="empty-title">No matching transactions</div>
          <p class="empty-desc">Try adjusting your search or filter criteria, or add a new transaction.</p>
          <div class="empty-actions">
            <button type="button" class="btn btn-primary btn-sm" id="emptyAddTxBtn">Add Transaction</button>
          </div>
        </div>`;
      document.getElementById("emptyAddTxBtn")?.addEventListener("click", () => ui.openTransactionModal());
      return;
    }

    host.innerHTML = `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Description</th>
              <th>Category</th>
              <th class="hide-xs">Method</th>
              <th>Date</th>
              <th style="text-align:right;">Amount</th>
              <th style="text-align:right;">Actions</th>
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
                        ${t.notes ? `<div class="tx-notes">${ui.escapeHtml(t.notes)}</div>` : ""}
                      </div>
                    </div>
                  </td>
                  <td>
                    <span class="badge badge-neutral">
                      <span class="badge-dot" style="background:${ui.escapeHtml(t.category_color)}"></span>
                      ${ui.escapeHtml(t.category_name)}
                    </span>
                  </td>
                  <td class="hide-xs text-muted">${ui.escapeHtml(t.payment_method_label)}</td>
                  <td class="tabular text-muted">${ui.escapeHtml(ui.formatDateLabel(t.transaction_date))}</td>
                  <td style="text-align:right;" class="tabular font-bold ${t.type === "income" ? "text-income" : "text-expense"}">
                    ${ui.escapeHtml(t.formatted_amount)}
                  </td>
                  <td>
                    <div class="row-actions">
                      <button type="button" class="btn btn-ghost btn-icon" data-edit-tx="${t.id}" title="Edit" aria-label="Edit transaction">
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 1 1 3 3L7 19l-4 1 1-4Z"/></svg>
                      </button>
                      <button type="button" class="btn btn-ghost btn-icon text-expense" data-delete-tx="${t.id}" title="Delete" aria-label="Delete transaction">
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6M14 11v6"/></svg>
                      </button>
                    </div>
                  </td>
                </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>`;

    host.querySelectorAll("[data-edit-tx]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const tx = cachedTransactions.find((item) => item.id === Number(btn.dataset.editTx));
        if (tx) ui.openTransactionModal(tx);
      });
    });

    host.querySelectorAll("[data-delete-tx]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = Number(btn.dataset.deleteTx);
        const tx = cachedTransactions.find((item) => item.id === id);
        const confirmed = await ui.confirmAction({
          title: "Delete Transaction",
          message: `Remove "${tx ? tx.description : "this transaction"}"? This action cannot be undone.`,
          okLabel: "Delete",
        });
        if (!confirmed) return;
        try {
          await ui.apiFetch(`/api/transactions/${id}`, { method: "DELETE" });
          ui.showToast("Transaction deleted.");
          loadTransactions();
        } catch (err) {
          ui.showToast(err.message, "error");
        }
      });
    });
  }

  async function loadTransactions() {
    const params = buildParams();
    exportBtn.href = `/api/transactions/export${params.toString() ? "?" + params.toString() : ""}`;
    try {
      const data = await ui.apiFetch(`/api/transactions?${params.toString()}`);
      cachedTransactions = data.transactions || [];
      document.getElementById("txCountLabel").textContent = `${data.count} ${data.count === 1 ? "record" : "records"} found`;
      document.getElementById("txTotalIncome").textContent = data.totals.formatted_income;
      document.getElementById("txTotalExpense").textContent = data.totals.formatted_expense;
      const netEl = document.getElementById("txTotalNet");
      netEl.textContent = data.totals.formatted_net;
      netEl.className = `font-bold tabular ${data.totals.net_cents >= 0 ? "text-income" : "text-expense"}`;
      renderTable(cachedTransactions);
    } catch (err) {
      ui.showToast(err.message, "error");
    }
  }

  searchEl.addEventListener("input", () => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(loadTransactions, 200);
  });

  [typeEl, catEl, paymentEl, startEl, endEl, sortEl].forEach((el) => {
    el.addEventListener("change", loadTransactions);
  });

  document.getElementById("resetFiltersBtn").addEventListener("click", () => {
    searchEl.value = "";
    typeEl.value = "";
    catEl.value = "";
    paymentEl.value = "";
    startEl.value = "";
    endEl.value = "";
    sortEl.value = "date_desc";
    loadTransactions();
  });

  window.addEventListener("finora:data-changed", loadTransactions);
  loadTransactions();
})();
