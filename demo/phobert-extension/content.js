console.log("Tiki ABSA Analyzer v1.0 loaded");

const API_URL = "https://hius04-phobert-absa-server.hf.space/predict";
const ASPECTS = ["PRICE", "QUALITY", "DELIVERY", "PACKAGING", "SERVICE", "AUTHENTICITY"];
const ASPECT_VI = {
  PRICE: "Giá", QUALITY: "Chất lượng", DELIVERY: "Giao hàng",
  PACKAGING: "Đóng gói", SERVICE: "Dịch vụ", AUTHENTICITY: "Hàng thật"
};
const LABEL_EMOJI = { POS: "😊", NEG: "😟", NEU: "😐", NONE: "—" };
const LABEL_VI    = { POS: "Tích cực", NEG: "Tiêu cực", NEU: "Trung tính", NONE: "Không đề cập" };

let abortControllers = [];
let paused = false;
let currentPage = 1;
let totalPages = null;
let total = 0;
let allResults = [];   // [{text, aspects: {PRICE:{label,confidence}, ...}}]

// ====================== ASPECT SUMMARY ======================
function aspectSummary() {
  const summary = {};
  ASPECTS.forEach(asp => {
    summary[asp] = { POS: 0, NEG: 0, NEU: 0, NONE: 0 };
  });
  allResults.forEach(r => {
    ASPECTS.forEach(asp => {
      const lbl = r.aspects[asp]?.label || "NONE";
      summary[asp][lbl]++;
    });
  });
  return summary;
}

// ====================== MAIN PANEL ======================
function createMainPanel() {
  if (document.getElementById("tiki-main-panel")) return;
  const panel = document.createElement("div");
  panel.id = "tiki-main-panel";
  panel.innerHTML = `
    <div id="sentiment-status" style="font-weight:bold;margin-bottom:8px;display:flex;align-items:center;gap:6px;">
      <div id="loading-spinner" class="spinner" style="display:none;width:14px;height:14px;border:2px solid #ccc;border-top-color:#007bff;border-radius:50%;animation:spin 0.8s linear infinite;"></div>
      <span>Chưa bắt đầu</span>
    </div>
    <div id="aspect-bars"></div>
    <div id="sentiment-stats" style="margin-top:6px;font-size:12px;color:#555;"></div>
    <div style="display:flex;gap:6px;margin-top:8px;">
      <button id="open-progress" style="flex:1;background:#007bff;color:white;border:none;padding:6px;border-radius:6px;cursor:pointer;">📊 Xem chi tiết</button>
      <button id="pause-analysis" style="flex:1;background:#ffc107;color:black;border:none;padding:6px;border-radius:6px;cursor:pointer;">⏸ Tạm dừng</button>
    </div>
  `;
  Object.assign(panel.style, {
    position: "fixed", top: "80px", right: "20px",
    background: "white", border: "1px solid #ccc", borderRadius: "8px",
    boxShadow: "0 2px 8px rgba(0,0,0,0.15)", padding: "12px",
    width: "340px", zIndex: "9999", fontFamily: "Arial, sans-serif",
  });
  document.body.appendChild(panel);
  document.getElementById("open-progress").onclick = () =>
    (document.getElementById("tiki-detail-panel").style.display = "block");
  document.getElementById("pause-analysis").onclick = pauseAnalysis;
}

