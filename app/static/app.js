const state = {
  query: "",
  category: "",
  degree: "",
  minExp: "",
  selectedSkills: new Set(),
  selectedCandidateId: null,
  page: 1,
};

const els = {
  dbBadge: document.getElementById("dbBadge"),
  dropZone: document.getElementById("dropZone"),
  fileInput: document.getElementById("fileInput"),
  overwriteCheck: document.getElementById("overwriteCheck"),
  uploadStatus: document.getElementById("uploadStatus"),
  kpiCandidates: document.getElementById("kpiCandidates"),
  kpiSkills: document.getElementById("kpiSkills"),
  kpiCategories: document.getElementById("kpiCategories"),
  topSkillsChips: document.getElementById("topSkillsChips"),
  searchInput: document.getElementById("searchInput"),
  categorySelect: document.getElementById("categorySelect"),
  degreeSelect: document.getElementById("degreeSelect"),
  minExpInput: document.getElementById("minExpInput"),
  clearFiltersBtn: document.getElementById("clearFiltersBtn"),
  activeSkillFilter: document.getElementById("activeSkillFilter"),
  resultsCount: document.getElementById("resultsCount"),
  candidateList: document.getElementById("candidateList"),
  paginationBar: document.getElementById("paginationBar"),
  detailPanel: document.getElementById("detailPanel"),
};

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text ?? "";
  return div.innerHTML;
}

async function checkHealth() {
  try {
    const res = await fetch("/health");
    const data = await res.json();
    const dbLabel = (data.database_dialect || "db").toUpperCase();
    const nlpLabel = data.spacy_statistical_model ? "spaCy NER" : "spaCy Blank+Rules";
    els.dbBadge.textContent = `${dbLabel} · ${nlpLabel}`;
  } catch {
    els.dbBadge.textContent = "Offline";
  }
}

async function loadStats() {
  const res = await fetch("/api/stats");
  const stats = await res.json();

  els.kpiCandidates.textContent = stats.total_candidates;
  els.kpiSkills.textContent = stats.total_unique_skills;
  els.kpiCategories.textContent = stats.categories.length;

  const prevCat = els.categorySelect.value;
  els.categorySelect.innerHTML = `<option value="">All Categories</option>`;
  stats.categories.forEach((c) => {
    const opt = document.createElement("option");
    opt.value = c.name;
    opt.textContent = `${c.name} (${c.count})`;
    els.categorySelect.appendChild(opt);
  });
  els.categorySelect.value = prevCat;

  const prevDeg = els.degreeSelect.value;
  els.degreeSelect.innerHTML = `<option value="">All Degrees</option>`;
  stats.degrees.forEach((d) => {
    const opt = document.createElement("option");
    opt.value = d.name;
    opt.textContent = `${d.name} (${d.count})`;
    els.degreeSelect.appendChild(opt);
  });
  els.degreeSelect.value = prevDeg;

  if (!stats.top_skills.length) {
    els.topSkillsChips.innerHTML = `<span class="muted">No skills indexed yet.</span>`;
  } else {
    els.topSkillsChips.innerHTML = stats.top_skills
      .map((sk) => {
        const active = state.selectedSkills.has(sk.name) ? "active" : "";
        return `<button class="chip ${active}" data-skill="${escapeHtml(sk.name)}">${escapeHtml(sk.name)} (${sk.count})</button>`;
      })
      .join("");
  }
}

function renderActiveSkillFilter() {
  if (!state.selectedSkills.size) {
    els.activeSkillFilter.hidden = true;
    els.activeSkillFilter.innerHTML = "";
    return;
  }
  els.activeSkillFilter.hidden = false;
  const chips = [...state.selectedSkills]
    .map(
      (s) =>
        `<button class="chip active" data-remove-skill="${escapeHtml(s)}">${escapeHtml(s)} ×</button>`
    )
    .join("");
  els.activeSkillFilter.innerHTML = `<span class="muted">Filtered by skills:</span> ${chips}`;
}

