/* Finora Categories — CRUD cards with curated fintech color swatches */

(() => {
  const ui = window.FinoraUI;
  const expenseGrid = document.getElementById("expenseCategoriesGrid");
  if (!expenseGrid) return;

  const SWATCHES = [
    "#10B981", "#059669", "#0EA5E9", "#2563EB", "#6366F1",
    "#8B5CF6", "#EC4899", "#F43F5E", "#F97316", "#EAB308",
    "#14B8A6", "#64748B",
  ];

  let allCategories = [];

  function renderSwatches(selected) {
    const host = document.getElementById("catColorSwatches");
    document.getElementById("catColor").value = selected;
    host.innerHTML = SWATCHES.map(
      (hex) => `<button type="button" class="swatch-btn ${hex.toUpperCase() === selected.toUpperCase() ? "active" : ""}" style="background:${hex}" data-color="${hex}" aria-label="Color ${hex}"></button>`
    ).join("");
    host.querySelectorAll(".swatch-btn").forEach((btn) => {
      btn.addEventListener("click", () => renderSwatches(btn.dataset.color));
    });
  }

  function openCategoryModal(cat = null) {
    document.getElementById("categoryForm").reset();
    if (cat) {
      document.getElementById("categoryModalTitle").textContent = "Edit Category";
      document.getElementById("catId").value = cat.id;
      document.getElementById("catName").value = cat.name;
      document.getElementById("catType").value = cat.type;
      document.getElementById("catTypeField").style.display = "none";
      renderSwatches(cat.color);
    } else {
      document.getElementById("categoryModalTitle").textContent = "New Category";
      document.getElementById("catId").value = "";
      document.getElementById("catType").value = "expense";
      document.getElementById("catTypeField").style.display = "flex";
      renderSwatches("#10B981");
    }
    ui.openModal("categoryModal");
    setTimeout(() => document.getElementById("catName").focus(), 80);
  }

  function cardMarkup(cat) {
    return `
      <div class="category-card">
        <div style="display:flex; align-items:center; gap:12px; min-width:0;">
          <div class="cat-dot-badge" style="background:${ui.escapeHtml(cat.color)}22; color:${ui.escapeHtml(cat.color)};">
            ${ui.renderCategoryIconLetter(cat.name)}
          </div>
          <div style="min-width:0;">
            <div class="font-semibold" style="white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${ui.escapeHtml(cat.name)}</div>
            <div class="text-muted tabular" style="font-size:0.78rem;">
              ${cat.transaction_count} tx · ${ui.escapeHtml(cat.formatted_total)}
            </div>
          </div>
        </div>
        <div class="row-actions">
          <button type="button" class="btn btn-ghost btn-icon" data-edit-cat="${cat.id}" title="Edit">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 1 1 3 3L7 19l-4 1 1-4Z"/></svg>
          </button>
          <button type="button" class="btn btn-ghost btn-icon text-expense" data-delete-cat="${cat.id}" title="Delete">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/></svg>
          </button>
        </div>
      </div>`;
  }

  function bindCardActions(container) {
    container.querySelectorAll("[data-edit-cat]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const cat = allCategories.find((c) => c.id === Number(btn.dataset.editCat));
        if (cat) openCategoryModal(cat);
      });
    });

    container.querySelectorAll("[data-delete-cat]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = Number(btn.dataset.deleteCat);
        const cat = allCategories.find((c) => c.id === id);
        const ok = await ui.confirmAction({
          title: "Delete Category",
          message: `Delete "${cat ? cat.name : "this category"}"? Categories currently used by transactions cannot be removed.`,
          okLabel: "Delete",
        });
        if (!ok) return;
        try {
          await ui.apiFetch(`/api/categories/${id}`, { method: "DELETE" });
          ui.showToast("Category deleted.");
          loadCategories();
        } catch (err) {
          ui.showToast(err.message, "error");
        }
      });
    });
  }

  async function loadCategories() {
    try {
      const data = await ui.apiFetch("/api/categories?with_counts=1");
      allCategories = data.categories || [];
      window.FINORA.categories = allCategories;

      const expenses = allCategories.filter((c) => c.type === "expense");
      const incomes = allCategories.filter((c) => c.type === "income");

      document.getElementById("expenseCatCount").textContent = `${expenses.length} categories`;
      document.getElementById("incomeCatCount").textContent = `${incomes.length} categories`;

      expenseGrid.innerHTML = expenses.map(cardMarkup).join("");
      const incomeGrid = document.getElementById("incomeCategoriesGrid");
      incomeGrid.innerHTML = incomes.map(cardMarkup).join("");

      bindCardActions(expenseGrid);
      bindCardActions(incomeGrid);
    } catch (err) {
      ui.showToast(err.message, "error");
    }
  }

  document.getElementById("openCategoryModalBtn").addEventListener("click", () => openCategoryModal());

  document.getElementById("categoryForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = document.getElementById("catId").value;
    const payload = {
      name: document.getElementById("catName").value,
      type: document.getElementById("catType").value,
      color: document.getElementById("catColor").value,
    };
    try {
      if (id) {
        await ui.apiFetch(`/api/categories/${id}`, {
          method: "PUT",
          body: JSON.stringify(payload),
        });
        ui.showToast("Category updated.");
      } else {
        await ui.apiFetch("/api/categories", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        ui.showToast("Category created.");
      }
      ui.closeModal("categoryModal");
      loadCategories();
    } catch (err) {
      ui.showToast(err.message, "error");
    }
  });

  window.addEventListener("finora:data-changed", loadCategories);
  loadCategories();
})();
