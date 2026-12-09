import { startMesh } from "./mesh.js";
import { api, allItems, session, setSession, clearSession } from "./api.js";
import { forgetRepository, repositoryForm, repositoryReport, websiteForm, websiteReport } from "./autofix.js";
const app = document.querySelector("#app"),
  modal = document.querySelector("#modal");
const icons = {
  code: '<path d="m8 7-5 5 5 5m8-10 5 5-5 5m-3-14-2 18"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><ellipse cx="12" cy="12" rx="4" ry="9"/>',
  branch: '<circle cx="6" cy="5" r="2"/><circle cx="18" cy="5" r="2"/><circle cx="6" cy="19" r="2"/><path d="M6 7v10m12-10a7 7 0 0 1-7 7H6"/>',
  image:
    '<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="8" cy="8" r="1.4"/><path d="m3 17 5-5 4 4 4-6 5 7"/>',
  arrow: '<path d="M5 12h14m-5-5 5 5-5 5"/>',
  back: '<path d="M19 12H5m5-5-5 5 5 5"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  spark:
    '<path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5L12 3z"/>',
  shield:
    '<path d="m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6l8-3z"/><path d="m8 12 3 3 5-6"/>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v9H3V7z"/>',
  overview:
    '<circle cx="12" cy="12" r="9"/><path d="m12 12 6-6M3 12h3m6 9v-3"/>',
  issue: '<circle cx="12" cy="12" r="9"/><path d="M12 7v6m0 3v.1"/>',
  download: '<path d="M12 3v12m-4-4 4 4 4-4M4 16v5h16v-5"/>',
  link: '<path d="m10 14 4-4m-6 6-2 2a4 4 0 0 1-6-6l5-5a4 4 0 0 1 6 0m2 1 2-2a4 4 0 0 1 6 6l-5 5a4 4 0 0 1-6 0" transform="translate(1 0) scale(.9)"/>',
  person:
    '<circle cx="12" cy="5" r="2"/><path d="M4 9h16m-8 0v6m0-3-5 8m5-9 5 9"/>',
  speed: '<path d="m13 2-8 12h6l-1 8 9-13h-6l0-7z"/>',
  logout: '<path d="M9 4H4v16h5m0-8h12m-4-4 4 4-4 4"/>',
  chevron: '<path d="m8 5 7 7-7 7"/>',
};
const icon = (name) =>
  `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">${icons[name] || icons.spark}</svg>`;
const esc = (value = "") =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const workflows = [
  { key: "code", icon: "code", title: "Code Review", action: "Review code", hint: "Paste code or upload a file", href: "/audit/new?kind=code" },
  { key: "website", icon: "globe", title: "Live Website Review", action: "Review a live site", hint: "Enter a page URL", href: "/audit/new?workflow=website" },
  { key: "repository", icon: "branch", title: "Repository AutoFix", action: "Fix a GitHub repository", hint: "Review changes before opening a PR", href: "/audit/new?workflow=repository" },
];
const labels = {
  code_quality: "Code quality",
  security: "Security",
  performance: "Performance",
  best_practices: "Best practices",
  visual_design: "Visual design",
  usability: "Usability",
  accessibility: "Accessibility",
};
const categoryIcon = {
  code_quality: "code",
  security: "shield",
  performance: "speed",
  best_practices: "shield",
  visual_design: "image",
  usability: "person",
  accessibility: "person",
};
let stopMesh = () => {},
  routeVersion = 0,
  activeRun = null,
  draft = null,
  toastTimer;