function updateMainPanel(statusText, summary, progress, isLoading = false) {
  const status  = document.querySelector("#sentiment-status span");
  const spinner = document.getElementById("loading-spinner");
  const bars    = document.getElementById("aspect-bars");
  const stats   = document.getElementById("sentiment-stats");
  if (!status) return;
  spinner.style.display = isLoading ? "inline-block" : "none";
  status.textContent = statusText;

  const n = allResults.length;
  bars.innerHTML = ASPECTS.map(asp => {
    const s = summary[asp];
    const total = s.POS + s.NEG + s.NEU + s.NONE;
    if (total === 0) return `<div style="font-size:12px;margin:2px 0;">${ASPECT_VI[asp]}: —</div>`;
    const nonNone = s.POS + s.NEG + s.NEU;
    if (nonNone === 0) return `<div style="font-size:12px;margin:2px 0;">${ASPECT_VI[asp]}: không đề cập</div>`;
    const posPct = (s.POS / nonNone * 100).toFixed(0);
    const negPct = (s.NEG / nonNone * 100).toFixed(0);
    const neuPct = (s.NEU / nonNone * 100).toFixed(0);
    return `
      <div style="margin:3px 0;">
        <div style="font-size:11px;font-weight:bold;margin-bottom:1px;">${ASPECT_VI[asp]} — ${LABEL_EMOJI.POS}${posPct}% ${LABEL_EMOJI.NEG}${negPct}% ${LABEL_EMOJI.NEU}${neuPct}%</div>
        <div style="display:flex;height:8px;border-radius:4px;overflow:hidden;">
          <div style="flex:${s.POS};background:#2ca02c;"></div>
          <div style="flex:${s.NEU};background:#ffbf00;"></div>
          <div style="flex:${s.NEG};background:#d62728;"></div>
        </div>
      </div>`;
  }).join("");
  stats.textContent = `Đã phân tích: ${n} review — Tiến trình: ${progress}%`;
}

// ====================== DETAIL PANEL ======================
function createDetailPanel() {
  if (document.getElementById("tiki-detail-panel")) return;
  const panel = document.createElement("div");
  panel.id = "tiki-detail-panel";
  panel.style.display = "none";
  panel.innerHTML = `
    <div style="font-weight:bold;font-size:16px;margin-bottom:6px;">📋 Chi tiết theo khía cạnh</div>
    <div id="progress-info" style="font-size:13px;margin-bottom:4px;">Chuẩn bị...</div>
    <div style="background:#eee;width:100%;height:8px;border-radius:4px;margin-bottom:8px;">
      <div id="progress-bar" style="height:8px;width:0%;background:#007bff;border-radius:4px;transition:width 0.3s;"></div>
    </div>
    <div id="aspect-tabs" style="display:flex;flex-wrap:wrap;gap:4px;margin-bottom:6px;">
      ${ASPECTS.map(asp => `<button class="asp-tab" data-asp="${asp}">${ASPECT_VI[asp]}</button>`).join("")}
    </div>
    <div style="display:flex;gap:6px;margin-bottom:8px;align-items:center;">
      <span style="font-size:12px;color:#555;">Lọc:</span>
      <select id="sort-filter" style="font-size:12px;padding:2px 6px;border-radius:4px;border:1px solid #ccc;">
        <option value="ALL">Tất cả</option>
        <option value="POS">😊 Tích cực</option>
        <option value="NEG">😟 Tiêu cực</option>
        <option value="NEU">😐 Trung tính</option>
      </select>
      <select id="sort-order" style="font-size:12px;padding:2px 6px;border-radius:4px;border:1px solid #ccc;">
        <option value="CONF_DESC">Độ tin cậy ↓</option>
        <option value="CONF_ASC">Độ tin cậy ↑</option>
        <option value="NEWEST">Mới nhất</option>
      </select>
    </div>
    <div id="aspect-detail-content" style="max-height:340px;overflow-y:auto;font-size:13px;line-height:1.5;"></div>
    <button id="close-detail" style="margin-top:8px;width:100%;background:#ccc;border:none;border-radius:6px;padding:8px;cursor:pointer;">Đóng</button>
  `;
  Object.assign(panel.style, {
    position: "fixed", top: "80px", right: "370px",
    background: "white", border: "1px solid #ccc", borderRadius: "10px",
    boxShadow: "0 2px 8px rgba(0,0,0,0.2)", padding: "14px",
    width: "380px", zIndex: "9999", fontFamily: "Arial, sans-serif",
  });
  document.body.appendChild(panel);
  document.getElementById("close-detail").onclick = () => (panel.style.display = "none");

  let activeAsp = ASPECTS[0];
  document.querySelectorAll(".asp-tab").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".asp-tab").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      activeAsp = btn.dataset.asp;
      renderAspectReviews(activeAsp);
    });
  });
  document.querySelector(`.asp-tab[data-asp="${ASPECTS[0]}"]`).classList.add("active");

  // Filter/sort change → re-render
  ["sort-filter","sort-order"].forEach(id => {
    document.getElementById(id).addEventListener("change", () => {
      const active = document.querySelector(".asp-tab.active");
      if (active) renderAspectReviews(active.dataset.asp);
    });
  });
}

