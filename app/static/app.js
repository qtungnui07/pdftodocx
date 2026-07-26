"use strict";

// ===== Phần tử giao diện =====
const setupView = document.getElementById("setup-view");
const progressView = document.getElementById("progress-view");
const doneView = document.getElementById("done-view");

const dropzone = document.getElementById("dropzone");
const fileInput = document.getElementById("file-input");
const fileList = document.getElementById("file-list");
const convertBtn = document.getElementById("convert-btn");
const progressFill = document.getElementById("progress-fill");
const progressText = document.getElementById("progress-text");
const progressSteps = document.getElementById("progress-steps");
const errorBox = document.getElementById("error-box");
const downloadBtn = document.getElementById("download-btn");
const doneFilename = document.getElementById("done-filename");
const againBtn = document.getElementById("again-btn");
const keyBanner = document.getElementById("key-banner");
const historySection = document.getElementById("history-section");
const historyList = document.getElementById("history-list");
const clearHistoryBtn = document.getElementById("clear-history");

const ALLOWED = [".pdf", ".png", ".jpg", ".jpeg", ".webp"];
const HISTORY_KEY = "pdf2docx_history";
let selectedFiles = [];
let pollTimer = null;

// ===== Tiện ích =====
function extOf(name) {
  const idx = name.lastIndexOf(".");
  return idx === -1 ? "" : name.slice(idx).toLowerCase();
}

function humanSize(bytes) {
  if (bytes > 1024 * 1024) return (bytes / 1024 / 1024).toFixed(1) + " MB";
  return Math.max(1, Math.round(bytes / 1024)) + " KB";
}

function showError(message) {
  errorBox.textContent = "⚠️ " + message;
  errorBox.classList.remove("hidden");
}

function clearError() {
  errorBox.classList.add("hidden");
  errorBox.textContent = "";
}

function showView(view) {
  for (const v of [setupView, progressView, doneView]) {
    v.classList.toggle("hidden", v !== view);
  }
}

// ===== Kiểm tra cấu hình máy chủ =====
fetch("/health")
  .then((r) => r.json())
  .then((h) => {
    if (!h.gemini_configured) keyBanner.classList.remove("hidden");
  })
  .catch(() => {});

// ===== Chọn file =====
function setFiles(files) {
  clearError();
  const list = Array.from(files).filter((f) => ALLOWED.includes(extOf(f.name)));
  if (list.length === 0) {
    showError("Chỉ hỗ trợ file PDF hoặc ảnh PNG, JPG, JPEG, WEBP.");
    return;
  }
  const hasPdf = list.some((f) => extOf(f.name) === ".pdf");
  if (hasPdf && list.length > 1) {
    showError("Thầy cô chỉ chọn MỘT file PDF, hoặc nhiều ảnh (không trộn lẫn).");
    return;
  }
  selectedFiles = list;
  renderFileList();
}

function renderFileList() {
  fileList.innerHTML = "";
  selectedFiles.forEach((f, index) => {
    const li = document.createElement("li");
    const icon = document.createElement("span");
    icon.textContent = extOf(f.name) === ".pdf" ? "📕" : "🖼️";
    const name = document.createElement("span");
    name.className = "fname";
    name.textContent = f.name;
    const size = document.createElement("span");
    size.className = "size";
    size.textContent = humanSize(f.size);
    const remove = document.createElement("button");
    remove.className = "remove";
    remove.textContent = "✕";
    remove.title = "Bỏ file này";
    remove.addEventListener("click", () => {
      selectedFiles.splice(index, 1);
      renderFileList();
    });
    li.append(icon, name, size, remove);
    fileList.appendChild(li);
  });
  convertBtn.disabled = selectedFiles.length === 0;
}

dropzone.addEventListener("click", () => fileInput.click());
dropzone.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    fileInput.click();
  }
});
fileInput.addEventListener("change", () => {
  setFiles(fileInput.files);
  fileInput.value = "";
});

for (const evt of ["dragover", "dragenter"]) {
  dropzone.addEventListener(evt, (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  });
}
for (const evt of ["dragleave", "drop"]) {
  dropzone.addEventListener(evt, (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
  });
}
dropzone.addEventListener("drop", (e) => setFiles(e.dataTransfer.files));

