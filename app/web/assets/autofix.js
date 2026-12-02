import { api } from "./api.js";

const TOKEN_URL = "https://github.com/settings/personal-access-tokens/new?name=BitRate&contents=write&pull_requests=write";
let connection = null;

export function forgetRepository() {
  connection = null;
  document.querySelectorAll("input[name=token]").forEach((input) => { input.value = ""; });
}
window.addEventListener("pagehide", forgetRepository);
window.addEventListener("session-expired", forgetRepository);

const alert = '<p class="error" role="alert"></p>';
const post = (path, body) => api(path, { method: "POST", body });
const selected = (form, name) => new FormData(form).getAll(name);

function submit(form, work) {
  form.onsubmit = async (event) => {
    event.preventDefault();
    const control = event.submitter;
    const error = form.querySelector("[role=alert]");
    const label = control.textContent;
    form.querySelectorAll("button").forEach((button) => { button.disabled = true; });
    form.setAttribute("aria-busy", "true");
    error.textContent = "";
    control.textContent = control.dataset.pending || "Please wait…";
    try {
      await work();
    } catch (problem) {
      error.textContent = problem.message;
      error.scrollIntoView({ block: "nearest" });
    } finally {
      form.querySelectorAll("button").forEach((button) => { button.disabled = false; });
      control.textContent = label;
      form.removeAttribute("aria-busy");
    }
  };
}

function tokenField(id, required = true) {
  return `<div class="field"><label for="${id}">GitHub personal access token</label><div class="password-wrap"><input id="${id}" name="token" type="password" autocomplete="off" spellcheck="false" maxlength="255" ${required ? "required" : ""}><button type="button" class="inline-btn" data-show-token aria-controls="${id}" aria-pressed="false">Show</button></div></div>`;
}

function toggleToken(form) {
  const button = form.querySelector("[data-show-token]");
  const input = form.elements.token;
  button.onclick = () => {
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    button.textContent = show ? "Hide" : "Show";
    button.setAttribute("aria-pressed", String(show));
  };
}

function tokenFrom(form) {
  if (location.protocol !== "https:" && !["localhost", "127.0.0.1", "[::1]"].includes(location.hostname)) {
    throw new Error("Use BitRate over HTTPS to send a GitHub token.");
  }
  return form.elements.token.value.trim();
}

function projectField(projects, project, esc) {
  return `<div class="field"><label for="review-project">Project</label><select id="review-project" name="project" required><option value="">Select a project</option>${projects.map((p) => `<option value="${p.id}" ${p.id === project ? "selected" : ""}>${esc(p.name)}</option>`).join("")}</select>${projects.length ? "" : '<small><a data-nav href="/projects">Create a project to save this review.</a></small>'}</div>`;
}