function toast(text) {
  const el = document.querySelector("#toast");
  el.textContent = text;
  el.classList.add("visible");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("visible"), 4500);
}
function navigate(path, replace = false) {
  if (activeRun && path !== "/analyzing") {
    toast("Your analysis is still running. Please keep this page open.");
    return;
  }
  modal.close();
  replace
    ? history.replaceState({}, "", path)
    : history.pushState({}, "", path);
  render();
  window.scrollTo({ top: 0 });
}
function header() {
  const me = session()?.user;
  return `<header class="header"><a class="brand" data-nav href="/" aria-label="BitRate home"><span class="brand-mark" aria-hidden="true"><i></i><i></i><i></i></span>BITRATE</a><nav class="nav" aria-label="Main navigation">${me ? `<a data-nav href="/projects">Projects</a><a data-nav href="/audit/new" class="btn small">${icon("plus")} New audit</a><span class="avatar" title="${esc(me.username)}">${esc(me.username[0].toUpperCase())}</span><button class="btn square small" data-action="logout" aria-label="Sign out" title="Sign out">${icon("logout")}</button>` : `<a href="/#about" class="landing-nav">About</a><a href="/#features" class="landing-nav">Features</a><a data-nav href="/login">Log in</a><a data-nav href="/register" class="btn small">Get started</a>`}</nav></header>`;
}
function footer() {
  return `<footer class="footer"><span>© ${new Date().getFullYear()} BitRate</span><span>Thoughtful reviews. Better products.</span><a href="/docs" target="_blank" rel="noopener">API documentation</a></footer>`;
}
function shell(content, classes = "") {
  stopMesh();
  stopMesh = () => {};
  app.innerHTML = `<div class="shell ${classes}">${header()}<main id="main" tabindex="-1">${content}</main>${footer()}</div>`;
}
function loading(message = "Loading your workspace…") {
  shell(
    `<div class="loading" role="status"><span class="spinner"></span><p>${esc(message)}</p></div>`,
  );
}
function routeError(error) {
  shell(
    `<section class="page"><div class="empty">${icon("issue")}<h1 style="font-size:3rem">${error.status === 404 ? "This page isn’t available." : "Something went wrong."}</h1><p>${esc(error.message)}</p><a class="btn primary" data-nav href="/projects">Back to projects</a></div></section>`,
  );
}
function showError(form, error) {
  const el = form.querySelector("[role=alert]");
  if (el) {
    el.textContent = error.message || error;
    el.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }
}
function mountMesh(animated = false) {
  const c = document.querySelector("canvas.mesh");
  if (c) stopMesh = startMesh(c, animated);
}
function busy(form, flag) {
  form.querySelectorAll("button[type=submit]").forEach((b) => {
    b.disabled = flag;
    b.textContent = flag ? "Please wait…" : b.dataset.label;
  });
}
function empty(
  title,
  description,
  action = "Start an audit",
  href = "/audit/new",
) {
  return `<div class="empty">${icon("folder")}<h2>${esc(title)}</h2><p>${esc(description)}</p><a class="btn primary" data-nav href="${href}">${action}</a></div>`;
}
function date(value) {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}
function currentRoute() {
  return location.pathname.replace(/\/$/, "") || "/";
}
async function render() {
  const version = ++routeVersion,
    path = currentRoute();
  if (path !== "/" && path !== "/login" && path !== "/register" && !session()) {
    sessionStorage.setItem(
      "bitrate.next",
      path === "/analyzing"
        ? "/audit/new"
        : location.pathname + location.search,
    );
    return navigate("/login", true);
  }
  try {
    if (path === "/") return home();
    if (path === "/login" || path === "/register")
      return authPage(path === "/register");
    if (path === "/audit/new") return await newAudit(version);
    if (path === "/analyzing") return analysisPage();
    if (path === "/projects") return await projectsPage(version);
    if (path.startsWith("/projects/"))
      return await projectPage(path.split("/")[2], version);
    if (path.startsWith("/reports/"))
      return await reportPage(path.split("/")[2], version);
    if (/^\/(reviews|website-reviews)\/[^/]+$/.test(path)) {
      loading();
      const review = await api("/api/v1" + path);
      if (version !== routeVersion) return;
      shell('<section class="page" id="review-page"></section>');
      const report = path.startsWith("/reviews/") ? repositoryReport : websiteReport;
      return report(document.querySelector("#review-page"), review, { esc });
    }
    routeError({
      status: 404,
      message: "Check the link or return to your projects.",
    });
  } catch (error) {
    if (version === routeVersion && error.status !== 401) routeError(error);
  }
}
function home() {
  shell(
    `<section class="hero"><canvas class="mesh hero-mesh" aria-hidden="true"></canvas><div class="hero-copy"><span class="pill">${icon("spark")} A second set of eyes</span><h1>Your work,<br><em>only sharper.</em></h1><p class="subtext">A clearer view of your code and design.<br>Know what to fix. Know what to build next.</p><a class="btn primary" data-nav href="/audit/new">Start analyzing ${icon("arrow")}</a></div><div class="hero-caption"><span>${icon("shield")} Built for the way you build</span><span>Code & design, independently reviewed</span></div></section><section id="features" class="feature-section"><div><p class="eyebrow">Clarity before you ship</p><h2 style="margin-top:16px">Two perspectives.<br>One better product.</h2></div><article>${icon("code")}<h3>Look beneath the surface.</h3><p>Review your source for security risks, readability and maintainability. Turn observations into concrete next steps.</p></article><article>${icon("image")}<h3>Make every interaction count.</h3><p>Get a fresh perspective on visual hierarchy, usability and accessibility from a screenshot or your HTML and CSS.</p></article></section><section id="about" class="about-section"><span class="eyebrow">Meet BitRate</span><h2 style="margin-top:16px">Build fast. Review thoughtfully.</h2><p>BitRate brings code and design reviews into one focused workspace. Keep a history of your audits, work through actionable findings and see your progress. Choose an AI review with DeepSeek or start with focused, rule-based checks.</p><p>Reviews cover the material you submit. They are a starting point for human judgement, not a guarantee that a product is secure or accessible.</p></section>`,
  );
  mountMesh();
}
function authPage(register) {
  if (session()) return navigate("/projects", true);
  const nextReview = sessionStorage.getItem("bitrate.next") || "";
  const destination = workflows.find((flow) => nextReview === flow.href || nextReview.startsWith(flow.href + "&"));
  shell(
    `<section class="auth-layout"><div class="auth-art"><span class="pill">${icon("spark")} Your next iteration</span><h2>A little clarity.<br>A better build.</h2><p>Your projects, your reviews, your next breakthrough.</p><canvas class="mesh" aria-hidden="true"></canvas></div><form id="auth-form" class="auth-form"><h1>${register ? "Create an account" : "Log in"}</h1>${destination ? `<p class="intro">Continue to ${destination.title}</p>` : ""}<div class="field"><label for="username">Username</label><input id="username" name="username" autocomplete="username" minlength="3" maxlength="50" pattern="[a-zA-Z0-9_.-]+" placeholder="Your username" required>${register ? "<small>3–50 letters, numbers, dots, hyphens or underscores.</small>" : ""}</div><div class="field"><label for="password">Password</label><div class="password-wrap"><input id="password" name="password" type="password" autocomplete="${register ? "new-password" : "current-password"}" minlength="8" maxlength="128" placeholder="At least 8 characters" required><button type="button" id="show-password" class="inline-btn" aria-controls="password" aria-pressed="false">Show</button></div></div><div class="error" role="alert"></div><button type="submit" class="btn primary" data-label="${register ? "Create account" : "Log in"}">${register ? "Create account" : "Log in"}</button><p class="auth-switch">${register ? '<a data-nav href="/login">Log in</a>' : '<a data-nav href="/register">Create an account</a>'}</p></form></section>`,
  );
  mountMesh();
  document.querySelector("#show-password").onclick = (e) => {
    const input = document.querySelector("#password");
    input.type = input.type === "password" ? "text" : "password";
    const visible = input.type === "text";
    e.currentTarget.textContent = visible ? "Hide" : "Show";
    e.currentTarget.setAttribute("aria-pressed", String(visible));
  };
  document.querySelector("#auth-form").onsubmit = async (e) => {
    e.preventDefault();
    const f = e.currentTarget,
      body = Object.fromEntries(new FormData(f));
    busy(f, true);
    let registered = false;
    try {
      if (register) {
        await api("/auth/register", { method: "POST", body, auth: false });
        registered = true;
      }
      const token = await api("/auth/login", {
        method: "POST",
        body,
        auth: false,
      });
      setSession(token, { username: body.username.trim().toLowerCase() });
      const user = await api("/auth/me");
      setSession(token, user);
      const next = sessionStorage.getItem("bitrate.next") || "/audit/new";
      sessionStorage.removeItem("bitrate.next");
      toast(register ? "Your workspace is ready." : "Welcome back.");
      navigate(
        next.startsWith("/") && !next.startsWith("//") ? next : "/audit/new",
        true,
      );
    } catch (error) {
      showError(
        f,
        registered
          ? {
              message:
                "Your account was created, but sign-in failed. Please log in with the same details.",
            }
          : error,
      );
    } finally {
      busy(f, false);
    }
  };
}
async function newAudit(version) {
  loading();
  const [caps, projects] = await Promise.all([
    api("/api/v1/capabilities", { auth: false }),
    allItems("/api/v1/projects"),
  ]);
  if (version !== routeVersion) return;
  const params = new URLSearchParams(location.search),
    chosen = params.get("kind");
  const project = params.get("project");
  const projectQuery = project ? "&project=" + encodeURIComponent(project) : "";
  const current = workflows.find((flow) => flow.key === params.get("workflow"))?.key || (chosen === "design" ? "design" : "code");
  if (!chosen && !params.has("workflow")) {
    const modes = [
      { ...workflows[0], title: "Code Quality", description: "Review pasted code or upload a source file." },
      { key: "design", icon: "image", title: "Design Quality", description: "Review a screenshot, HTML/CSS or a UI element.", href: "/audit/new?kind=design" },
      { ...workflows[1], description: "Review a public page on desktop and mobile." },
      { ...workflows[2], description: "Review selected files and approve fixes in GitHub." },
    ];
    shell(`<section class="page">
      <div class="back-row"><a data-nav href="${project ? "/projects/" + encodeURIComponent(project) : "/projects"}">${icon("back")} ${project ? "Project history" : "Your projects"}</a></div>
      <div class="page-heading"><h1>What do you want<br>to check?</h1></div>
      <div class="modes">${modes.map((mode) => `<a class="mode ${mode.key}" data-nav href="${mode.href}${projectQuery}">
        <span class="mode-icon">${icon(mode.icon)}</span>
        <h2>${mode.title}</h2><p>${mode.description}</p>
        <span class="mode-go">${icon("arrow")}</span>
      </a>`).join("")}</div>
    </section>`);
    return;
  }
  shell(
    `<section class="page review-start">
      ${project ? `<div class="back-row"><a data-nav href="/projects/${encodeURIComponent(project)}">${icon("back")} Project history</a></div>` : ""}
      <div class="review-layout">
        <nav class="review-nav" aria-label="Review workflows">
          ${workflows.map((flow) => `<a class="review-choice" data-nav href="${flow.href}${projectQuery}" ${current === flow.key ? 'aria-current="page"' : ""}>${icon(flow.icon)}<span><strong>${flow.title}</strong></span>${icon("chevron")}</a>`).join("")}
          <a class="review-choice manual-choice" data-nav href="/audit/new?kind=design${projectQuery}" ${current === "design" ? 'aria-current="page"' : ""}>${icon("image")}<span><strong>Manual Design Review</strong></span>${icon("chevron")}</a>
        </nav>
        <div id="submission"></div>
      </div>
    </section>`,
  );
  const root = document.querySelector("#submission");
  const actions = { esc, navigate, createProject: (onCreated) => projectDialog(null, onCreated) };
  if (current === "repository") return repositoryForm(root, projects, params, actions);
  if (current === "website") return websiteForm(root, projects, params, actions);
  submission(current, caps, projects, params);
}
function submission(kind, caps, projects, params) {
  const saved = draft?.kind === kind ? draft : null;
  const selected = saved?.project_id || params.get("project") || "";
  document.querySelector("#submission").innerHTML =
    `<form id="audit-form" class="workspace compact-audit">
      <div class="workspace-top">
        <h1>${kind === "code" ? "Code Review" : "Manual Design Review"}</h1>
        <div class="audit-engine"><label for="engine">Analysis</label><select id="engine" name="engine"><option value="ai" ${!caps.ai_available ? "disabled" : ""}>AI review</option><option value="rules">Basic check</option></select></div>
      </div>
      <div id="input-fields"></div>
      <div class="audit-project two-col">
        <div class="field" ${projects.length ? "" : "hidden"}><label for="project">Save to project</label><select id="project" name="project_id"><option value="">Create a new project</option>${projects.map((p) => `<option value="${p.id}" ${p.id === selected ? "selected" : ""}>${esc(p.name)}</option>`).join("")}</select></div>
        <div class="field" id="new-project-field"><label for="project-name">Project name</label><input id="project-name" name="project_name" maxlength="100" placeholder="e.g. My portfolio" value="${esc(saved?.project_name || "")}" required></div>
      </div>
      <details class="audit-options" id="audit-options"><summary>Review settings</summary><div id="review-settings"></div></details>
      <div class="error" role="alert"></div>
      <div class="form-bottom"><small id="privacy-note"></small><button type="submit" class="btn primary" data-label="Start analysis">Start analysis ${icon("arrow")}</button></div>
    </form>`;
  const form = document.querySelector("#audit-form"),
    engine = form.elements.engine,
    project = form.elements.project_id;
  engine.value =
    saved?.engine === "ai" && caps.ai_available
      ? "ai"
      : saved?.engine === "rules"
        ? "rules"
        : caps.ai_available
          ? "ai"
          : "rules";
  function projectChange() {
    document.querySelector("#new-project-field").hidden = !!project.value;
    form.elements.project_name.required = !project.value;
  }
  project.onchange = projectChange;
  projectChange();
  const savedInput = { ...saved };
  function inputs() {
    const isAI = engine.value === "ai";
    const privacyNote = document.querySelector("#privacy-note");
    privacyNote.hidden = !isAI;
    privacyNote.textContent = isAI ? "Sends your input to DeepSeek." : "";
    const options = document.querySelector("#audit-options");
    options.hidden = kind === "design" && !isAI;
    document.querySelector("#review-settings").innerHTML =
      (kind === "code" || isAI
        ? `<div class="two-col"><div class="field"><label for="input-label">Submission name</label><input name="input_label" id="input-label" maxlength="150" value="${esc(savedInput.input_label || "")}" placeholder="${kind === "code" ? "e.g. checkout.py" : "e.g. Homepage desktop"}"></div>${kind === "code" ? `<div class="field"><label for="language">Language</label><select id="language" name="language">${(isAI ? ["auto", "Python", "JavaScript", "TypeScript", "HTML / CSS", "Java", "Go", "Other"] : ["Python"]).map((l) => `<option ${savedInput.language === l ? "selected" : ""}>${l}</option>`).join("")}</select></div>` : "<div></div>"}</div>`
        : "") +
      (isAI
        ? `<div class="field"><label for="context">Context (optional)</label><textarea id="context" name="context" maxlength="2000" rows="3" placeholder="What should we focus on?">${esc(savedInput.context || "")}</textarea></div>`
        : "");
    document.querySelector("#input-fields").innerHTML =
      (kind === "design" && isAI
        ? `<div class="field"><label for="screenshot">Screenshot</label><div class="upload-area">${icon("image")}<p>A fresh perspective on the interface you’ve built.</p><input type="file" id="screenshot" accept="image/png,image/jpeg,image/webp" aria-label="Upload design screenshot"><small>PNG, JPEG or WebP · up to 2 MiB</small><div id="preview"></div></div></div>`
        : "") +
      (kind === "code" || isAI
        ? `<div class="field"><div class="field-label-row"><label for="source">${kind === "code" ? "Source code" : "HTML / CSS (optional if you upload a screenshot)"}</label><button class="inline-btn" id="example" type="button">Use example</button></div><textarea class="code" rows="5" id="source" name="source" maxlength="${isAI ? 40000 : 50000}" spellcheck="false" placeholder="${kind === "code" ? "Paste your source code here…" : "Paste the HTML and CSS you want reviewed…"}" ${kind === "code" ? "required" : ""}>${esc(savedInput.source || "")}</textarea>${kind === "code" ? '<input class="source-upload" type="file" id="code-file" accept=".py,.js,.ts,.tsx,.jsx,.html,.css,.java,.go,.txt,.rs,.php,.rb,.c,.cpp,.json" aria-label="Upload source file">' : ""}</div>`
        : basicDesignFields());
    if (!isAI && kind === "design" && saved) {
      for (const name of [
        "element_kind",
        "element_label",
        "text_color",
        "background_color",
        "font_size",
        "width",
        "height",
      ]) {
        if (saved[name] !== undefined) form.elements[name].value = saved[name];
      }
    }
    let screenshot = saved?.screenshot || null;
    function preview() {
      const box = document.querySelector("#preview");
      if (!box) return;
      box.replaceChildren();
      if (screenshot) {
        const image = new Image();
        image.src = screenshot;
        image.alt = "Your selected design screenshot";
        image.className = "image-preview";
        box.append(image);
        const remove = document.createElement("button");
        remove.type = "button";
        remove.textContent = "Remove image";
        remove.className = "inline-btn";
        remove.onclick = () => {
          screenshot = null;
          document.querySelector("#screenshot").value = "";
          preview();
        };
        box.append(remove);
      }
    }
    preview();
    const upload = document.querySelector("#screenshot");
    if (upload)
      upload.onchange = async () => {
        const file = upload.files[0];
        if (!file) return;
        if (
          file.size > 2097152 ||
          !["image/png", "image/jpeg", "image/webp"].includes(file.type)
        ) {
          upload.value = "";
          return showError(form, "Choose a PNG, JPEG or WebP up to 2 MiB.");
        }
        try {
          screenshot = await readDataURL(file);
          preview();
        } catch {
          showError(form, "Could not read the image. Please choose it again.");
        }
      };
    const sourceFile = document.querySelector("#code-file");
    if (sourceFile)
      sourceFile.onchange = async () => {
        const f = sourceFile.files[0];
        if (!f) return;
        if (f.size > 160000)
          return showError(
            form,
            "The source file is too large. Paste a focused snippet instead.",
          );
        try {
          const text = await f.text();
          if (text.length > (isAI ? 40000 : 50000) || text.includes("\u0000"))
            return showError(
              form,
              "Use a plain-text source file within the character limit.",
            );
          form.elements.source.value = text;
          if (!form.elements.input_label.value)
            form.elements.input_label.value = f.name;
        } catch {
          showError(form, "Could not read this file.");
        }
      };
    const example = document.querySelector("#example");
    if (example)
      example.onclick = () => {
        form.elements.source.value =
          kind === "code"
            ? `import sqlite3\n\ndef find_user(name):\n    db = sqlite3.connect("app.db")\n    return db.execute("SELECT * FROM users WHERE name = '" + name + "'").fetchone()\n\npassword = "demo-only-secret"\neval(input("Enter expression: "))`
            : `<!doctype html>\n<html><head><title>Shop</title>\n<style>body{background:#fff;color:#bbb;font-size:11px}\nbutton{width:25px;height:25px}</style></head>\n<body><h3>Checkout</h3><input placeholder="Email"><button></button>\n<img src="product.jpg"><div onclick="pay()">Pay now</div></body></html>`;
      };
    form.onsubmit = async (e) => {
      e.preventDefault();
      const values = Object.fromEntries(new FormData(form));
      values.kind = kind;
      values.screenshot = screenshot;
      values.project_name = values.project_name?.trim();
      if (!values.project_id && !values.project_name)
        return showError(form, "Give your new project a name.");
      if (isAI && kind === "design" && !values.source.trim() && !screenshot)
        return showError(
          form,
          "Add a screenshot or HTML/CSS to start your design review.",
        );
      if (kind === "code" && !values.source.trim())
        return showError(form, "Paste some code to review.");
      draft = values;
      await runAudit(values, projects);
    };
  }
  engine.onchange = () => {
    const current = Object.fromEntries(new FormData(form));
    if (current.source !== undefined) savedInput.source = current.source;
    if (current.input_label !== undefined) savedInput.input_label = current.input_label;
    if (current.context !== undefined) savedInput.context = current.context;
    if (current.language !== undefined) savedInput.language = current.language;
    inputs();
  };
  inputs();
}
function basicDesignFields() {
  return `<p class="muted" style="font-size:.9rem;margin-bottom:22px">Check one UI element.</p><div class="two-col"><div class="field"><label for="element-kind">Element</label><select name="element_kind" id="element-kind"><option>button</option><option>input</option><option>link</option><option>text</option></select></div><div class="field"><label for="element-label">Visible label</label><input name="element_label" id="element-label" maxlength="200" placeholder="e.g. Continue"></div></div><div class="two-col"><div class="field"><label for="text-color">Text color</label><input id="text-color" name="text_color" type="color" value="#777777"></div><div class="field"><label for="background-color">Background color</label><input id="background-color" name="background_color" type="color" value="#ffffff"></div></div><div class="two-col"><div class="field"><label for="font-size">Font size (px)</label><input id="font-size" name="font_size" type="number" min="1" max="200" value="12" required></div><div class="two-col"><div class="field"><label for="width">Width (px)</label><input id="width" name="width" type="number" min="1" max="10000" value="30" required></div><div class="field"><label for="height">Height (px)</label><input id="height" name="height" type="number" min="1" max="10000" value="30" required></div></div></div>`;
}
function readDataURL(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}
async function runAudit(values, projects) {
  if (activeRun) return;
  activeRun = { values, stage: "Preparing submission…", started: Date.now() };
  navigate("/analyzing");
  try {
    let project = values.project_id
      ? projects.find((p) => p.id === values.project_id)
      : null;
    if (!project) {
      project = await api("/api/v1/projects", {
        method: "POST",
        body: { name: values.project_name },
      });
      draft.project_id = project.id;
    }
    activeRun.stage =
      values.engine === "ai"
        ? "Analyzing with DeepSeek…"
        : "Running basic checks…";
    analysisStatus();
    const body =
      values.engine === "ai"
        ? {
            kind: values.kind,
            source: values.source || "",
            language: values.language || "auto",
            context: values.context || "",
            input_label:
              values.input_label?.trim() ||
              (values.kind === "code"
                ? "Code submission"
                : "Design submission"),
            screenshot: values.screenshot || null,
          }
        : values.kind === "code"
          ? {
              kind: "code",
              source: values.source,
              input_label: values.input_label || "",
            }
          : {
              kind: "design",
              elements: [
                {
                  kind: values.element_kind,
                  label: values.element_label,
                  text_color: values.text_color,
                  background_color: values.background_color,
                  font_size: Number(values.font_size),
                  width: Number(values.width),
                  height: Number(values.height),
                },
              ],
            };
    const result = await api(
      `/api/v1/projects/${project.id}/${values.engine === "ai" ? "ai-audits" : "audits"}`,
      { method: "POST", body },
    );
    activeRun = null;
    draft = null;
    navigate(`/reports/${result.id}`, true);
  } catch (error) {
    activeRun = null;
    if (error.status === 401) {
      navigate("/login", true);
      return;
    }
    const box = document.querySelector("#analysis-error");
    if (box) {
      box.innerHTML = `<div class="error" role="alert">${esc(error.message)}</div><a data-nav class="btn primary" href="/audit/new?kind=${values.kind}">Back to your submission</a> <a data-nav class="btn" href="/projects">Check history</a>`;
      document.querySelector("#analysis-title").textContent =
        "Let’s try that again.";
      stopMesh();
      document.querySelector(".analysis-body").hidden = true;
    } else toast(error.message);
  }
}
function analysisStatus() {
  const el = document.querySelector("#analysis-stage");
  if (el && activeRun) el.textContent = activeRun.stage;
}
function analysisPage() {
  if (!activeRun) {
    shell(
      `<section class="page">${empty("Pick up your review.", "If you refreshed during an analysis, check your project history for the saved result.", "View projects", "/projects")}</section>`,
    );
    return;
  }
  shell(
    `<section class="page analysis">
      <h1 id="analysis-title">Checking your ${activeRun.values.kind === "code" ? "code" : "design"}…</h1>
      <div class="analysis-body">
        <canvas class="mesh" aria-hidden="true"></canvas>
        <p class="analysis-progress" role="status"><span class="step-dot" aria-hidden="true"></span><span id="analysis-stage">${esc(activeRun.stage)}</span></p>
      </div>
      <div id="analysis-error"></div>
    </section>`,
  );
  mountMesh(true);
}
async function projectsPage(version) {
  loading();
  const params = new URLSearchParams(location.search),
    offset = Math.max(0, Number(params.get("offset")) || 0),
    search = params.get("search") || "";
  const page = await api(
    `/api/v1/projects?limit=12&offset=${offset}&search=${encodeURIComponent(search)}`,
  );
  if (version !== routeVersion) return;
  shell(
    `<section class="page"><div class="page-title-row"><div><span class="eyebrow">Your workspace</span><h1>Room to improve.</h1><p>${page.total} project${page.total !== 1 ? "s" : ""} · Code and design, in one place.</p></div><button class="btn primary" id="create-project">${icon("plus")} New project</button></div><form id="search-form" class="search-row"><input aria-label="Search projects" name="search" value="${esc(search)}" placeholder="Find a project…"><button class="btn" type="submit">Search</button></form>${page.items.length ? `<div class="project-grid">${page.items.map((p) => `<a data-nav href="/projects/${p.id}" class="project-card">${icon("folder")}<h2>${esc(p.name)}</h2><p>${esc(p.description)}</p><div class="card-bottom"><small>${esc(new Date(p.created_at).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }))}</small>${icon("chevron")}</div></a>`).join("")}</div>` : `<p class="project-empty">${search ? "No projects match your search." : "No projects yet."}</p>`}<div class="pagination">${offset ? `<a class="btn small" data-nav href="/projects?offset=${Math.max(0, offset - 12)}&search=${encodeURIComponent(search)}">Previous</a>` : ""}${offset + 12 < page.total ? `<a class="btn small" data-nav href="/projects?offset=${offset + 12}&search=${encodeURIComponent(search)}">Next</a>` : ""}</div></section>`,
  );
  document.querySelector("#create-project").onclick = () => projectDialog();
  document.querySelector("#search-form").onsubmit = (e) => {
    e.preventDefault();
    navigate(
      `/projects?search=${encodeURIComponent(new FormData(e.currentTarget).get("search"))}`,
    );
  };
}
async function projectPage(id, version) {
  loading();
  const [project, audits, reviews] = await Promise.all([
    api(`/api/v1/projects/${id}`),
    allItems(`/api/v1/projects/${id}/audits`),
    api(`/api/v1/projects/${id}/reviews`),
  ]);
  if (version !== routeVersion) return;
  const reviewTypes = {
    code: "Code Review",
    design: "Manual Design Review",
    website: "Live Website Review",
    repository: "Repository AutoFix",
  };
  const history = [
    ...audits.map((audit) => ({
      ...audit, href: `/reports/${audit.id}`, title: audit.input_label,
      score: audit.initial_score,
    })),
    ...reviews.map((review) => ({
      ...review, href: `/${review.kind === "website" ? "website-reviews" : "reviews"}/${review.id}`,
      title: review.label,
    })),
  ].sort((left, right) => new Date(right.created_at) - new Date(left.created_at));
  shell(
    `<section class="page">
      <div class="back-row"><a data-nav href="/projects">${icon("back")} All projects</a></div>
      <div class="page-title-row">
        <div><h1 class="wrap">${esc(project.name)}</h1>${project.description ? `<p class="wrap">${esc(project.description)}</p>` : ""}</div>
        <div class="header-actions"><button id="edit-project" class="btn">Edit</button><a class="btn primary" data-nav href="/audit/new?project=${id}">${icon("plus")} New review</a></div>
      </div>
      ${history.length ? `<div class="section-title project-history-heading"><h2>Review history</h2><div class="filter-row"><label for="kind-filter">Review type</label><select id="kind-filter"><option value="all">All reviews</option>${Object.entries(reviewTypes).map(([kind, label]) => `<option value="${kind}">${label}</option>`).join("")}</select></div></div><div id="audit-list" class="audit-list"></div>` : '<p class="project-empty">No reviews yet.</p>'}
      <div class="project-actions"><button class="btn text" id="delete-project">Delete project</button></div>
    </section>`,
  );
  const filter = document.querySelector("#kind-filter");
  if (filter) {
    const list = document.querySelector("#audit-list");
    const showHistory = () => {
      list.innerHTML = history
        .filter((review) => filter.value === "all" || review.kind === filter.value)
        .map((review) => `<a data-nav href="${esc(review.href)}" class="audit-row">
          ${review.score === undefined ? "" : `<span class="audit-score" aria-label="Initial score ${review.score} out of 5">${review.score}/5</span>`}
          <div class="audit-info"><h3 class="wrap">${esc(review.title || reviewTypes[review.kind])}</h3><p>${reviewTypes[review.kind]} ? ${esc(date(review.created_at))}</p></div>
          ${icon("chevron")}
        </a>`).join("") || '<p class="project-empty">No reviews of this type.</p>';
    };
    filter.onchange = showHistory;
    showHistory();
  }
  document.querySelector("#edit-project").onclick = () =>
    projectDialog(project);
  document.querySelector("#delete-project").onclick = () =>
    dialog({
      title: "Delete this project?",
      description: `“${project.name}” and its saved reviews will be permanently removed.`,
      fields: "",
      label: "Delete project",
      danger: true,
      submit: async () => {
        await api(`/api/v1/projects/${id}`, { method: "DELETE" });
        toast("Project deleted.");
        navigate("/projects");
      },
    });
}
function dialog({
  title,
  description = "",
  fields = "",
  label = "Save",
  danger = false,
  submit,
}) {
  modal.innerHTML = `<form id="dialog-form"><h2>${esc(title)}</h2>${description ? `<p>${esc(description)}</p>` : ""}${fields}<div class="error" role="alert"></div><div class="actions"><button type="button" id="dialog-cancel" class="btn">Cancel</button><button type="submit" class="btn ${danger ? "danger" : "primary"}" data-label="${esc(label)}">${esc(label)}</button></div></form>`;
  modal.showModal();
  document.querySelector("#dialog-cancel").onclick = () => modal.close();
  document.querySelector("#dialog-form").onsubmit = async (e) => {
    e.preventDefault();
    const f = e.currentTarget;
    busy(f, true);
    try {
      await submit(Object.fromEntries(new FormData(f)));
      modal.close();
    } catch (error) {
      showError(f, error);
    } finally {
      busy(f, false);
    }
  };
}
function projectDialog(project = null, onSaved = (p) => navigate(`/projects/${p.id}`)) {
  dialog({
    title: project ? "Edit project" : "Create a project",
    fields: `<div class="field"><label for="name">Project name</label><input id="name" name="name" maxlength="100" value="${esc(project?.name || "")}" required></div><div class="field"><label for="description">Description <span class="muted">Optional</span></label><textarea id="description" name="description" maxlength="2000">${esc(project?.description || "")}</textarea></div>`,
    label: project ? "Save changes" : "Create project",
    submit: async (body) => {
      body.name = body.name.trim();
      if (!body.name) throw new Error("Give the project a name.");
      const p = await api(
        `/api/v1/projects${project ? "/" + project.id : ""}`,
        { method: project ? "PATCH" : "POST", body },
      );
      toast(project ? "Project updated." : "Project created.");
      onSaved(p);
    },
  });
}
async function reportPage(id, version) {
  loading("Opening your report…");
  const [audit, report, findings] = await Promise.all([
    api(`/api/v1/audits/${id}`),
    api(`/api/v1/audits/${id}/report`),
    allItems(`/api/v1/audits/${id}/findings`),
  ]);
  const project = await api(`/api/v1/projects/${audit.project_id}`);
  if (version !== routeVersion) return;
  const sort = { critical: 0, high: 1, medium: 2, low: 3 };
  findings.sort(
    (a, b) =>
      (a.status === "resolved") - (b.status === "resolved") ||
      sort[a.severity] - sort[b.severity],
  );
  shell(
    `<div class="report-layout"><aside class="sidebar" aria-label="Report navigation"><button class="side-item active" id="overview-tab">${icon("overview")} Overview</button><button class="side-item" id="issues-tab">${icon("issue")} Findings <small>${findings.length}</small></button><a data-nav href="/projects/${project.id}" class="side-item">${icon("folder")} Project history</a><a data-nav href="/audit/new?project=${project.id}" class="side-item side-bottom">${icon("plus")} New audit</a></aside><section class="report-content"><div class="report-header"><div><h1>${esc(project.name)} <span class="muted">/</span> ${esc(audit.input_label || (audit.kind === "code" ? "Code review" : "Design review"))}</h1><div class="report-meta"><span>${esc(date(audit.created_at))}</span><span>${audit.kind === "code" ? "Code quality" : "Design quality"}</span><span>${audit.analyzer === "deepseek" ? "DeepSeek AI" : "Rule-based check"}</span></div></div><div class="header-actions"><button id="copy-link" class="btn square small" aria-label="Copy private report link" title="Copy private link">${icon("link")}</button><button id="export" class="btn square small" aria-label="Download report" title="Download JSON report">${icon("download")}</button></div></div><div id="overview"><div class="report-summary"><div class="score-panel"><div class="score-ring" style="--score:${report.current_score}"><svg viewBox="0 0 225 225" aria-hidden="true"><circle class="track" cx="112.5" cy="112.5" r="100"/><circle class="value" cx="112.5" cy="112.5" r="100"/></svg><div class="score-number">${report.current_score}<small>/ 5</small></div></div><p class="score-caption">Current score · initially ${report.initial_score}</p></div><div class="metrics">${Object.entries(
      report.category_scores,
    )
      .map(
        ([key, value]) =>
          `<div class="metric">${icon(categoryIcon[key])}<span class="metric-label">${labels[key] || esc(key)}</span><strong>${value}/5</strong><span class="meter" aria-hidden="true"><span style="--width:${value * 20}%;--bar:${value >= 4 ? "#a3d9b1" : value >= 2.5 ? "#dcc382" : "#e49b98"}"></span></span></div>`,
      )
      .join(
        "",
      )}</div></div><div class="summary-box" ${!audit.summary ? "hidden" : ""}><h3>${icon(audit.analyzer === "deepseek" ? "spark" : "shield")}Summary</h3><p>${esc(audit.summary || "")}</p></div></div><section id="findings-section"><div class="section-title"><h2>Findings <span class="muted">· ${report.open_count} open / ${report.resolved_count} resolved</span></h2><div class="filter-row"><select id="status-filter" aria-label="Filter findings by status"><option value="all">All statuses</option><option value="open">Open</option><option value="resolved">Resolved</option></select><select id="severity-filter" aria-label="Filter findings by severity"><option value="all">All severities</option><option value="critical">Critical</option><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option></select></div></div><div id="findings-list"></div></section><details class="method-note"><summary>How scoring works</summary><p>Start at 5. Low, medium, high and critical findings deduct 0.25, 0.5, 1 and 1.5. A 5 means no open findings in the reviewed material. Run a new review to verify fixes.${audit.analyzer === "deepseek" ? `<br>AI-assisted observations · ${esc(audit.model)} · based only on the submitted material.` : ""}</p></section></div>`,
    "report",
  );
  function drawFindings() {
    const status = document.querySelector("#status-filter").value,
      severity = document.querySelector("#severity-filter").value;
    const list = findings.filter(
      (f) =>
        (status === "all" || f.status === status) &&
        (severity === "all" || f.severity === severity),
    );
    document.querySelector("#findings-list").innerHTML =
      list
        .map(
          (f) =>
            `<details class="issue"><summary><span class="severity-dot ${f.status === "resolved" ? "resolved" : f.severity}">${f.status === "resolved" ? "✓" : "!"}</span><span class="issue-title">${esc(f.description)}</span><span class="severity-badge ${f.status === "resolved" ? "resolved" : f.severity}">${f.status === "resolved" ? "Resolved" : f.severity}</span></summary><div class="issue-body"><div class="eyebrow">${labels[f.category] || "Best practices"} · Recommended next step</div><p>${esc(f.recommendation)}</p>${f.resolution_note ? `<div class="resolution">${esc(f.resolution_note)}</div>` : ""}<button class="btn small resolve" data-id="${f.id}">${f.status === "resolved" ? "Reopen finding" : "Mark as resolved"}</button></div></details>`,
        )
        .join("") ||
      `<div class="empty" style="padding:35px">${icon("check")}<h2 style="font-size:2rem">${findings.length ? "Nothing in this view." : "No findings recorded."}</h2><p>${findings.length ? "Try a different filter." : "Keep testing. An automated review can’t cover everything."}</p></div>`;
    document.querySelectorAll(".resolve").forEach(
      (button) =>
        (button.onclick = () => {
          const f = findings.find((f) => f.id === button.dataset.id);
          dialog({
            title:
              f.status === "open"
                ? "What did you improve?"
                : "Reopen this finding?",
            description:
              f.status === "open"
                ? "Add a short note about your fix. To verify the change, run a new audit."
                : "This finding will count toward your open issues again.",
            fields:
              f.status === "open"
                ? '<div class="field"><label for="resolution">Resolution note</label><textarea id="resolution" name="resolution_note" maxlength="1000" required placeholder="Describe what you changed…"></textarea></div>'
                : "",
            label: f.status === "open" ? "Mark resolved" : "Reopen finding",
            submit: async (body) => {
              await api(`/api/v1/audits/${id}/findings/${f.id}`, {
                method: "PATCH",
                body:
                  f.status === "open"
                    ? {
                        status: "resolved",
                        resolution_note: body.resolution_note,
                      }
                    : { status: "open" },
              });
              toast(
                f.status === "open"
                  ? "Finding resolved. Score updated."
                  : "Finding reopened.",
              );
              await render();
            },
          });
        }),
    );
  }
  drawFindings();
  document.querySelector("#status-filter").onchange = drawFindings;
  document.querySelector("#severity-filter").onchange = drawFindings;
  function tab(issues) {
    document.querySelector("#overview").hidden = issues;
    document.querySelector("#overview-tab").classList.toggle("active", !issues);
    document.querySelector("#issues-tab").classList.toggle("active", issues);
  }
  document.querySelector("#issues-tab").onclick = () => tab(true);
  document.querySelector("#overview-tab").onclick = () => tab(false);
  document.querySelector("#copy-link").onclick = async () => {
    try {
      await navigator.clipboard.writeText(location.href);
      toast("Private link copied. Only your account can open it.");
    } catch {
      toast("Copy the report address from your browser.");
    }
  };
  document.querySelector("#export").onclick = () => {
    const data = {
      project,
      audit,
      report,
      findings,
      exported_at: new Date().toISOString(),
    };
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = `bitrate-${audit.kind}-${id.slice(0, 8)}.json`;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    toast("Report export started.");
  };
}
document.addEventListener("click", (e) => {
  const link = e.target.closest("a[data-nav]");
  if (link && !e.metaKey && !e.ctrlKey && !e.shiftKey && e.button === 0) {
    e.preventDefault();
    navigate(link.getAttribute("href"));
  }
  if (e.target.closest("[data-action=logout]")) {
    if (activeRun)
      return toast("Wait for your analysis to finish before signing out.");
    clearSession();
    forgetRepository();
    draft = null;
    toast("Signed out.");
    navigate("/login");
  }
});
window.addEventListener("popstate", () => {
  if (activeRun) {
    history.pushState({}, "", "/analyzing");
    return;
  }
  render();
});
window.addEventListener("session-expired", () => {
  if (currentRoute() === "/login" || currentRoute() === "/register") return;
  activeRun = null;
  sessionStorage.setItem(
    "bitrate.next",
    currentRoute() === "/analyzing"
      ? "/audit/new"
      : location.pathname + location.search,
  );
  toast("Your session expired. Please sign in again.");
  navigate("/login", true);
});
window.addEventListener("beforeunload", (e) => {
  if (activeRun) {
    e.preventDefault();
    e.returnValue = "";
  }
});
render();