// ===== Tiến trình =====
function stepFromProgress(p) {
  if (p < 6) return "upload";
  if (p < 16) return "render";
  if (p < 88) return "analyze";
  return "build";
}

function setProgress(percent, text) {
  progressFill.style.width = percent + "%";
  progressText.textContent = text + " (" + percent + "%)";
  const current = stepFromProgress(percent);
  const order = ["upload", "render", "analyze", "build"];
  const currentIdx = order.indexOf(current);
  for (const li of progressSteps.children) {
    const idx = order.indexOf(li.dataset.step);
    li.classList.toggle("done", idx < currentIdx);
    li.classList.toggle("active", idx === currentIdx);
  }
}

async function poll(jobId, displayName) {
  try {
    const res = await fetch(`/api/jobs/${jobId}`);
    if (!res.ok) throw new Error("poll failed");
    const job = await res.json();
    setProgress(job.progress, job.current_step);

    if (job.status === "completed") {
      downloadBtn.href = job.download_url;
      doneFilename.textContent = displayName;
      showView(doneView);
      addHistory(displayName, job.download_url);
      return;
    }
    if (job.status === "failed") {
      showView(setupView);
      showError(job.error || "Xử lý thất bại. Thầy cô vui lòng thử lại.");
      return;
    }
    pollTimer = setTimeout(() => poll(jobId, displayName), 1500);
  } catch (err) {
    showView(setupView);
    showError("Mất kết nối với máy chủ. Vui lòng kiểm tra và thử lại.");
  }
}

// ===== Gửi yêu cầu chuyển đổi =====
convertBtn.addEventListener("click", async () => {
  if (selectedFiles.length === 0) return;
  clearError();
  clearTimeout(pollTimer);

  const layout = document.querySelector('input[name="layout"]:checked').value;
  const form = new FormData();
  for (const f of selectedFiles) form.append("files", f);
  form.append("keep_page_breaks", layout === "original");
  form.append("compact", layout === "compact");
  form.append("preserve_images", document.getElementById("preserve-images").checked);
  form.append("debug_json", document.getElementById("debug-json").checked);
  form.append("use_pdf_text_layer", document.getElementById("use-text-layer").checked);
  form.append("gemini_model", document.getElementById("model").value);

  showView(progressView);
  setProgress(2, "Đang tải file lên");

  const displayName =
    selectedFiles.length === 1
      ? selectedFiles[0].name.replace(/\.[^.]+$/, "") + ".docx"
      : `${selectedFiles.length} ảnh → tài liệu.docx`;

  try {
    const res = await fetch("/api/convert", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Tải file lên thất bại.");
    setProgress(4, "Đã đưa vào hàng đợi");
    poll(data.job_id, displayName);
  } catch (err) {
    showView(setupView);
    showError(err.message || "Có lỗi xảy ra khi tải file lên.");
  }
});

// ===== Hoàn thành / làm lại =====
againBtn.addEventListener("click", () => {
  selectedFiles = [];
  renderFileList();
  clearError();
  showView(setupView);
});

// ===== Lịch sử (lưu trên máy của thầy cô, không gửi đi đâu) =====
function loadHistory() {
  try {
    return JSON.parse(localStorage.getItem(HISTORY_KEY)) || [];
  } catch {
    return [];
  }
}

function addHistory(name, url) {
  const items = loadHistory();
  items.unshift({ name, url, time: Date.now() });
  localStorage.setItem(HISTORY_KEY, JSON.stringify(items.slice(0, 10)));
  renderHistory();
}

function renderHistory() {
  const items = loadHistory();
  historySection.classList.toggle("hidden", items.length === 0);
  historyList.innerHTML = "";
  for (const item of items) {
    const li = document.createElement("li");
    const name = document.createElement("span");
    name.className = "fname";
    name.textContent = "📝 " + item.name;
    const time = document.createElement("span");
    time.className = "time";
    time.textContent = new Date(item.time).toLocaleString("vi-VN");
    const link = document.createElement("a");
    link.href = item.url;
    link.textContent = "Tải lại";
    link.setAttribute("download", "");
    li.append(name, time, link);
    historyList.appendChild(li);
  }
}

clearHistoryBtn.addEventListener("click", () => {
  localStorage.removeItem(HISTORY_KEY);
  renderHistory();
});

renderHistory();
