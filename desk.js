"use strict";
const $ = id => document.getElementById(id);
const amount = cents => cents == null ? "—" : new Intl.NumberFormat("en-CA", {
  style: "currency", currency: "CAD"
}).format(cents / 100);
const esc = s => String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");

const preview = $("sample-data");
let rows = [], token, filter = "all", active, confirming = null;
const isOpen = row => !row.event && row.reason !== "Matched";
const labels = {"Request correction":"Correction requested","Hold for review":"On hold",
                "Escalate":"Escalated","Mark reviewed":"Reviewed"};

function priceLine(title, billed, expected) {
  const gap = expected == null ? null : billed - expected;
  const variance = (gap > 0 ? "+" : "") + amount(gap);
  return `<tr><td>${title}</td><td>${amount(billed)}</td><td>${amount(expected)}</td>
          <td class="${gap ? "diff" : ""}">${variance}</td></tr>`;
}

function evidence(r) {
  if (!r.proof) return `<div class="proof"><strong>${esc(r.reason)}</strong>
    <p>Unable to verify this shipment. Hold the invoice until a single matching order and receipt are available.</p></div>`;
  const {arrival, departure, receipt} = r.proof;
  const free = Math.min(r.free, r.minutes), paid = r.blocks * 30;
  const rest = r.minutes - free - paid;
  return `<div class="proof"><div class="pair"><strong>Dock time · ${r.minutes} min</strong>
    <span class="id">RECEIPT ${esc(receipt)}</span></div>
    <div class="strip" aria-hidden="true">${[free,paid,rest].map((m,i) => m ?
      '<span class="'+(i===1?'bill':'')+'">'+m+'</span>' : '').join('')}</div>
    <div class="pair sub"><span>${arrival.slice(-5)} in</span><span>${departure.slice(-5)} out</span></div>
    <p>${r.free} minutes free, then ${amount(Number(r.terms.hour_cents))} per hour in completed 30-minute blocks.
    <b>${paid} billable minutes.</b></p></div>`;
}

function controls(r) {
  if (r.event) return `<div class="done"><b>${labels[r.event.action]}</b> · ${esc(r.event.recorded)} UTC<br>
    ${preview ? "Saved until you reset the demo." : "Recorded locally."} No message or payment sent.</div>`;
  if (confirming) return `${confirming === "Request correction" && r.draft ?
    `<div class="proof" id="draft"><strong>Correction draft</strong><p>${esc(r.draft)}</p></div>` : ""}
    <div class="actions"><span>Record this decision?</span>
    <button id="cancel">Cancel</button><button class="primary" id="commit">Confirm</button></div>
    <p class="hint">${confirming} · Invoice ${esc(r.ref)} · ${preview ? "Demo only" : "Local ledger only"}</p>`;
  return `<div class="actions"><button id="escalate">Escalate</button>
    <button class="primary" id="resolve">${r.action}</button></div>`;
}

function render() {
  const open = rows.filter(isOpen);
  const stats = [["Invoices", rows.length],["Open exceptions",open.length],
    ["Flagged excess",amount(open.reduce((n,r)=>n+Math.max(0,r.delta||0),0))]];
  $("stats").innerHTML = stats.map(([k,v])=>`<div><span>${k}</span><b>${v}</b></div>`).join("");
  document.querySelectorAll("nav button").forEach(b=>b.setAttribute("aria-pressed",b.dataset.filter===filter));
  const visible = rows.filter(r=>filter==="all" || (filter==="open" ? isOpen(r) : r.event));
  const r = visible.find(row=>row.ref===active) || visible[0];
  active = r?.ref;
  $("list").innerHTML = visible.map(x=>`<button class="row" aria-pressed="${x===r}">
    <span class="pair"><span>${esc(x.carrier)}</span><b>${amount(x.billed)}</b></span>
    <span class="pair"><span class="id">INV ${esc(x.ref)}</span>
    <span class="status ${isOpen(x)?"":"good"}">${esc(x.event ? labels[x.event.action] : x.reason)}</span></span></button>`).join("")
    || '<p class="empty">No invoices in this view.</p>';
  document.querySelectorAll(".row").forEach((b,i)=>b.onclick=()=>select(visible[i].ref));
  if (!r) {
    $("detail").textContent="Choose another queue to view invoices.";
    return;
  }
  $("detail").innerHTML = `<div class="pair"><span class="tag">INV ${esc(r.ref)} &nbsp;/&nbsp; PO ${esc(r.order)}</span>
    <span class="status ${r.reason==="Matched"?"good":""}">${esc(r.reason)}</span></div>
    <div class="intro"><h2>${esc(r.carrier)}</h2><p class="sub">${esc(r.lane)}</p></div>
    <table><thead><tr><th>Charge</th><th>Invoiced</th><th>Supported</th><th>Variance</th></tr></thead>
    <tbody>${priceLine("Linehaul",r.base,r.target)}${priceLine("Detention",r.wait,r.allowed)}</tbody>
    <tfoot>${priceLine("Total",r.billed,r.due)}</tfoot></table>
    ${evidence(r)}<p class="tag">CARRIER NOTE</p><p class="note">“${esc(r.note)}”</p>
    <p class="hint">Suggested team · <b>${esc(r.team)}</b> &nbsp; / &nbsp; Local classifier</p>${controls(r)}`;
  // Size the time bands from the same minute counts shown in the evidence.
  document.querySelectorAll(".strip span").forEach(s=>{
    s.style.flexGrow = Number(s.textContent);
    s.textContent = "";
  });
  if ($("resolve")) $("resolve").onclick=()=>{confirming=r.action;render()};
  if ($("escalate")) $("escalate").onclick=()=>{confirming="Escalate";render()};
  if ($("cancel")) $("cancel").onclick=()=>select(r.ref);
  if ($("commit")) $("commit").onclick=async()=>{
    if (preview) {
      r.event = {action:confirming, recorded:new Date().toISOString().slice(0,19).replace("T"," ")};
      select(r.ref);
      return;
    }
    $("commit").disabled=true;
    try {
      const result=await fetch("/decision",{method:"POST",headers:{"Content-Type":"application/json","X-Desk":token},
        body:JSON.stringify({ref:r.ref,version:r.version,action:confirming})});
      if (!result.ok) throw Error("Check current status before retrying.");
      confirming=null;
      await refresh();
    } catch {showError()}
  };
}

function select(ref){active=ref;confirming=null;render()}
function showError(){$("error").textContent="Could not verify the ledger. Reload to check the saved decision."}
async function refresh(){
  const result=await fetch("/desk");
  if (!result.ok) throw Error();
  ({rows,token}=await result.json());
  render();
}
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>{filter=b.dataset.filter;select(null)});
if (preview) {
  $("reset").onclick=()=>{
    rows=JSON.parse(preview.textContent);
    filter="all";
    select(null);
  };
  $("reset").click();
} else {
  refresh().catch(showError);
}