export function repositoryForm(root, projects, params, { esc, navigate }) {
  root.innerHTML = `<form class="workspace review-workspace" id="connect-repository" method="post">
    <h2>Connect a GitHub repository</h2>
    <div class="field"><label for="repo-url">GitHub repository URL</label><input type="url" id="repo-url" name="repository" placeholder="https://github.com/owner/repository" maxlength="250" required></div>
    ${tokenField("repo-token")}
    <p class="muted">BitRate uses the token to read files and create a branch and pull request after approval. Reconnect after refreshing the page.</p>
    <details class="review-details"><summary>Set up a fine-grained token</summary><ol>
      <li><a href="${TOKEN_URL}" target="_blank" rel="noopener noreferrer">Open GitHub token settings</a> and choose a short expiration.</li>
      <li>Under Repository access, select only the intended repository.</li>
      <li>Set Contents and Pull requests to Read and write. Metadata is read-only.</li>
      <li>Generate the token and paste it above.</li></ol>
      <p><a href="https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens" target="_blank" rel="noopener noreferrer">Official GitHub documentation</a> · <a href="https://www.youtube.com/watch?v=ZgARMqR3qq8" target="_blank" rel="noopener noreferrer">Video tutorial</a></p>
    </details>
    ${alert}<div class="header-actions"><button class="btn primary" type="submit" data-pending="Connecting…">Connect repository</button><a class="btn" href="${TOKEN_URL}" target="_blank" rel="noopener noreferrer">Create GitHub token</a></div>
  </form><div id="repository-selection"></div>`;
  const form = root.querySelector("#connect-repository");
  toggleToken(form);
  submit(form, async () => {
    const token = tokenFrom(form);
    const repository_url = form.elements.repository.value.trim();
    const output = root.querySelector("#repository-selection");
    output.replaceChildren();
    forgetRepository();
    const connected = await post("/api/v1/github/connect", { repository_url, token });
    if (!root.isConnected) return;
    connection = { token, repository: connected.repo.repository };
    const { repo, files } = connected;
    const available = files.filter((file) => !file.reason);
    const websiteId = params.get("website");
    output.innerHTML = `<form class="workspace review-workspace" method="post">
      <div class="workspace-top"><h2>${esc(repo.repository)}</h2><span class="muted">Connected</span></div>
      <p class="muted">Owner ${esc(repo.owner)} · Default branch ${esc(repo.branch)} · Commit <code>${esc(repo.commit.slice(0, 12))}</code></p>
      ${projectField(projects, params.get("project"), esc)}
      ${websiteId ? '<label class="review-check"><input type="checkbox" name="confirm" required> I confirm this repository supplies the website in my report.</label>' : ""}
      <div class="field"><label for="review-focus">Review focus</label><select name="focus" id="review-focus"><option value="full">Full review</option><option value="security">Security</option><option value="quality">Code quality</option><option value="design">Design and taste</option></select></div>
      <fieldset><legend>Choose source files</legend><p class="muted">Up to 15 files and 40,000 UTF-8 bytes. Pick the relevant HTML, CSS and JavaScript for a visual fix.</p>
        <div class="review-file-list">${available.map((f) => `<label class="review-check"><input type="checkbox" name="path" value="${esc(f.path)}" data-bytes="${f.size}"><code>${esc(f.path)}</code><small>${f.size.toLocaleString()} B</small></label>`).join("") || "<p>No supported source files found.</p>"}</div>
      </fieldset>
      <p class="muted" data-selection aria-live="polite">0 selected</p>
      <details class="review-details"><summary>Excluded files (${files.length - available.length})</summary><ul class="review-file-list">${files.filter((f) => f.reason).map((f) => `<li><code>${esc(f.path)}</code> · ${esc(f.reason)}</li>`).join("")}</ul></details>
      <label class="review-check"><input type="checkbox" name="share" required> Send selected source files to DeepSeek and save the inspected source and proposals in this private BitRate project.</label>
      ${alert}<button type="submit" class="btn primary" data-pending="Analyzing selected source…">Analyze selected files</button>
    </form>`;
    const analysis = output.querySelector("form");
    analysis.onchange = () => {
      const checked = [...analysis.querySelectorAll("[name=path]:checked")];
      const bytes = checked.reduce((total, input) => total + Number(input.dataset.bytes), 0);
      analysis.querySelector("[data-selection]").textContent = `${checked.length} selected · ${bytes.toLocaleString()} B`;
    };
    submit(analysis, async () => {
      const paths = selected(analysis, "path");
      if (!paths.length || paths.length > 15) throw new Error("Select between 1 and 15 source files.");
      if (connection?.repository !== repo.repository) throw new Error("Reconnect the repository to continue.");
      const result = await post(`/api/v1/projects/${analysis.elements.project.value}/repository-review`, {
        repository_url, token: connection.token, commit: repo.commit, paths, focus: analysis.elements.focus.value,
        share_source: analysis.elements.share.checked,
        ...(websiteId ? { website_review_id: websiteId, confirm_website_repository: analysis.elements.confirm.checked } : {}),
      });
      if (root.isConnected) navigate(`/reviews/${result.id}`);
    });
    output.querySelector("h2").scrollIntoView({ block: "nearest" });
  });
}

function findingMarkup(finding, esc) {
  return `<p class="review-severity ${esc(finding.severity)}">${esc(finding.severity)} · ${esc(finding.category.replaceAll("_", " "))}</p><h3>${esc(finding.description)}</h3><p>${esc(finding.explanation || finding.why)}</p><p><strong>Suggested improvement</strong> ${esc(finding.recommendation)}</p>`;
}

