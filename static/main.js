const uploadForm = document.getElementById("uploadForm");
const pdfFile = document.getElementById("pdfFile");
const uploadStatus = document.getElementById("uploadStatus");
const fileUploadArea = document.querySelector('.file-upload-area');

const queryForm = document.getElementById("queryForm");
const topicInput = document.getElementById("topic");
const countInput = document.getElementById("count");
const results = document.getElementById("results");
const clearBtn = document.getElementById("clearBtn");
const configStatus = document.getElementById("configStatus");
const chatForm = document.getElementById("chatForm");
const chatInput = document.getElementById("chatInput");
const chatMessages = document.getElementById("chatMessages");

let lastDocId = null;

// File upload drag and drop
fileUploadArea.addEventListener('dragover', (e) => {
  e.preventDefault();
  fileUploadArea.style.borderColor = '#3b82f6';
});

fileUploadArea.addEventListener('drop', (e) => {
  e.preventDefault();
  const files = e.dataTransfer.files;
  if (files.length > 0 && files[0].type === 'application/pdf') {
    pdfFile.files = files;
    document.querySelector('.upload-label').textContent = `Selected: ${files[0].name}`;
  }
});

pdfFile.addEventListener('change', (e) => {
  if (e.target.files.length > 0) {
    document.querySelector('.upload-label').textContent = `Selected: ${e.target.files[0].name}`;
  }
});

uploadForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!pdfFile.files[0]) return;

  const submitBtn = uploadForm.querySelector('button[type="submit"]');
  const originalText = submitBtn.innerHTML;
  submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Processing...';
  submitBtn.disabled = true;
  
  uploadStatus.textContent = "";
  uploadStatus.className = "status";

  try {
    const formData = new FormData();
    formData.append("file", pdfFile.files[0]);

    const res = await fetch("/upload", {
      method: "POST",
      body: formData,
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || res.statusText);
    }

    const data = await res.json();
    lastDocId = data.doc_id;
    uploadStatus.textContent = `✅ Document processed successfully! ID: ${lastDocId}`;
    uploadStatus.classList.add('ok');
  } catch (err) {
    console.error(err);
    uploadStatus.textContent = `❌ Upload failed: ${err.message}`;
    uploadStatus.classList.add('err');
  } finally {
    submitBtn.innerHTML = originalText;
    submitBtn.disabled = false;
  }
});

queryForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  results.innerHTML = "";

  const topic = topicInput.value.trim();
  const count = Number(countInput.value) || 5;
  if (!topic) return;

  const submitBtn = queryForm.querySelector('button[type="submit"]');
  const originalText = submitBtn.innerHTML;
  submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Generating...';
  submitBtn.disabled = true;

  // Show loading cards
  for (let i = 0; i < count; i++) {
    const el = document.createElement("div");
    el.className = "flashcard";
    el.innerHTML = '<div style="text-align: center; padding: 2rem;"><i class="fas fa-spinner fa-spin" style="font-size: 2rem; color: #3b82f6;"></i></div>';
    results.appendChild(el);
  }

  const payload = { topic, count };

  try {
    const res = await fetch("/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || res.statusText);
    }

    const flashcards = await res.json();
    if (!Array.isArray(flashcards)) throw new Error("Unexpected response");

    results.innerHTML = "";
    flashcards.forEach((fc, index) => {
      const el = document.createElement("div");
      el.className = "flashcard";
      el.style.animationDelay = `${index * 0.1}s`;
      el.innerHTML = `<h4>Q: ${escapeHtml(fc.question)}</h4><p><strong>A:</strong> ${escapeHtml(fc.answer)}</p>`;
      results.appendChild(el);
    });
  } catch (err) {
    results.innerHTML = "";
    const el = document.createElement("div");
    el.className = "flashcard";
    el.style.borderColor = '#f87171';
    el.innerHTML = `<p style="color: #f87171;">❌ Error: ${escapeHtml(err.message)}</p>`;
    results.appendChild(el);
  } finally {
    submitBtn.innerHTML = originalText;
    submitBtn.disabled = false;
  }
});

chatForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const q = chatInput.value.trim();
  if (!q) return;
  appendChat("user", q);
  chatInput.value = "";
  try {
    const res = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: q }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || res.statusText);
    }
    const data = await res.json();
    const grounded = data.grounded ? "yes" : "no";
    let suffix = `\n\nGrounded: ${grounded}`;
    if (Array.isArray(data.citations) && data.citations.length) {
      const cites = data.citations
        .map((c) => `doc_id=${escapeHtml(c.doc_id || "?")}, chunk=${escapeHtml(String(c.chunk_index))}`)
        .join("; ");
      suffix += `\nCitations: ${cites}`;
    }
    appendChat("assistant", (data.reply || "(no reply)") + suffix);
  } catch (err) {
    appendChat("assistant", `Error: ${escapeHtml(err.message)}`);
  }
});

function appendChat(role, text) {
  const el = document.createElement("div");
  el.className = `chat-msg ${role}`;
  el.innerHTML = `<div>${escapeHtml(text)}</div>`;
  chatMessages.appendChild(el);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

// Config fetch on load
(async function loadConfig() {
  try {
    const res = await fetch("/config");
    const cfg = await res.json();
    const pieces = [];
    const os = cfg.opensearch || {};
    const cls = os.configured && os.reachable && os.index_exists ? "ok" : os.configured ? "warn" : "err";
    pieces.push(`<div>Region: <b>${escapeHtml(cfg.aws_region || "-")}</b></div>`);
    pieces.push(`<div>S3 Bucket: <b>${escapeHtml(cfg.s3_bucket || "-")}</b></div>`);
    pieces.push(
      `<div>OpenSearch: <b>${escapeHtml(cfg.opensearch_endpoint || "-")}</b> (index: ${escapeHtml(
        cfg.opensearch_index || "-"
      )})</div>`
    );
    pieces.push(
      `<div>Embeddings: <b>${escapeHtml(cfg.embed_model)}</b>, Claude: <b>${escapeHtml(cfg.claude_model)}</b></div>`
    );
    pieces.push(
      `<div>OpenSearch status → configured: ${os.configured ? "yes" : "no"}, reachable: ${
        os.reachable ? "yes" : "no"
      }, index_exists: ${os.index_exists ? "yes" : "no"}${os.error ? `, error: ${escapeHtml(os.error)}` : ""}</div>`
    );
    configStatus.classList.add(cls);
    configStatus.innerHTML = pieces.join("");
  } catch (e) {
    configStatus.classList.add("err");
    configStatus.textContent = "Failed to load /config: " + e.message;
  }
})();

clearBtn.addEventListener("click", () => {
  topicInput.value = "";
  countInput.value = 5;
  results.innerHTML = "";
  chatMessages.innerHTML = '<div class="chat-welcome"><i class="fas fa-robot"></i><p>Ask me anything about your documents!</p></div>';
  uploadStatus.textContent = "";
  uploadStatus.className = "status";
  document.querySelector('.upload-label').textContent = 'Drop your PDF here or click to browse';
  document.querySelector('.upload-hint').textContent = 'Supports PDF files up to 50MB';
  pdfFile.value = "";
});