function renderAspectReviews(asp) {
  const container = document.getElementById("aspect-detail-content");
  if (!container) return;

  const filterEl = document.getElementById("sort-filter");
  const orderEl  = document.getElementById("sort-order");
  const filterVal = filterEl ? filterEl.value : "ALL";
  const orderVal  = orderEl  ? orderEl.value  : "CONF_DESC";

  let reviews = allResults.filter(r => r.aspects[asp]?.label !== "NONE");
  if (filterVal !== "ALL") reviews = reviews.filter(r => r.aspects[asp]?.label === filterVal);

  if (orderVal === "CONF_DESC") reviews.sort((a,b) => b.aspects[asp].confidence - a.aspects[asp].confidence);
  else if (orderVal === "CONF_ASC") reviews.sort((a,b) => a.aspects[asp].confidence - b.aspects[asp].confidence);
  // NEWEST = natural order (already newest last), reverse
  else if (orderVal === "NEWEST") reviews = reviews.slice().reverse();

  reviews = reviews.slice(0, 100);

  if (reviews.length === 0) {
    container.innerHTML = `<div style="color:#888;padding:8px;">Chưa có review nào phù hợp.</div>`;
    return;
  }
  container.innerHTML = reviews.map(r => {
    const lbl  = r.aspects[asp].label;
    const conf = r.aspects[asp].confidence;
    const bg   = lbl === "POS" ? "#e7f9ee" : lbl === "NEG" ? "#fde6e6" : "#f4f4f4";
    const border = lbl === "POS" ? "#2ca02c" : lbl === "NEG" ? "#d62728" : "#aaa";
    return `
      <div style="background:${bg};border:1px solid ${border};border-radius:6px;padding:8px;margin-bottom:6px;">
        <div style="font-weight:bold;margin-bottom:3px;">${LABEL_EMOJI[lbl]} ${LABEL_VI[lbl]} (${(conf*100).toFixed(1)}%)</div>
        <div>${r.text}</div>
      </div>`;
  }).join("");
}

function updateDetailPanel(progress, total) {
  const bar  = document.getElementById("progress-bar");
  const info = document.getElementById("progress-info");
  if (!bar) return;
  const pct = Math.min((progress / total) * 100, 100).toFixed(1);
  bar.style.width = `${pct}%`;
  info.textContent = `Đã xử lý ${progress}/${total} review (${pct}%)`;
  // Re-render active tab
  const active = document.querySelector(".asp-tab.active");
  if (active) renderAspectReviews(active.dataset.asp);
}