export function repositoryReport(root, review, { esc }) {
  const repo = review.repo;
  root.innerHTML = `<div class="back-row"><a data-nav href="/projects/${review.project_id}">← Project history</a></div>
    <div class="page-title-row"><div><span class="eyebrow">Repository AutoFix</span><h1 class="wrap">${esc(repo.repository)}</h1><p>${esc(repo.branch)} · <code>${esc(repo.commit.slice(0, 12))}</code></p></div>
    <a class="btn" data-nav href="/audit/new?workflow=repository&project=${review.project_id}${review.website_review_id ? `&website=${review.website_review_id}` : ""}">Refresh analysis</a></div>
    <p class="notice">This report covers ${review.inspected.length} selected files. Source changes have no rendered verification.</p>
    <details class="review-details"><summary>Inspected files (${review.inspected.length})</summary><ul>${review.inspected.map((path) => `<li><code>${esc(path)}</code></li>`).join("")}</ul></details>
    <details class="review-details"><summary>Skipped files (${Object.keys(review.skipped).length})</summary><ul class="review-file-list">${Object.entries(review.skipped).map(([path, reason]) => `<li><code>${esc(path)}</code> · ${esc(reason)}</li>`).join("")}</ul></details>
    ${review.publication ? prLink(review.publication, esc) : `<form class="workspace review-workspace" method="post" id="generate-fixes">
      <h2>Findings</h2>
      ${review.findings.map((f) => `<article class="review-finding"><code>${esc(f.path)}:${f.line}</code>${findingMarkup(f, esc)}
        <div class="header-actions"><label class="review-check"><input type="checkbox" name="finding" value="${f.id}"> Select finding</label><button class="btn small" type="submit" name="single" value="${f.id}" data-pending="Generating…">Generate fix</button></div></article>`).join("") || '<p>No actionable findings were returned for the inspected files.</p>'}
      ${alert}${review.findings.length ? '<button class="btn primary" type="submit" data-pending="Generating proposal…">Generate fixes for selection</button>' : ""}
    </form>`}
    <div id="proposal-view"></div>`;
  if (review.publication) return;
  const out = root.querySelector("#proposal-view");
  const form = root.querySelector("#generate-fixes");
  // Capture the chosen action before disabling the submit buttons.
  form.addEventListener("submit", (event) => { form.dataset.single = event.submitter.value; });
  submit(form, async () => {
    const finding_ids = (form.dataset.single ? [form.dataset.single] : selected(form, "finding")).map(Number);
    if (!finding_ids.length) throw new Error("Select at least one finding.");
    const proposal = await post(`/api/v1/reviews/${review.id}/generate-fixes`, { finding_ids });
    showProposal(out, review, proposal, esc);
    out.scrollIntoView({ block: "start" });
  });
  if (review.proposals?.length) {
    const node = document.createElement("section");
    node.className = "review-details";
    node.innerHTML = `<form method="post"><div class="header-actions"><label for="saved-proposal">Saved proposals</label><select name="proposal" id="saved-proposal">${review.proposals.map((id) => `<option value="${id}">${id.slice(0, 8)}</option>`).join("")}</select><button type="submit" class="btn small">Load proposal</button></div>${alert}</form>`;
    out.before(node);
    const saved = node.querySelector("form");
    submit(saved, async () => showProposal(out, review,
      await api(`/api/v1/reviews/${review.id}/proposals/${saved.elements.proposal.value}`), esc));
  }
}

function prLink(publication, esc) {
  return `<p class="notice">Pull request created on <code>${esc(publication.branch)}</code>. <a href="${esc(publication.url)}" target="_blank" rel="noopener noreferrer">Open pull request ↗</a></p>`;
}

function showProposal(root, review, proposal, esc) {
  const remembered = connection?.repository === review.repo.repository;
  root.innerHTML = `<form class="workspace review-workspace" method="post">
    <h2>Review changes</h2><p class="muted">${esc(proposal.limitations)} Regenerate from the findings above to get another proposal.</p>
    ${proposal.changes.map((change) => `<article class="review-finding">
      <label class="review-check"><input type="checkbox" name="path" value="${esc(change.path)}"> Include <code>${esc(change.path)}</code></label>
      <p>${esc(change.explanation)} ${esc(change.benefit)}</p><small class="muted">${esc(change.validation)}</small>
      <pre class="review-diff" tabindex="0" aria-label="Unified diff for ${esc(change.path)}">${change.diff.map((line) => `<span class="${line.startsWith("+") && !line.startsWith("+++") ? "added" : line.startsWith("-") && !line.startsWith("---") ? "removed" : ""}">${esc(line.replace(/\r?\n$/, ""))}</span>`).join("")}</pre>
      <details class="review-details"><summary>Full before and after</summary><div class="two-col"><div><h3>Before</h3><pre class="review-source" tabindex="0">${esc(change.before)}</pre></div><div><h3>After</h3><pre class="review-source" tabindex="0">${esc(change.content)}</pre></div></div></details>
    </article>`).join("")}
    <p class="muted">${remembered ? "Using the connected token. Enter a replacement if it has expired." : "Reconnect for publishing by entering a GitHub token for this repository."}</p>
    ${tokenField("publish-token", !remembered)}
    <label class="review-check"><input name="approved" type="checkbox" required> I reviewed and approve the selected file changes for a GitHub pull request.</label>
    ${alert}<button type="submit" class="btn primary" data-pending="Creating pull request…">Approve &amp; Create PR</button>
  </form>`;
  const form = root.querySelector("form");
  toggleToken(form);
  submit(form, async () => {
    const paths = selected(form, "path");
    if (!paths.length) throw new Error("Select the file changes you approve.");
    const token = tokenFrom(form) || (connection?.repository === review.repo.repository && connection.token);
    if (!token) throw new Error("Reconnect with a GitHub token.");
    form.elements.token.value = "";
    const result = await post(`/api/v1/reviews/${review.id}/publish`, {
      token, proposal_id: proposal.id, paths, approved: form.elements.approved.checked,
    });
    forgetRepository();
    root.closest(".page")?.querySelector("#generate-fixes")?.remove();
    root.innerHTML = prLink(result, esc);
  });
}

