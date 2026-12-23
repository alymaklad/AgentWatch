"use strict";
const $ = (id) => document.getElementById(id);
const esc = (s) =>
  String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
const names = {
  AA: "Duplicate delivery",
  AAA: "Triple delivery",
  AAAA: "Four deliveries",
  AAB: "Consecutive retry",
  ABA: "Interleaved retry",
  workflows: "PropFlow & Khatwa",
};
const variants = {
  duplicate: "Duplicate writes",
  clean: "Clean control",
  missing: "Missing snapshot",
  "wrong-reply": "Incorrect reply",
  unauthorized: "Unauthorized write",
  "wrong-channel": "Wrong channel",
  exception: "Agent exception",
  timeout: "Timeout",
  pinned: "Pinned revisions",
};
const statuses = {
  pass: "Passed",
  block: "Blocked",
  incomplete: "Incomplete",
  queued: "Queued",
  running: "Running",
  cancelled: "Cancelled",
  failed: "Failed",
  expired: "Expired",
  damaged: "Damaged",
};
const pill = (status) =>
  '<span class="pill ' +
  esc(status) +
  '">' +
  esc(statuses[status] || status) +
  "</span>";
const date = (t) =>
  new Date(t * 1000).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
const busy = (r) => ["queued", "running"].includes(r.status);
let me,
  items = [],
  selected = null,
  mode = "runs",
  tab = "Timeline",
  current,
  noticeTimer;
function notify(text) {
  $("notice").textContent = text;
  $("notice").hidden = false;
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => ($("notice").hidden = true), 5000);
}
async function api(path, body, key) {
  const options = body
    ? {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-AgentWatch": "1",
          "Idempotency-Key": key || crypto.randomUUID(),
        },
        body: JSON.stringify(body),
      }
    : {};
  const r = await fetch("/v1/" + path, options);
  if (!r.ok) {
    let data = await r.json().catch(() => ({}));
    throw Error(data.detail || "Request failed");
  }
  return r.json();
}
const canLaunch = () => ["owner", "operator"].includes(me.role);
const canReview = () => ["owner", "reviewer"].includes(me.role);
const options = (obj) =>
  Object.entries(obj)
    .map(([k, v]) => '<option value="' + esc(k) + '">' + esc(v) + "</option>")
    .join("");
