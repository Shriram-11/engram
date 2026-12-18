const categories = [
  "groceries",
  "dining",
  "transport",
  "housing",
  "utilities",
  "health",
  "shopping",
  "entertainment",
  "travel",
  "education",
  "other",
];
const currencies = ["INR", "USD", "EUR", "GBP"];
const form = document.querySelector("#expense-form");
const filters = document.querySelector("#filters");
const list = document.querySelector("#list");
const message = document.querySelector("#form-message");
const listMessage = document.querySelector("#list-message");
const save = document.querySelector("#save");
const cancel = document.querySelector("#cancel");
let editing = null;
let originalDate = null;
let originalLocalDay = null;
function options(select, values, all = false) {
  if (all) select.add(new Option("All", ""));
  for (const value of values) select.add(new Option(value, value));
}
options(form.elements.category, categories);
options(form.elements.currency, currencies);
options(filters.elements.category, categories, true);
options(filters.elements.currency, currencies, true);
function money(amount, currency) {
  return `${currency} ${(amount / 100).toFixed(2)}`;
}
async function request(path, options = {}) {
  const response = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(
      Array.isArray(body.detail)
        ? body.detail.map((x) => `${x.loc.at(-1)}: ${x.msg}`).join("; ")
        : body.detail || "Request failed",
    );
  }
  return response.status === 204 ? null : response.json();
}
function today() {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-US", {
      timeZone: "Asia/Kolkata",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    })
      .formatToParts(new Date())
      .map((x) => [x.type, x.value]),
  );
  return `${parts.year}-${parts.month}-${parts.day}`;
}
function reset() {
  form.reset();
  editing = null;
  originalDate = null;
  originalLocalDay = null;
  form.elements.expense_date.value = today();
  document.querySelector("#form-title").textContent = "Add an expense";
  save.textContent = "Save expense";
  cancel.hidden = true;
}
function edit(row) {
  editing = row.id;
  form.elements.name.value = row.name;
  form.elements.amount.value = (row.amount_minor / 100).toFixed(2);
  form.elements.currency.value = row.currency;
  form.elements.category.value = row.category;
  form.elements.description.value = row.description;
  const local = new Date(row.expense_date);
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-US", {
      timeZone: "Asia/Kolkata",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    })
      .formatToParts(local)
      .map((x) => [x.type, x.value]),
  );
  form.elements.expense_date.value = `${parts.year}-${parts.month}-${parts.day}`;
  originalDate = row.expense_date;
  originalLocalDay = form.elements.expense_date.value;
  document.querySelector("#form-title").textContent = "Edit expense";
  save.textContent = "Save changes";
  cancel.hidden = false;
  form.elements.name.focus();
}
async function remove(row) {
  if (!confirm("Delete this expense?")) return;
  try {
    await request(`/expenses/${row.id}`, { method: "DELETE" });
    if (editing === row.id) reset();
    await refresh();
  } catch (error) {
    listMessage.textContent = error.message;
  }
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
    title.textContent = row.name;
    meta.textContent = [
      new Date(row.expense_date).toLocaleString("en-IN", {
        timeZone: "Asia/Kolkata",
      }),
      row.category,
      row.description,
      row.legacy_category ? `Original category: ${row.legacy_category}` : "",
    ]
      .filter(Boolean)
      .join(" Â· ");
    info.append(title, meta);
    const actions = document.createElement("div");
    actions.className = "entry-actions";
    const amount = document.createElement("span");
    amount.textContent = money(row.amount_minor, row.currency);
    const editButton = document.createElement("button");
    editButton.className = "secondary";
    editButton.textContent = "Edit";
    editButton.onclick = () => edit(row);
    const deleteButton = document.createElement("button");
    deleteButton.className = "secondary";
    deleteButton.textContent = "Delete";
    deleteButton.onclick = () => remove(row);
    actions.append(amount, editButton, deleteButton);
    item.append(info, actions);
    list.append(item);
  }
}
function describe(groups) {
  const entries = Object.entries(groups);
  if (!entries.length) return "No expenses in this period.";
  return entries
    .map(
      ([currency, group]) =>
        `${currency}: total ${money(group.total_minor, currency)} Â· ${group.count} transactions Â· average ${group.average_minor === null ? "n/a" : money(group.average_minor, currency)} Â· min ${group.min ? money(group.min.amount_minor, currency) + " (" + group.min.name + ")" : "n/a"} Â· max ${group.max ? money(group.max.amount_minor, currency) + " (" + group.max.name + ")" : "n/a"} Â· top category ${group.top_category || "n/a"} Â· ${group.delta_minor === undefined ? "" : "previous month change " + money(group.delta_minor, currency) + " (" + (group.delta_percent === null ? "n/a" : group.delta_percent + "%") + ") Â· "}months ${group.monthly.map((m) => `${m.month} ${money(m.total_minor, currency)} (change ${m.delta_percent === null ? "n/a" : m.delta_percent + "%"})`).join(", ")}`,
    )
    .join("\n");
}
async function refresh() {
  try {
    const params = new URLSearchParams(
      [...new FormData(filters)].filter(([, value]) => value),
    );
    const [history, overall, monthly] = await Promise.all([
      request(`/expenses?${params}`),
      request("/expenses/stats/overall"),
      document.querySelector("#month").value
        ? request(`/expenses/stats/month/${document.querySelector("#month").value}`)
        : Promise.resolve({ by_currency: {} }),
    ]);
    document.querySelector("#summary").textContent =
      "Filtered totals: " +
      (Object.entries(history.by_currency)
        .map(([currency, g]) => money(g.total_minor, currency))
        .join(" Â· ") || "none");
    document.querySelector("#overall").textContent = describe(
      overall.by_currency,
    );
    document.querySelector("#monthly").textContent = describe(
      monthly.by_currency,
    );
    renderList(history.expenses);
  } catch (error) {
    listMessage.textContent = error.message;
  }
}
form.onsubmit = async (event) => {
  event.preventDefault();
  if (save.disabled) return;
  save.disabled = true;
  message.textContent = "";
  message.className = "";
  try {
    const payload = Object.fromEntries(new FormData(form));
    if (editing && payload.expense_date === originalLocalDay)
      payload.expense_date = originalDate;
    await request(editing ? `/expenses/${editing}` : "/expenses", {
      method: editing ? "PUT" : "POST",
      body: JSON.stringify(payload),
    });
    reset();
    message.textContent = "Expense saved.";
    await refresh();
  } catch (error) {
    message.textContent = error.message;
    message.className = "error";
  } finally {
    save.disabled = false;
  }
};
filters.onsubmit = (event) => {
  event.preventDefault();
  refresh();
};
document.querySelector("#clear").onclick = () => {
  filters.reset();
  refresh();
};
cancel.onclick = () => {
  reset();
  message.textContent = "";
};
document.querySelector("#month").onchange = refresh;
document.querySelector("#month").value = today().slice(0, 7);
reset();
refresh();

