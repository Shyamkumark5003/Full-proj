"use strict";

const state = { user: null, users: [] };

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === "class") {
      node.className = value;
    } else if (key.startsWith("on")) {
      node.addEventListener(key.slice(2), value);
    } else {
      node.setAttribute(key, value);
    }
  }
  for (const child of children) {
    node.append(child instanceof Node ? child : document.createTextNode(String(child ?? "")));
  }
  return node;
}

async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json", "X-User-Id": state.user.employee_id };
  const response = await fetch(path, { ...options, headers });
  let data = null;
  try {
    data = await response.json();
  } catch (error) {
    data = null;
  }
  if (!response.ok) {
    let message = response.statusText;
    if (data && data.detail) {
      message = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
    }
    throw new Error(message);
  }
  return data;
}

function byId(id) {
  return document.getElementById(id);
}

function table(headers, rows) {
  if (rows.length === 0) {
    return el("p", { class: "muted" }, "Nothing to show.");
  }
  const head = el("tr", {}, ...headers.map((name) => el("th", { scope: "col" }, name)));
  const body = rows.map((row) => el("tr", {}, ...row.map((cell) => el("td", {}, cell))));
  return el("table", {}, el("thead", {}, head), el("tbody", {}, ...body));
}

function showError(container, error) {
  container.replaceChildren(el("p", { class: "error", role: "alert" }, error.message));
}

/* ---------- tabs ---------- */

function showTab(name) {
  document.querySelectorAll("main section").forEach((section) => {
    section.hidden = section.id !== "tab-" + name;
  });
  document.querySelectorAll(".tab").forEach((button) => {
    button.classList.toggle("active", button.dataset.tab === name);
  });
  if (name === "mine") loadMine();
  if (name === "approvals") loadApprovals();
  if (name === "notifications") loadNotifications();
  if (name === "audit") loadAudit();
}

function updateTabsForRole() {
  document.querySelectorAll(".tab").forEach((button) => {
    const roles = button.dataset.roles;
    button.hidden = Boolean(roles) && !roles.split(",").includes(state.user.role);
  });
}

/* ---------- policy questions ---------- */

function renderAnswer(container, data) {
  const found = Boolean(data.found);
  const box = el("div", { class: "answer" + (found ? "" : " notfound") });
  box.append(el("p", { class: "status" }, found ? "Answered from the policies" : "Not found in the policies"));
  box.append(el("p", {}, data.answer));
  if (data.citations && data.citations.length > 0) {
    box.append(el("p", { class: "status" }, "Sources"));
    box.append(el("ul", {}, ...data.citations.map((citation) => el("li", {}, citation))));
  }
  box.append(el("p", { class: "muted" }, "Result code: " + data.reason));
  container.replaceChildren(box);
}

byId("ask-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = byId("ask-input").value.trim();
  if (!question) return;
  const output = byId("ask-result");
  output.replaceChildren(el("p", { class: "muted" }, "Searching the policies..."));
  try {
    const data = await api("/api/ask", { method: "POST", body: JSON.stringify({ question }) });
    renderAnswer(output, data);
  } catch (error) {
    showError(output, error);
  }
});

/* ---------- leave assistant (chat) ---------- */

function addBubble(role, text) {
  const log = byId("chat-log");
  log.append(el("div", { class: "bubble " + role }, text));
  log.scrollTop = log.scrollHeight;
}

byId("chat-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = byId("chat-input");
  const send = byId("chat-send");
  const message = input.value.trim();
  if (!message) return;
  input.value = "";
  addBubble("user", message);
  send.disabled = true;
  try {
    const data = await api("/api/leave/chat", { method: "POST", body: JSON.stringify({ message }) });
    addBubble("assistant", data.reply);
  } catch (error) {
    addBubble("error", error.message);
  } finally {
    send.disabled = false;
    input.focus();
  }
});

async function resetChat() {
  byId("chat-log").replaceChildren();
  try {
    await api("/api/leave/chat/reset", { method: "POST" });
  } catch (error) {
    addBubble("error", error.message);
  }
}

byId("chat-reset").addEventListener("click", resetChat);

/* ---------- my requests ---------- */

async function loadMine() {
  const balanceBox = byId("mine-balance");
  const requestsBox = byId("mine-requests");
  try {
    const summary = await api("/api/leave/balance");
    const rows = ["earned", "casual", "sick"].map((type) => [
      type,
      summary.entitlement[type],
      summary.reserved[type],
      summary.available[type],
    ]);
    balanceBox.replaceChildren(table(["Leave type", "Entitlement", "Pending or approved", "Available"], rows));
  } catch (error) {
    showError(balanceBox, error);
  }
  try {
    const items = await api("/api/leave/requests");
    const rows = items.map((item) => [
      item.id,
      item.leave_type,
      item.start_date + " to " + item.end_date,
      item.working_days,
      item.status,
      item.decision_reason || "",
    ]);
    requestsBox.replaceChildren(table(["ID", "Type", "Dates", "Working days", "Status", "Manager's reason"], rows));
  } catch (error) {
    showError(requestsBox, error);
  }
}