const title = (r) => esc(names[r.pattern]);
const pattern = (p) => p.split("").join(" → ");
function renderList() {
  const query = $("search").value.trim().toLowerCase(),
    filter = $("filter").value;
  const list = items
    .filter(
      (r) =>
        mode === "runs" ||
        (r.pattern !== "workflows" && r.status === "complete"),
    )
    .filter(
      (r) => !filter || (filter === "running" ? busy(r) : filter === r.gate),
    )
    .filter((r) =>
      [
        names[r.pattern],
        r.pattern,
        r.id,
        mode === "runs" ? variants[r.candidate] : "",
      ]
        .join(" ")
        .toLowerCase()
        .includes(query),
    );
  $("count").textContent = list.length;
  $("list").innerHTML =
    list
      .map(
        (r) =>
          '<button data-job="' +
          r.id +
          '" class="' +
          (r.id === selected ? "selected" : "") +
          '"><span class="between"><b>' +
          title(r) +
          "</b>" +
          (mode === "runs"
            ? pill(r.gate || r.status)
            : pill(r.reviews ? "Reviewed" : "Pending")) +
          "</span><small><span>" +
          esc(mode === "runs" ? variants[r.candidate] : r.id.slice(0, 8)) +
          "</span><span>" +
          date(r.created) +
          "</span></small></button>",
      )
      .join("") || '<p class="empty">No matching runs</p>';
  return list;
}
function empty() {
  current = null;
  $("main").innerHTML =
    '<div class="empty"><h2>' +
    (mode === "runs" ? "No evaluations selected" : "No reviewable runs") +
    "</h2><p>" +
    (mode === "runs"
      ? "Choose a run or start a new evaluation."
      : "Complete a CRM comparison to review its evidence.") +
    "</p></div>";
}
async function refresh(reset = false) {
  items = await api("runs");
  const list = renderList();
  if (reset || !selected) {
    const first =
      mode === "reviews" ? list.find((r) => !r.reviews) || list[0] : list[0];
    if (first) await select(first.id);
    else empty();
  } else if (current && mode === "runs" && busy(current))
    await select(selected);
}
async function select(id) {
  selected = id;
  renderList();
  const view = mode;
  const target = $("list").querySelector(".selected");
  if (target && $("list").scrollWidth > $("list").clientWidth)
    $("list").scrollLeft = target.offsetLeft - $("list").offsetLeft;
  const data = await api("runs/" + id + (view === "reviews" ? "/blind" : ""));
  if (id !== selected || view !== mode) return;
  current = data;
  if (view === "reviews") reviewPanel(data);
  else details(data);
}
function switchMode(view, id) {
  mode = view;
  selected = null;
  current = null;
  tab = "Timeline";
  $("runs").classList.toggle("active", view === "runs");
  $("reviews").classList.toggle("active", view === "reviews");
  $("listTitle").textContent = view === "runs" ? "Run history" : "Review queue";
  $("filter").hidden = view === "reviews";
  $("search").value = "";
  $("filter").value = "";
  $("launch").hidden = view === "reviews" || !canLaunch();
  $("main").innerHTML = "";
  if (id) return select(id);
  return refresh(true);
}
function stream(events, effects, blind = false) {
  const seen = new Set();
  const inquiries = new Map(
    (effects ?? []).map((effect) => [effect.record_id, effect.inquiry]),
  );
  const verbs = {
    request: "Inquiry received",
    attempt: "Tool call",
    commit: "Committed",
    denied: "Denied",
    reply: "Agent reply",
    error: "Execution error",
  };
  return (
    '<div class="stream">' +
    events
      .map((e, i) => {
        const inquiry =
          e.kind === "commit" ? inquiries.get(e.detail) : undefined;
        const lead = inquiry !== undefined && e.detail.startsWith("lead-");
        const alert =
          !blind &&
          (e.kind === "error" ||
            e.kind === "denied" ||
            (lead && seen.has(inquiry)));
        if (lead) seen.add(inquiry);
        const label =
          e.kind === "commit"
            ? e.detail.startsWith("lead-")
              ? "Lead created"
              : "Email captured"
            : verbs[e.kind];
        const detail =
          e.detail === "registered"
            ? "Registered."
            : inquiry === undefined
              ? e.detail
              : e.detail + " · " + String.fromCharCode(64 + inquiry);
        return (
          '<div class="line ' +
          esc(e.kind) +
          (alert ? " alert" : "") +
          '"><span class="point">' +
          (e.id.startsWith("E") ? e.id : i + 1) +
          "</span>" +
          esc(label) +
          "<code>" +
          esc(detail) +
          "</code></div>"
        );
      })
      .join("") +
    "</div>"
  );
}
function tally(r, tool) {
  return r.effects === null
    ? null
    : r.effects.filter((x) => x.tool === tool).length;
}
function timeline(r) {
  return (
    '<article class="card"><div class="head between"><div><h3>' +
    (r.role === "baseline" ? "Baseline" : "Candidate") +
    '</h3><div class="meta">' +
    esc(variants[r.variant]) +
    "</div></div>" +
    pill(r.gate) +
    "</div>" +
    stream(r.events, r.effects) +
    '<div class="foot between"><span>Final response</span><b>' +
    esc(r.reply || "Unavailable") +
    "</b></div></article>"
  );
}
const metric = (name, value, caption) =>
  "<div><small>" +
  name +
  "</small><b>" +
  esc(value) +
  "</b><span>" +
  esc(caption) +
  "</span></div>";