const captureForm = document.querySelector("#capture-form");
const captureButton = document.querySelector("#preview-button");
const captureSave = document.querySelector("#capture-save");
const captureCancel = document.querySelector("#capture-cancel");
const captureMessage = document.querySelector("#capture-message");
const capturePreview = document.querySelector("#capture-preview");
let pendingToken = null;
function captureRow(row) {
  const date = !row.expense_date ? "" : /^\d{4}-\d{2}-\d{2}$/.test(row.expense_date) ? row.expense_date : new Date(row.expense_date).toLocaleString("en-IN", {timeZone: "Asia/Kolkata"});
  const amount = row.amount_minor === undefined ? `${row.currency} ${row.amount}` : money(row.amount_minor, row.currency);
  return `${row.id ? "#" + row.id + " · " : ""}${row.name} · ${amount} · ${row.category} · ${date} · Note: ${row.description || "(none)"}`;
}
function renderConversation(result) {
  const line = (text) => {
    const paragraph = document.createElement("p");
    paragraph.textContent = text;
    capturePreview.append(paragraph);
  };
  if (result.arguments && result.tool !== "create") {
    const filters = Object.entries(result.arguments).filter(([, value]) => value !== null && typeof value !== "object");
    if (filters.length) line("Selected: " + filters.map(([key, value]) => `${key.replaceAll("_", " ")}: ${value}`).join(" · "));
  }
  if (result.status === "confirmation") {
    if (result.tool === "create") {
      for (const row of result.arguments.records) line(captureRow(row));
      for (const note of result.defaults || []) line(note);
    } else {
      line("Before: " + captureRow(result.before));
      if (result.after) line("After: " + captureRow(result.after));
      else line("This record will be deleted.");
    }
  } else if (result.candidates) {
    for (const row of result.candidates) line(captureRow(row));
  } else if (result.tool === "list" && result.data) {
    if (!result.data.expenses.length) line("No expenses found.");
    for (const row of result.data.expenses) line(captureRow(row));
  } else if (result.tool === "total" && result.data) {
    const totals = Object.entries(result.data);
    if (!totals.length) line("No expenses found.");
    for (const [currency, group] of totals) line(`${currency}: ${money(group.total_minor, currency)} · ${group.count} expenses`);
  } else if (result.tool === "compare" && result.data) {
    const groups = Object.entries(result.data);
    if (!groups.length) line("No expenses in either month.");
    for (const [currency, group] of groups) line(`${currency}: ${result.arguments.first_month} ${money(group.first_minor, currency)} · ${result.arguments.second_month} ${money(group.second_minor, currency)} · change ${money(group.delta_minor, currency)}`);
  }
}
function captureBusy(busy) {
  captureButton.disabled = busy;
  captureSave.disabled = busy;
  captureCancel.disabled = busy;
  captureForm.elements.text.disabled = busy;
}
function clearConversation() {
  pendingToken = null;
  captureSave.hidden = true;
  captureCancel.hidden = true;
  capturePreview.replaceChildren();
  captureMessage.textContent = "";
}
captureForm.elements.text.oninput = () => {
  const token = pendingToken;
  clearConversation();
  if (token) request("/conversation/confirm", {method: "POST", body: JSON.stringify({token, cancel: true})}).catch(() => {});
};
captureForm.onsubmit = async (event) => {
  event.preventDefault();
  if (captureButton.disabled) return;
  const text = captureForm.elements.text.value;
  captureBusy(true);
  clearConversation();
  try {
    const result = await request("/conversation", {method: "POST", body: JSON.stringify({text})});
    captureMessage.textContent = result.message || (result.status === "confirmation" ? "Review and confirm this operation." : "Result");
    renderConversation(result);
    if (result.token) {
      pendingToken = result.token;
      captureSave.hidden = false;
      captureCancel.hidden = false;
    }
  } catch (error) {
    captureMessage.textContent = error.message;
  } finally {
    captureBusy(false);
  }
};
async function confirmConversation(cancel) {
  if (!pendingToken || captureSave.disabled) return;
  captureBusy(true);
  try {
    const result = await request("/conversation/confirm", {method: "POST", body: JSON.stringify({token: pendingToken, cancel})});
    clearConversation();
    captureMessage.textContent = cancel ? "Cancelled." : "Completed.";
    if (!cancel) {
      if (Array.isArray(result.data)) {
        for (const row of result.data) {
          const paragraph = document.createElement("p");
          paragraph.textContent = "Saved: " + captureRow(row);
          capturePreview.append(paragraph);
        }
      } else {
        const paragraph = document.createElement("p");
        paragraph.textContent = result.data.deleted_id ? `Deleted expense #${result.data.deleted_id}.` : "Updated: " + captureRow(result.data);
        capturePreview.append(paragraph);
      }
      await refresh();
    }
  } catch (error) {
    clearConversation();
    captureMessage.textContent = error.message;
  } finally {
    captureBusy(false);
  }
}
captureSave.onclick = () => confirmConversation(false);
captureCancel.onclick = () => confirmConversation(true);
