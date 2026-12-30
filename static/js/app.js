/* Finora Core Frontend Module — API helper, modals, toasts, theme, and transaction form */

(() => {
  const MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
  ];
  const MONTH_ABBR = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"
  ];

  function escapeHtml(value) {
    const div = document.createElement("div");
    div.textContent = value == null ? "" : String(value);
    return div.innerHTML;
  }

  function formatDateLabel(iso) {
    if (!iso || iso.length < 10) return iso || "";
    const [y, m, d] = iso.slice(0, 10).split("-");
    const fmt = (window.FINORA && window.FINORA.dateFormat) || "YYYY-MM-DD";
    if (fmt === "DD/MM/YYYY") return `${d}/${m}/${y}`;
    if (fmt === "MM/DD/YYYY") return `${m}/${d}/${y}`;
    if (fmt === "MMM DD, YYYY") return `${MONTH_ABBR[parseInt(m, 10) - 1]} ${parseInt(d, 10)}, ${y}`;
    return `${y}-${m}-${d}`;
  }

  function formatPeriodLabel(year, month) {
    return `${MONTH_NAMES[month - 1]} ${year}`;
  }

  function shiftPeriod(year, month, step) {
    let y = year;
    let m = month + step;
    while (m < 1) { m += 12; y -= 1; }
    while (m > 12) { m -= 12; y += 1; }
    return { year: y, month: m };
  }

  function chartThemeColors() {
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    return {
      isDark,
      text: isDark ? "#94A3B8" : "#64748B",
      grid: isDark ? "rgba(148, 163, 184, 0.12)" : "rgba(15, 23, 42, 0.06)",
      tooltipBg: isDark ? "#0F172A" : "#0F172A",
      tooltipText: "#F8FAFC",
      income: isDark ? "#34D399" : "#059669",
      incomeFill: isDark ? "rgba(52, 211, 153, 0.78)" : "rgba(5, 150, 105, 0.85)",
      expense: isDark ? "#FB7185" : "#E11D48",
      expenseFill: isDark ? "rgba(251, 113, 133, 0.76)" : "rgba(225, 29, 72, 0.82)",
      net: isDark ? "#60A5FA" : "#2563EB",
    };
  }

  async function apiFetch(url, options = {}) {
    const config = {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    };
    const response = await fetch(url, config);
    const isJson = (response.headers.get("content-type") || "").includes("application/json");
    const data = isJson ? await response.json() : null;
    if (!response.ok || (data && data.ok === false)) {
      const msg = (data && data.error) || `Request failed (${response.status})`;
      throw new Error(msg);
    }
    return data;
  }

  function showToast(message, type = "success") {
    const container = document.getElementById("toastContainer");
    if (!container) return;
    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = "0";
      toast.style.transform = "translateX(14px)";
      toast.style.transition = "all 200ms ease";
      setTimeout(() => toast.remove(), 220);
    }, 3200);
  }

  function openModal(id) {
    const el = document.getElementById(id);
    if (el) el.classList.add("open");
  }

  function closeModal(id) {
    const el = document.getElementById(id);
    if (el) el.classList.remove("open");
  }

  let confirmResolver = null;
  function confirmAction({ title = "Confirm Action", message = "Are you sure?", okLabel = "Delete" } = {}) {
    document.getElementById("confirmModalTitle").textContent = title;
    document.getElementById("confirmModalMessage").textContent = message;
    document.getElementById("confirmModalOk").textContent = okLabel;
    openModal("confirmModal");
    return new Promise((resolve) => {
      confirmResolver = resolve;
    });
  }

  function renderCategoryIconLetter(name) {
    return escapeHtml((name || "?").trim().charAt(0).toUpperCase());
  }

  function setTheme(theme) {
    const next = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", next);
    window.FINORA.theme = next;
    window.dispatchEvent(new CustomEvent("finora:themechange", { detail: { theme: next } }));
  }

  async function toggleTheme() {
    const current = document.documentElement.getAttribute("data-theme") || "light";
    const next = current === "dark" ? "light" : "dark";
    setTheme(next);
    try {
      await apiFetch("/api/settings", {
        method: "PUT",
        body: JSON.stringify({ theme: next }),
      });
    } catch (err) {
      showToast("Theme changed locally (could not save preference).", "warning");
    }
  }

  // ---------------- Transaction Modal ----------------
  async function ensureCategories() {
    if (Array.isArray(window.FINORA.categories) && window.FINORA.categories.length > 0) {
      return window.FINORA.categories;
    }
    const res = await apiFetch("/api/categories");
    window.FINORA.categories = res.categories || [];
    return window.FINORA.categories;
  }

  function populateTxCategories(type, selectedId = null) {
    const select = document.getElementById("txCategory");
    if (!select) return;
    const filtered = (window.FINORA.categories || []).filter((c) => c.type === type);
    select.innerHTML = filtered
      .map((c) => `<option value="${c.id}" ${Number(selectedId) === c.id ? "selected" : ""}>${escapeHtml(c.name)}</option>`)
      .join("");
  }

  function setTxType(type, selectedCategoryId = null) {
    const hidden = document.getElementById("txType");
    if (hidden) hidden.value = type;
    document.querySelectorAll("#txTypeToggle button").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.type === type);
    });
    populateTxCategories(type, selectedCategoryId);
  }

  async function openTransactionModal(tx = null) {
    await ensureCategories();
    const form = document.getElementById("txForm");
    if (!form) return;
    form.reset();

    if (tx) {
      document.getElementById("txModalTitle").textContent = "Edit Transaction";
      document.getElementById("txSubmitBtn").textContent = "Update Transaction";
      document.getElementById("txId").value = tx.id;
      document.getElementById("txAmount").value = (tx.amount_cents / 100).toFixed(2);
      document.getElementById("txDate").value = tx.transaction_date;
      document.getElementById("txDescription").value = tx.description;
      document.getElementById("txPayment").value = tx.payment_method;
      document.getElementById("txNotes").value = tx.notes || "";
      setTxType(tx.type, tx.category_id);
    } else {
      document.getElementById("txModalTitle").textContent = "Add Transaction";
      document.getElementById("txSubmitBtn").textContent = "Save Transaction";
      document.getElementById("txId").value = "";
      document.getElementById("txDate").value = window.FINORA.todayIso;
      document.getElementById("txPayment").value = "card";
      setTxType("expense");
    }

    openModal("txModal");
    setTimeout(() => document.getElementById("txAmount")?.focus(), 80);
  }

  function initGlobalEvents() {
    // Mobile sidebar toggle
    const sidebar = document.getElementById("sidebar");
    const overlay = document.getElementById("sidebarOverlay");
    const menuBtn = document.getElementById("mobileMenuBtn");
    const closeSidebar = () => {
      sidebar?.classList.remove("open");
      overlay?.classList.remove("open");
    };
    menuBtn?.addEventListener("click", () => {
      sidebar?.classList.toggle("open");
      overlay?.classList.toggle("open");
    });
    overlay?.addEventListener("click", closeSidebar);

    // Theme toggles
    document.querySelectorAll("[data-action='toggle-theme']").forEach((btn) => {
      btn.addEventListener("click", toggleTheme);
    });

    // Global Add Transaction CTA buttons
    document.querySelectorAll("[data-action='open-tx-modal']").forEach((btn) => {
      btn.addEventListener("click", () => {
        closeSidebar();
        openTransactionModal();
      });
    });

    // Close modals via close buttons or backdrop click
    document.querySelectorAll("[data-close-modal]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.dataset.closeModal;
        closeModal(id);
        if (id === "confirmModal" && confirmResolver) {
          confirmResolver(false);
          confirmResolver = null;
        }
      });
    });

    document.querySelectorAll(".modal-backdrop").forEach((backdrop) => {
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop) {
          closeModal(backdrop.id);
          if (backdrop.id === "confirmModal" && confirmResolver) {
            confirmResolver(false);
            confirmResolver = null;
          }
        }
      });
    });

    document.getElementById("confirmModalOk")?.addEventListener("click", () => {
      closeModal("confirmModal");
      if (confirmResolver) {
        confirmResolver(true);
        confirmResolver = null;
      }
    });

    // Escape key closes modals
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        document.querySelectorAll(".modal-backdrop.open").forEach((m) => closeModal(m.id));
        if (confirmResolver) {
          confirmResolver(false);
          confirmResolver = null;
        }
      }
    });

    // Transaction type toggle
    document.querySelectorAll("#txTypeToggle button").forEach((btn) => {
      btn.addEventListener("click", () => setTxType(btn.dataset.type));
    });

    // Transaction form submit
    document.getElementById("txForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const submitBtn = document.getElementById("txSubmitBtn");
      submitBtn.disabled = true;
      const txId = document.getElementById("txId").value;
      const payload = {
        type: document.getElementById("txType").value,
        amount: document.getElementById("txAmount").value,
        transaction_date: document.getElementById("txDate").value,
        description: document.getElementById("txDescription").value,
        category_id: Number(document.getElementById("txCategory").value),
        payment_method: document.getElementById("txPayment").value,
        notes: document.getElementById("txNotes").value,
      };
      try {
        if (txId) {
          await apiFetch(`/api/transactions/${txId}`, {
            method: "PUT",
            body: JSON.stringify(payload),
          });
          showToast("Transaction updated.");
        } else {
          await apiFetch("/api/transactions", {
            method: "POST",
            body: JSON.stringify(payload),
          });
          showToast("Transaction added.");
        }
        closeModal("txModal");
        window.dispatchEvent(new CustomEvent("finora:data-changed"));
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        submitBtn.disabled = false;
      }
    });
  }

  window.FinoraUI = {
    apiFetch,
    showToast,
    openModal,
    closeModal,
    confirmAction,
    escapeHtml,
    formatDateLabel,
    formatPeriodLabel,
    shiftPeriod,
    chartThemeColors,
    renderCategoryIconLetter,
    openTransactionModal,
    setTheme,
  };

  document.addEventListener("DOMContentLoaded", initGlobalEvents);
})();