// ====================== CORE FLOW ======================
async function sendReviews(resume = false) {
  if (!resume) {
    paused = false; allResults = []; currentPage = 1; totalPages = null; total = 0; abortControllers = [];
  } else {
    paused = false;
  }

  createMainPanel();
  createDetailPanel();
  const emptySummary = Object.fromEntries(ASPECTS.map(a => [a, {POS:0,NEG:0,NEU:0,NONE:0}]));
  updateMainPanel(resume ? "Tiếp tục..." : "Đang chuẩn bị...", emptySummary, 0, true);
  setPauseMode("pause");

  const limit = 20;
  const productData = window.__NEXT_DATA__?.props?.pageProps?.product || {};
  const urlProductId = (() => { const m = window.location.href.match(/p(\d+)\.html/); return m ? m[1] : null; })();
  const productId = urlProductId || productData?.id;
  const spid      = productData?.current_seller?.sku || productData?.current_seller?.product_id || productData?.id || "";
  const seller_id = productData?.current_seller?.id || 1;

  if (!productId) { alert("Không tìm thấy product_id!"); return; }

  if (!resume || totalPages == null) {
    const firstData = await fetch(`https://tiki.vn/api/v2/reviews?product_id=${productId}&spid=${spid}&seller_id=${seller_id}&limit=${limit}&page=1`).then(r => r.json());
    total = Number(firstData?.paging?.total ?? 0);
    if (!total) { alert("Không có review!"); return; }
    totalPages = Math.ceil(total / limit);
  }

  async function processBatch(pages) {
    if (paused) return;
    const reviews = [];
    await Promise.allSettled(pages.map(p => {
      const ctrl = new AbortController();
      abortControllers.push(ctrl);
      return fetch(`https://tiki.vn/api/v2/reviews?product_id=${productId}&spid=${spid}&seller_id=${seller_id}&limit=${limit}&page=${p}`, { signal: ctrl.signal })
        .then(r => r.ok ? r.json() : null)
        .then(d => d?.data?.map(x => x.content).filter(Boolean).forEach(t => reviews.push(t)))
        .catch(() => {});
    }));
    if (paused) return;

    await Promise.allSettled(reviews.map(text => {
      const ctrl = new AbortController();
      abortControllers.push(ctrl);
      return fetch(API_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
        signal: ctrl.signal,
      })
        .then(r => r.json())
        .then(d => {
          if (d.aspects) allResults.push({ text, aspects: d.aspects });
        })
        .catch(() => {});
    }));

    const summary = aspectSummary();
    const pct = Math.min((allResults.length / total * 100), 100).toFixed(1);
    updateMainPanel("Đang phân tích...", summary, pct, true);
    updateDetailPanel(allResults.length, total);
  }

  const BATCH = 5;
  for (; currentPage <= totalPages && !paused;) {
    const batch = Array.from({ length: BATCH }, (_, i) => currentPage + i).filter(p => p <= totalPages);
    await processBatch(batch);
    if (!paused) currentPage += BATCH;
  }

  const summary = aspectSummary();
  const pct = Math.min((allResults.length / total * 100), 100).toFixed(1);
  if (paused) {
    updateMainPanel("⏸ Đã tạm dừng", summary, pct, false);
    setPauseMode("resume");
  } else {
    updateMainPanel("✅ Hoàn tất!", summary, 100, false);
    updateDetailPanel(total, total);
    setPauseMode("pause");
  }
}

function pauseAnalysis() {
  if (paused) { paused = false; setPauseMode("pause"); sendReviews(true); return; }
  paused = true;
  abortControllers.forEach(c => c.abort());
  abortControllers = [];
  const summary = aspectSummary();
  const pct = Math.min((allResults.length / total * 100), 100).toFixed(1);
  updateMainPanel("⏸ Đã tạm dừng", summary, pct, false);
  setPauseMode("resume");
}

function setPauseMode(mode) {
  const btn = document.getElementById("pause-analysis");
  if (!btn) return;
  if (mode === "resume") { btn.textContent = "▶ Tiếp tục"; btn.style.background = "#28a745"; btn.style.color = "white"; }
  else { btn.textContent = "⏸ Tạm dừng"; btn.style.background = "#ffc107"; btn.style.color = "black"; }
}

// ====================== INJECT BUTTON ======================
function injectButton() {
  if (document.getElementById("tiki-analyze-btn")) return;
  const btn = document.createElement("button");
  btn.id = "tiki-analyze-btn";
  btn.innerText = "📊 Phân tích ABSA";
  btn.style.cssText = `
    position:fixed;bottom:20px;right:20px;
    background:#007bff;color:white;border:none;border-radius:8px;
    padding:10px 16px;z-index:9999;font-size:15px;cursor:pointer;
    box-shadow:0 2px 8px rgba(0,0,0,0.3);
  `;
  btn.onclick = () => sendReviews(false);
  document.body.appendChild(btn);
}
injectButton();

window.addEventListener("beforeunload", () => { paused = true; abortControllers.forEach(c => c.abort()); });

// ====================== STYLES ======================
const style = document.createElement("style");
style.innerHTML = `
@keyframes spin { from { transform:rotate(0deg); } to { transform:rotate(360deg); } }
.asp-tab { border:none;background:#eee;border-radius:4px;padding:4px 8px;cursor:pointer;font-size:12px;font-weight:bold; }
.asp-tab.active { background:#007bff;color:white; }
`;
document.head.appendChild(style);