export function websiteForm(root, projects, params, { esc, navigate }) {
  root.innerHTML = `<form class="workspace review-workspace" method="post">
    <h2>Analyze a deployed website</h2>
    ${projectField(projects, params.get("project"), esc)}
    <div class="field"><label for="website-url">Website URL</label><input type="url" name="url" id="website-url" placeholder="https://example.com/" maxlength="1000" required></div>
    <details class="review-details"><summary>Add up to two pages from the same origin</summary>
      <div class="field"><label for="website-extra-1">Additional page URL</label><input type="url" name="url" id="website-extra-1" maxlength="1000"></div>
      <div class="field"><label for="website-extra-2">Additional page URL</label><input type="url" name="url" id="website-extra-2" maxlength="1000"></div>
    </details>
    <p class="muted">Captures at 1440 × 900 and 390 × 844. Long pages are limited to two viewport sections per device.</p>
    <label class="review-check"><input name="share" type="checkbox" required> Allow Browserless to render these public pages and send the captures and visible page details to DeepSeek.</label>
    ${alert}<div class="header-actions"><button class="btn primary" type="submit" data-pending="Capturing and reviewing…">Analyze website</button><a class="btn" data-nav href="/audit/new?kind=design${params.get("project") ? "&project=" + encodeURIComponent(params.get("project")) : ""}">Upload screenshots manually</a></div>
  </form>`;
  const form = root.querySelector("form");
  submit(form, async () => {
    const result = await post(`/api/v1/projects/${form.elements.project.value}/website-review`, {
      urls: selected(form, "url").map((url) => url.trim()).filter(Boolean), share_capture: form.elements.share.checked,
    });
    if (root.isConnected) navigate(`/website-reviews/${result.id}`);
  });
}

export function websiteReport(root, review, { esc }) {
  root.innerHTML = `<div class="back-row"><a data-nav href="/projects/${review.project_id}">← Project history</a></div>
    <div class="page-title-row"><div><span class="eyebrow">Live Website Review</span><h1 class="wrap">${esc(new URL(review.pages[0]).hostname)}</h1><p>Design review score <strong class="audit-score">${review.score}</strong> / 100</p></div>
      <a class="btn" data-nav href="/audit/new?workflow=repository&project=${review.project_id}&website=${review.id}">Connect repository for fixes</a></div>
    <p class="notice">${esc(review.summary)} Review the deployed site again after applying changes to verify their visual effect.</p>
    ${review.pages.map((url, index) => `<section class="workspace review-workspace"><h2 class="wrap">${esc(url)}</h2><div class="review-captures">
      ${review.captures.slice(index * 2, index * 2 + 2).map((capture) => {
        const mobile = capture.viewport === "mobile";
        const height = mobile ? 844 : 900;
        const width = mobile ? 390 : 1440;
        return `<section><h3>${mobile ? "Mobile" : "Desktop"} · ${width} × ${height}</h3>
          <p class="muted">DOM width ${capture.scroll_width}px · Height ${capture.page_height}px${capture.scroll_width > width ? " · Document wider than viewport" : ""}</p>
          ${capture.page_height > height * capture.screenshots.length ? '<small>Capture ends before the bottom of this page.</small>' : ""}
          ${capture.screenshots.map((image, i) => `<img class="review-capture" loading="lazy" src="${esc(image)}" alt="${capture.viewport} screenshot, section ${i + 1}">`).join("")}</section>`;
      }).join("")}</div>
      <h3>AI visual findings</h3>
      ${review.findings.filter((f) => f.page === index + 1).map((f) => `<article class="review-finding"><p class="muted">${esc(f.viewport)} · ${esc(f.section)}</p>${findingMarkup(f, esc)}</article>`).join("") || "<p>No visual findings returned for this page.</p>"}
    </section>`).join("")}`;
}