async function loadCandidates() {
  const params = new URLSearchParams();
  if (state.query) params.set("q", state.query);
  if (state.category) params.set("category", state.category);
  if (state.degree) params.set("degree", state.degree);
  if (state.minExp) params.set("min_exp", state.minExp);
  if (state.selectedSkills.size) params.set("skills", [...state.selectedSkills].join(","));
  params.set("page", String(state.page));
  params.set("per_page", "15");

  const res = await fetch(`/api/candidates?${params.toString()}`);
  const data = await res.json();

  els.resultsCount.textContent = `${data.total} result${data.total === 1 ? "" : "s"}`;

  if (!data.items.length) {
    els.candidateList.innerHTML = `<div class="empty-state">No candidates match your current search criteria.</div>`;
    els.paginationBar.hidden = true;
    return;
  }

  els.candidateList.innerHTML = data.items
    .map((c) => {
      const selectedClass = c.id === state.selectedCandidateId ? "selected" : "";
      const topSkills = c.skills.slice(0, 6).map((s) => `<span class="tag">${escapeHtml(s.name)}</span>`).join("");
      const eduLabel = c.educations[0]
        ? [c.educations[0].degree, c.educations[0].institution].filter(Boolean).join(" · ")
        : "Education not specified";

      return `
        <article class="candidate-item ${selectedClass}" data-id="${c.id}">
          <div class="candidate-item-top">
            <span class="candidate-name">${escapeHtml(c.full_name)}</span>
            <span class="category-badge">${escapeHtml(c.primary_category)}</span>
          </div>
          <div class="candidate-meta">
            ${escapeHtml(c.email || "No email")} · ${escapeHtml(eduLabel)}
          </div>
          <div class="candidate-tags">${topSkills}</div>
        </article>
      `;
    })
    .join("");

  if (data.pages > 1) {
    els.paginationBar.hidden = false;
    els.paginationBar.innerHTML = `
      <button class="btn btn-ghost" id="prevPageBtn" ${data.page <= 1 ? "disabled" : ""}>Previous</button>
      <span class="hint">Page ${data.page} of ${data.pages}</span>
      <button class="btn btn-ghost" id="nextPageBtn" ${data.page >= data.pages ? "disabled" : ""}>Next</button>
    `;
    document.getElementById("prevPageBtn")?.addEventListener("click", () => {
      state.page -= 1;
      loadCandidates();
    });
    document.getElementById("nextPageBtn")?.addEventListener("click", () => {
      state.page += 1;
      loadCandidates();
    });
  } else {
    els.paginationBar.hidden = true;
  }
}

async function showCandidateDetail(candidateId) {
  state.selectedCandidateId = candidateId;
  document.querySelectorAll(".candidate-item").forEach((el) => {
    el.classList.toggle("selected", Number(el.dataset.id) === candidateId);
  });

  const res = await fetch(`/api/candidates/${candidateId}`);
  if (!res.ok) return;
  const c = await res.json();

  const skillGroupsHtml = Object.entries(c.skills_by_category || {})
    .map(
      ([cat, list]) => `
        <div class="skill-group">
          <div class="skill-group-title">${escapeHtml(cat)}</div>
          <div class="candidate-tags">
            ${list.map((s) => `<span class="tag">${escapeHtml(s)}</span>`).join("")}
          </div>
        </div>
      `
    )
    .join("");

  const eduHtml = c.educations.length
    ? c.educations
        .map(
          (e) => `
          <div class="edu-item">
            <strong>${escapeHtml(e.degree || "Degree")}${e.field_of_study ? ` in ${escapeHtml(e.field_of_study)}` : ""}</strong>
            <div class="muted">
              ${escapeHtml(e.institution || "Institution not detected")}
              ${e.date_range ? ` · ${escapeHtml(e.date_range)}` : ""}
              ${e.gpa ? ` · GPA ${escapeHtml(e.gpa)}` : ""}
            </div>
          </div>
        `
        )
        .join("")
    : `<div class="muted">No education entries detected.</div>`;

  const expHtml = c.experiences.length
    ? c.experiences
        .map(
          (ex) => `
          <div class="exp-item">
            <strong>${escapeHtml(ex.title || "Role")}</strong>
            ${ex.company ? ` · <span>${escapeHtml(ex.company)}</span>` : ""}
            ${ex.date_range ? `<div class="muted">${escapeHtml(ex.date_range)}</div>` : ""}
            ${ex.description ? `<p style="margin:6px 0 0;font-size:0.84rem;">${escapeHtml(ex.description)}</p>` : ""}
          </div>
        `
        )
        .join("")
    : `<div class="muted">No structured work experience entries detected.</div>`;

  els.detailPanel.innerHTML = `
    <div class="detail-header">
      <div>
        <h2 style="margin:0;">${escapeHtml(c.full_name)}</h2>
        <div class="muted" style="margin-top:4px;">
          ${escapeHtml(c.primary_category)}
          ${c.years_of_experience ? ` · ~${c.years_of_experience} yrs exp` : ""}
          · File: ${escapeHtml(c.source_filename)}
        </div>
      </div>
      <button class="btn btn-danger" id="deleteCandidateBtn" data-id="${c.id}">Delete</button>
    </div>

    <div class="detail-section">
      <h3>Contact & Links</h3>
      <div style="font-size:0.88rem;">
        <div>Email: ${escapeHtml(c.email || "—")}</div>
        <div>Phone: ${escapeHtml(c.phone || "—")}</div>
        <div>Location: ${escapeHtml(c.location || "—")}</div>
        ${c.linkedin_url ? `<div>LinkedIn: <a href="${escapeHtml(c.linkedin_url)}" target="_blank" rel="noreferrer" style="color:var(--accent);">${escapeHtml(c.linkedin_url)}</a></div>` : ""}
        ${c.github_url ? `<div>GitHub: <a href="${escapeHtml(c.github_url)}" target="_blank" rel="noreferrer" style="color:var(--accent);">${escapeHtml(c.github_url)}</a></div>` : ""}
      </div>
    </div>

    ${c.summary ? `<div class="detail-section"><h3>Summary</h3><p style="margin:0;font-size:0.88rem;">${escapeHtml(c.summary)}</p></div>` : ""}

    <div class="detail-section">
      <h3>Categorized Skills</h3>
      ${skillGroupsHtml || `<div class="muted">No skills matched.</div>`}
    </div>

    <div class="detail-section">
      <h3>Education</h3>
      ${eduHtml}
    </div>

    <div class="detail-section">
      <h3>Experience</h3>
      ${expHtml}
    </div>

    <div class="detail-section">
      <h3>Extracted Resume Text</h3>
      <pre class="raw-preview">${escapeHtml(c.raw_text || "")}</pre>
    </div>
  `;

  document.getElementById("deleteCandidateBtn")?.addEventListener("click", async () => {
    const delRes = await fetch(`/api/candidates/${c.id}`, { method: "DELETE" });
    if (delRes.ok) {
      state.selectedCandidateId = null;
      els.detailPanel.innerHTML = `<div class="empty-state">Candidate deleted.</div>`;
      await Promise.all([loadStats(), loadCandidates()]);
    }
  });
}

