const api = {
  async request(path, options = {}) {
    const response = await fetch(`/api/expenses${path}`, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      const detail = body.detail;
      throw new Error(
        Array.isArray(detail)
          ? detail.map((x) => `${x.loc.at(-1)}: ${x.msg}`).join("; ")
          : detail || "Something went wrong.",
      );
    }
    return response.status === 204 ? null : response.json();
  },
};
const form = document.querySelector("#expense-form"),
  filters = document.querySelector("#filters");
const message = document.querySelector("#form-message"),
  listMessage = document.querySelector("#list-message");
const formTitle = document.querySelector("#form-title");
const save = document.querySelector("#save");
const cancel = document.querySelector("#cancel");
const list = document.querySelector("#list");
const total = document.querySelector("#total");
const summary = document.querySelector("#summary");
let editing = null,
  rows = [];
const money = (n) =>
  `₹${Math.floor(n / 100).toLocaleString("en-IN")}.${String(n % 100).padStart(2, "0")}`;
function resetForm() {
  form.reset();
  editing = null;
  formTitle.textContent = "Add an expense";
  save.textContent = "Save expense";
  cancel.hidden = true;
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-US", {
      timeZone: "Asia/Kolkata",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    })
      .formatToParts(new Date())
      .map((p) => [p.type, p.value]),
  );
  form.elements.expense_date.value = `${parts.year}-${parts.month}-${parts.day}`;
}
function renderSummary(data) {
  total.textContent = money(data.total_minor);
  summary.textContent = [
    "Categories: " +
      (Object.entries(data.by_category)
        .map(([k, v]) => `${k}: ${money(v)}`)
        .join(" · ") || "None"),
    "Months: " +
      (Object.entries(data.by_month)
        .map(([k, v]) => `${k}: ${money(v)}`)
        .join(" · ") || "None"),
  ].join(" | ");
}
function renderList(rows) {
  list.replaceChildren();
  listMessage.textContent = rows.length
    ? `${rows.length} expense${rows.length === 1 ? "" : "s"}`
    : "No expenses match these filters.";
  for (const row of rows) {
    const item = document.createElement("article");
    item.className = "entry";
    const info = document.createElement("div"),
      title = document.createElement("strong"),
      meta = document.createElement("small");
    title.textContent = row.category;
    meta.textContent = [row.expense_date, row.description]
      .filter(Boolean)
      .join(" · ");
    info.append(title, meta);
    const actions = document.createElement("div");
    actions.className = "entry-actions";
    const amount = document.createElement("span");
    amount.className = "amount";
    amount.textContent = money(row.amount_minor);
    const edit = document.createElement("button");
    edit.className = "secondary";
    edit.textContent = "Edit";
    edit.onclick = () => editExpense(row);
    const del = document.createElement("button");
    del.className = "secondary";
    del.textContent = "Delete";
    del.onclick = () => deleteExpense(row);
    actions.append(amount, edit, del);
    item.append(info, actions);
    list.append(item);
  }
}
function editExpense(row) {
  editing = row.id;
  form.elements.amount.value = (row.amount_minor / 100).toFixed(2);
  form.elements.category.value = row.category;
  form.elements.description.value = row.description;
  form.elements.expense_date.value = row.expense_date;
  formTitle.textContent = "Edit expense";
  save.textContent = "Save changes";
  cancel.hidden = false;
  form.elements.amount.focus();
}
async function deleteExpense(row) {
  if (!confirm("Delete this expense?")) return;
  try {
    await api.request(`/${row.id}`, { method: "DELETE" });
    if (editing === row.id) resetForm();
    await refresh();
  } catch (e) {
    listMessage.textContent = e.message;
  }
}
async function refresh() {
  try {
    const params = new URLSearchParams(
      [...new FormData(filters)].filter(([, v]) => v),
    );
    const data = await api.request(`?${params}`);
    renderSummary(data);
    renderList(data.expenses);
  } catch (e) {
    listMessage.textContent = e.message;
  }
}
form.onsubmit = async (e) => {
  e.preventDefault();
  message.textContent = "";
  message.className = "";
  if (save.disabled) return;
  save.disabled = true;
  try {
    await api.request(editing ? `/${editing}` : "", {
      method: editing ? "PUT" : "POST",
      body: JSON.stringify(Object.fromEntries(new FormData(form))),
    });
    resetForm();
    message.textContent = "Expense saved.";
    await refresh();
  } catch (err) {
    message.textContent = err.message;
    message.className = "error";
  } finally {
    save.disabled = false;
  }
};
filters.onsubmit = (e) => {
  e.preventDefault();
  refresh();
};
document.querySelector("#clear").onclick = () => {
  filters.reset();
  refresh();
};
cancel.onclick = () => {
  resetForm();
  message.textContent = "";
};
resetForm();
refresh();