/* ---------- approvals (managers) ---------- */

function setApprovalsMessage(text, kind) {
  const node = byId("approvals-message");
  node.textContent = text;
  node.className = "message " + kind;
  node.hidden = !text;
}

async function decide(requestId, decision, reason) {
  const cleaned = reason.trim();
  if (decision === "reject" && cleaned.length < 5) {
    setApprovalsMessage("Please write a reason of at least 5 characters to reject.", "error");
    return;
  }
  try {
    await api("/api/approvals/" + requestId + "/decision", {
      method: "POST",
      body: JSON.stringify({ decision, reason: cleaned || null }),
    });
    setApprovalsMessage("Request " + requestId + " " + decision + "d.", "ok");
  } catch (error) {
    setApprovalsMessage(error.message, "error");
  }
  loadApprovals();
}

async function loadApprovals() {
  const box = byId("approvals-table");
  try {
    const items = await api("/api/approvals/pending");
    const rows = items.map((item) => {
      const reason = el("input", {
        type: "text",
        maxlength: "300",
        placeholder: "Reason (required to reject)",
        "aria-label": "Reason for request " + item.id,
      });
      const approve = el("button", { type: "button", onclick: () => decide(item.id, "approve", reason.value) }, "Approve");
      const reject = el("button", { type: "button", class: "danger", onclick: () => decide(item.id, "reject", reason.value) }, "Reject");
      return [
        item.id,
        item.employee_id,
        item.leave_type,
        item.start_date + " to " + item.end_date,
        item.working_days,
        item.reason,
        reason,
        el("span", { class: "actions" }, approve, reject),
      ];
    });
    box.replaceChildren(table(["ID", "Employee", "Type", "Dates", "Days", "Reason given", "Your reason", "Decision"], rows));
  } catch (error) {
    showError(box, error);
  }
}

/* ---------- audit log (HR admin) ---------- */

async function loadAudit() {
  const box = byId("audit-table");
  try {
    const events = await api("/api/audit");
    const rows = events.map((event) => [
      event.occurred_at,
      event.actor_id,
      event.action,
      event.target_type + " " + event.target_id,
      JSON.stringify(event.details),
    ]);
    box.replaceChildren(table(["When", "Actor", "Action", "Target", "Details"], rows));
  } catch (error) {
    showError(box, error);
  }
}

/* ---------- notifications (written by the n8n workflow) ---------- */

async function refreshNotificationCount() {
  const badge = byId("notification-count");
  try {
    const items = await api("/api/notifications");
    const unread = items.filter((item) => !item.is_read).length;
    badge.textContent = String(unread);
    badge.hidden = unread === 0;
  } catch (error) {
    badge.hidden = true;
  }
}

async function loadNotifications() {
  const box = byId("notifications-table");
  try {
    const items = await api("/api/notifications");
    const rows = items.map((item) => [
      item.created_at,
      item.request_id ?? "",
      item.message,
      item.is_read ? "read" : "new",
    ]);
    box.replaceChildren(table(["When", "Request", "Message", "Status"], rows));
    if (items.some((item) => !item.is_read)) {
      await api("/api/notifications/read", { method: "POST" });
    }
  } catch (error) {
    showError(box, error);
  }
  refreshNotificationCount();
}

/* ---------- user switcher ---------- */

async function switchUser(employeeId) {
  state.user = state.users.find((user) => user.employee_id === employeeId);
  byId("role-badge").textContent = state.user.role;
  updateTabsForRole();
  byId("ask-result").replaceChildren();
  setApprovalsMessage("", "");
  await resetChat();
  refreshNotificationCount();
  showTab("ask");
}

async function init() {
  const response = await fetch("/api/users");
  state.users = await response.json();
  const select = byId("user-select");
  for (const user of state.users) {
    select.append(el("option", { value: user.employee_id }, user.name + " (" + user.employee_id + ", " + user.role + ")"));
  }
  const preferred = state.users.find((user) => user.employee_id === "E004") || state.users[0];
  select.value = preferred.employee_id;
  select.addEventListener("change", () => switchUser(select.value));
  document.querySelectorAll(".tab").forEach((button) => {
    button.addEventListener("click", () => showTab(button.dataset.tab));
  });
  await switchUser(preferred.employee_id);
  setInterval(refreshNotificationCount, 10000);
}

init().catch((error) => {
  document.querySelector("main").prepend(el("p", { class: "error", role: "alert" }, "Could not start: " + error.message));
});
