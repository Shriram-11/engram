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
      .join(" · ");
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
        `${currency}: total ${money(group.total_minor, currency)} · ${group.count} transactions · average ${group.average_minor === null ? "n/a" : money(group.average_minor, currency)} · min ${group.min ? money(group.min.amount_minor, currency) + " (" + group.min.name + ")" : "n/a"} · max ${group.max ? money(group.max.amount_minor, currency) + " (" + group.max.name + ")" : "n/a"} · top category ${group.top_category || "n/a"} · ${group.delta_minor === undefined ? "" : "previous month change " + money(group.delta_minor, currency) + " (" + (group.delta_percent === null ? "n/a" : group.delta_percent + "%") + ") · "}months ${group.monthly.map((m) => `${m.month} ${money(m.total_minor, currency)} (change ${m.delta_percent === null ? "n/a" : m.delta_percent + "%"})`).join(", ")}`,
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
        .join(" · ") || "none");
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
const captureMessage = document.querySelector("#capture-message");
const capturePreview = document.querySelector("#capture-preview");
let captureRecords = null;
function captureBusy(busy) {
  captureButton.disabled = busy;
  captureSave.disabled = busy;
  captureForm.elements.text.disabled = busy;
}
captureForm.elements.text.oninput = () => {
  captureRecords = null;
  captureSave.hidden = true;
  capturePreview.replaceChildren();
};
captureForm.onsubmit = async (event) => {
  event.preventDefault();
  if (captureButton.disabled) return;
  const text = captureForm.elements.text.value;
  captureBusy(true);
  captureSave.hidden = true;
  captureRecords = null;
  captureMessage.textContent = "";
  capturePreview.replaceChildren();
  try {
    const result = await request("/capture/preview", {
      method: "POST",
      body: JSON.stringify({text}),
    });
    if (result.status === "clarification") {
      captureMessage.textContent = result.clarification;
      return;
    }
    captureRecords = result.records;
    for (const record of result.records) {
      const paragraph = document.createElement("p");
      paragraph.textContent = `Name: ${record.name} � Amount: ${record.amount} ${record.currency} � Category: ${record.category} � Date: ${record.expense_date} � Note: ${record.description || "(none)"}`;
      capturePreview.append(paragraph);
    }
    captureMessage.textContent = result.defaults.join("; ");
    captureSave.hidden = false;
  } catch (error) {
    captureMessage.textContent = error.message;
  } finally {
    captureBusy(false);
  }
};
captureSave.onclick = async () => {
  if (!captureRecords || captureSave.disabled) return;
  captureBusy(true);
  try {
    await request("/capture/save", {
      method: "POST",
      body: JSON.stringify({records: captureRecords}),
    });
    captureRecords = null;
    captureSave.hidden = true;
    capturePreview.replaceChildren();
    captureMessage.textContent = "Expenses saved.";
    await refresh();
  } catch (error) {
    captureMessage.textContent = error.message;
  } finally {
    captureBusy(false);
  }
};