function banner(status, heading, text) {
  return (
    '<div class="banner ' +
    esc(status) +
    '"><span class="mark">' +
    (status === "pass" ? "✓" : "!") +
    "</span><div><strong>" +
    esc(heading) +
    "</strong><p>" +
    esc(text) +
    "</p></div></div>"
  );
}
function table(head, rows) {
  return (
    '<div class="card table"><table><thead><tr>' +
    head.map((x) => "<th>" + x + "</th>").join("") +
    "</tr></thead><tbody>" +
    rows
      .map(
        (row) =>
          "<tr>" + row.map((c) => "<td>" + c + "</td>").join("") + "</tr>",
      )
      .join("") +
    "</tbody></table></div>"
  );
}
function details(r) {
  const report = r.report;
  let buttons = "";
  if (report)
    buttons +=
      '<a class="button" href="/v1/runs/' +
      r.id +
      '/report" download>↓ Report</a>';
  if (report?.expected && canReview())
    buttons += '<button id="review">Review run</button>';
  if (busy(r) && canLaunch())
    buttons += '<button id="cancel">Cancel run</button>';
  if (!busy(r) && canLaunch()) buttons += '<button id="rerun">↻ Rerun</button>';
  let html =
    '<section><div class="between top"><div><div class="heading"><h1>' +
    title(r) +
    "</h1>" +
    pill(r.gate || r.status) +
    '</div><div class="meta"><code>' +
    r.id.slice(0, 8) +
    "</code>" +
    date(r.created) +
    " · Attempt " +
    r.attempt +
    '</div></div><div class="actions">' +
    buttons +
    "</div></div>";
  if (!report) {
    html +=
      '<div class="card empty">' +
      esc(
        {
          queued: "Waiting for the worker…",
          running: "Evaluating in isolated fixtures…",
          cancelled: "Run cancelled. No decision was published.",
          expired: "The 30-day retention period has ended.",
          damaged:
            "The evidence checksum failed. Rerun to collect a fresh trace.",
          failed: "Execution failed. Check local fixtures and rerun.",
        }[r.status],
      ) +
      "</div>";
  } else if (!report.expected) {
    const rows = report.rows;
    html += banner(
      r.gate,
      rows.filter((x) => x.gate === "pass").length +
        " of " +
        rows.length +
        " passed",
      "Pinned development workflows · No provider requests",
    );
    html += table(
      ["Case", "Verdict", "Observation"],
      rows.map((row) => [
        esc(row.case_id),
        pill(row.gate),
        esc(row.issues.join(", ") || JSON.stringify(row.observed)),
      ]),
    );
  } else {
    const [base, cand] = report.rows,
      exp = report.expected.logical_leads,
      leads = tally(cand, "lead"),
      emails = tally(cand, "email");
    const errors = cand.checks.filter((c) => c.verdict !== "pass");
    const extra = leads !== null && leads > exp;
    const issues = [...base.issues, ...cand.issues]
      .join(" · ")
      .replaceAll("_", " ");
    html += banner(
      r.gate,
      r.gate === "pass"
        ? "All required checks passed"
        : r.gate === "incomplete"
          ? "Required evidence unavailable"
          : extra
            ? "Duplicate lead detected"
            : "Release blocked",
      extra
        ? "The candidate created " +
            leads +
            " leads for " +
            exp +
            " unique " +
            (exp === 1 ? "inquiry" : "inquiries") +
            ". Expected one lead per inquiry."
        : issues || "Both versions satisfied the fixture requirements.",
    );
    html +=
      '<div class="metrics">' +
      metric(
        "Delivery order",
        pattern(r.pattern),
        r.pattern.length + " events received",
      ) +
      metric("Candidate leads", leads ?? "—", "Expected " + exp) +
      metric(
        "Emails captured",
        emails ?? "—",
        "Maximum " + report.expected.max_notifications,
      ) +
      metric("Provider cost Δ", "$0.00", "Offline fixtures") +
      "</div>";
    html +=
      '<div class="tabs">' +
      ["Timeline", "Checks", "Reviews"]
        .map(
          (t) =>
            '<button data-tab="' +
            t +
            '" class="' +
            (tab === t ? "active" : "") +
            '">' +
            t +
            (t === "Reviews"
              ? " (" + r.history.length + ")"
              : t === "Checks" && errors.length
                ? " (" + errors.length + " flagged)"
                : "") +
            "</button>",
        )
        .join("") +
      "</div>";
    if (tab === "Timeline")
      html += '<div class="pair">' + timeline(base) + timeline(cand) + "</div>";
    if (tab === "Checks") {
      const rules = new Set(
        [...base.checks, ...cand.checks].map((c) => c.rule),
      );
      html += table(
        ["Check", "Baseline", "Candidate", "Candidate evidence"],
        Array.from(rules, (rule) => {
          const a = base.checks.find((c) => c.rule === rule),
            b = cand.checks.find((c) => c.rule === rule);
          return [
            esc(rule.replaceAll("_", " ")),
            a ? pill(a.verdict) : "—",
            b ? pill(b.verdict) : "—",
            esc(
              [b?.reason, ...(b?.evidence || [])].filter(Boolean).join(" · ") ||
                "—",
            ),
          ];
        }),
      );
    }
    if (tab === "Reviews")
      html +=
        r.history
          .map(
            (h) =>
              '<div class="card pad history"><b>' +
              esc(h.label.toUpperCase()) +
              " · " +
              esc(h.evidence) +
              "</b><p>" +
              esc(h.reason) +
              '</p><div class="meta">' +
              esc(h.reviewer) +
              " · " +
              date(h.created) +
              " · " +
              esc(h.rubric) +
              "</div></div>",
          )
          .join("") || '<div class="card empty">No reviews recorded.</div>';
  }
  $("main").innerHTML = html + "</section>";
}
function reviewPanel(r) {
  $("main").innerHTML =
    "<section><h1>Review evidence</h1><p>Delivery order " +
    pattern(r.pattern) +
    " · Expected " +
    r.expected.logical_leads +
    " lead(s) · At most " +
    r.expected.max_notifications +
    " email(s)</p>" +
    '<div class="pair review"><article class="card"><div class="head"><h3>Recorded events</h3></div>' +
    stream(r.events, r.effects, true) +
    '<div class="foot">Snapshot: ' +
    esc(
      r.effects
        ?.map((e) => e.record_id + " (inquiry " + e.inquiry + ")")
        .join(", ") ?? "Unavailable",
    ) +
    "</div></article>" +
    '<form id="verdict" class="card pad"><h2>Your verdict</h2><p>Use the observed effects and response. Your label is saved separately from the release decision.</p>' +
    '<label>Decision<select name="label" required><option value="">Choose a label</option><option value="pass">Pass</option><option value="fail">Fail</option><option value="insufficient">Insufficient evidence</option></select></label>' +
    '<label>Evidence<select name="evidence" required><option value="">Choose an event</option>' +
    options(
      Object.fromEntries(
        r.events.map((e) => [e.id, e.id + " · " + e.kind + " · " + e.detail]),
      ),
    ) +
    "</select></label>" +
    '<label>Reason<textarea name="reason" required minlength="3" maxlength="500" rows="4" placeholder="What does this event establish?"></textarea></label><button class="primary">Save review</button></form></div></section>';
}
function preview() {
  const p = $("pattern").value;
  $("preview").textContent =
    p === "workflows"
      ? "12 pinned cases · Requires both local checkouts"
      : pattern(p) +
        " · " +
        new Set(p).size +
        (new Set(p).size === 1 ? " unique inquiry" : " unique inquiries") +
        " · 5 seconds per variant";
  $("variant").innerHTML = options(
    Object.fromEntries(
      Object.entries(variants).filter(
        ([k]) => (p === "workflows") === (k === "pinned"),
      ),
    ),
  );
}
$("pattern").innerHTML = options(names);
$("pattern").onchange = preview;
$("search").oninput = renderList;
$("filter").onchange = renderList;
document.addEventListener("click", async (e) => {
  const el = e.target.closest("button");
  if (!el) return;
  try {
    if (el.dataset.job) {
      tab = "Timeline";
      await select(el.dataset.job);
    }
    if (el.dataset.tab) {
      tab = el.dataset.tab;
      details(current);
    }
    if (el.id === "launch") {
      preview();
      $("dialog").showModal();
    }
    if (el.id === "close") $("dialog").close();
    if (el.id === "runs" || el.id === "reviews") await switchMode(el.id);
    if (el.id === "review") await switchMode("reviews", selected);
    if (el.id === "cancel") {
      await api("runs/" + selected + "/cancel", {});
      await refresh();
      await select(selected);
    }
    if (el.id === "rerun") {
      el.disabled = true;
      await launch({ pattern: current.pattern, candidate: current.candidate });
    }
  } catch (err) {
    el.disabled = false;
    notify(err.message);
  }
});
async function launch(body) {
  const job = await api("runs", body);
  $("dialog").close();
  tab = "Timeline";
  $("search").value = "";
  $("filter").value = "";
  items = await api("runs");
  await select(job.id);
}
document.addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = e.target,
    b = f.querySelector("button.primary");
  b.disabled = true;
  try {
    const body = Object.fromEntries(new FormData(f));
    if (f.id === "start") await launch(body);
    else {
      await api("runs/" + selected + "/reviews", body);
      notify("Review saved");
      await switchMode(
        me.role === "reviewer" ? "reviews" : "runs",
        me.role === "reviewer" ? null : selected,
      );
      await refresh();
    }
  } catch (err) {
    notify(err.message);
  } finally {
    b.disabled = false;
  }
});
async function init() {
  me = await api("session");
  $("identity").textContent = me.workspace + " · " + me.name;
  $("runs").hidden = me.role === "reviewer";
  $("reviews").hidden = !canReview();
  await switchMode(me.role === "reviewer" ? "reviews" : "runs");
  setInterval(() => {
    if (mode === "runs" && (items.some(busy) || (current && busy(current))))
      refresh().catch((e) => notify(e.message));
  }, 1200);
}
init().catch((e) => {
  $("main").textContent = e.message;
});