async function handleFilesUpload(fileList) {
  if (!fileList || !fileList.length) return;
  const formData = new FormData();
  for (const file of fileList) {
    formData.append("files", file);
  }
  formData.append("overwrite", els.overwriteCheck.checked ? "true" : "false");

  els.uploadStatus.innerHTML = `<span class="muted">Parsing ${fileList.length} resume(s)...</span>`;

  try {
    const res = await fetch("/api/resumes/upload", { method: "POST", body: formData });
    const data = await res.json();

    const msgs = [];
    if (data.results?.length) {
      const created = data.results.filter((r) => r.created).length;
      const dupes = data.results.length - created;
      msgs.push(`Parsed ${data.results.length} file(s) (${created} new${dupes ? `, ${dupes} existing` : ""}).`);
    }
    if (data.errors?.length) {
      msgs.push(`Errors: ${data.errors.map((e) => `${e.filename}: ${e.error}`).join("; ")}`);
    }
    els.uploadStatus.innerHTML = `<span style="color:${data.errors?.length && !data.results?.length ? "var(--danger)" : "var(--success)"}">${escapeHtml(msgs.join(" "))}</span>`;

    await Promise.all([loadStats(), loadCandidates()]);
    if (data.results?.[0]?.candidate?.id) {
      showCandidateDetail(data.results[0].candidate.id);
    }
  } catch (err) {
    els.uploadStatus.innerHTML = `<span style="color:var(--danger)">Upload failed: ${escapeHtml(String(err))}</span>`;
  }
}

// Event Wiring
els.dropZone.addEventListener("click", () => els.fileInput.click());
els.dropZone.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    els.fileInput.click();
  }
});
els.fileInput.addEventListener("change", (e) => {
  handleFilesUpload(e.target.files);
  e.target.value = "";
});
els.dropZone.addEventListener("dragover", (e) => {
  e.preventDefault();
  els.dropZone.classList.add("dragover");
});
els.dropZone.addEventListener("dragleave", () => els.dropZone.classList.remove("dragover"));
els.dropZone.addEventListener("drop", (e) => {
  e.preventDefault();
  els.dropZone.classList.remove("dragover");
  handleFilesUpload(e.dataTransfer.files);
});

let searchTimer;
els.searchInput.addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    state.query = els.searchInput.value.trim();
    state.page = 1;
    loadCandidates();
  }, 220);
});

els.categorySelect.addEventListener("change", () => {
  state.category = els.categorySelect.value;
  state.page = 1;
  loadCandidates();
});

els.degreeSelect.addEventListener("change", () => {
  state.degree = els.degreeSelect.value;
  state.page = 1;
  loadCandidates();
});

els.minExpInput.addEventListener("input", () => {
  state.minExp = els.minExpInput.value;
  state.page = 1;
  loadCandidates();
});

els.clearFiltersBtn.addEventListener("click", () => {
  state.query = "";
  state.category = "";
  state.degree = "";
  state.minExp = "";
  state.selectedSkills.clear();
  state.page = 1;
  els.searchInput.value = "";
  els.categorySelect.value = "";
  els.degreeSelect.value = "";
  els.minExpInput.value = "";
  renderActiveSkillFilter();
  loadStats();
  loadCandidates();
});

els.topSkillsChips.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-skill]");
  if (!btn) return;
  const sk = btn.dataset.skill;
  if (state.selectedSkills.has(sk)) state.selectedSkills.delete(sk);
  else state.selectedSkills.add(sk);
  state.page = 1;
  renderActiveSkillFilter();
  loadStats();
  loadCandidates();
});

els.activeSkillFilter.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-remove-skill]");
  if (!btn) return;
  state.selectedSkills.delete(btn.dataset.removeSkill);
  state.page = 1;
  renderActiveSkillFilter();
  loadStats();
  loadCandidates();
});

els.candidateList.addEventListener("click", (e) => {
  const card = e.target.closest(".candidate-item");
  if (!card) return;
  showCandidateDetail(Number(card.dataset.id));
});

// Boot
checkHealth();
loadStats();
loadCandidates();
