function getCookie(name) {
    const value = `; ${document.cookie}`;
    const parts = value.split(`; ${name}=`);
    if (parts.length !== 2) return null;
    return parts.pop().split(";").shift();
}

async function apiFetch(path, options = {}) {
    const opts = {...options};
    opts.credentials = "include"; // send/receive HttpOnly JWT cookies

    opts.headers = opts.headers ? {...opts.headers} : {};

    const method = (opts.method || "GET").toUpperCase();
    const unsafe = ["POST", "PUT", "PATCH", "DELETE"].includes(method);

    // Flask-JWT-Extended cookie CSRF uses this cookie name by default:
    const csrf = getCookie("csrf_access_token");
    if (unsafe && csrf) {
        opts.headers["X-CSRF-TOKEN"] = csrf;
    }

    const res = await fetch(path, opts);
    const contentType = res.headers.get("content-type") || "";
    const data = contentType.includes("application/json") ? await res.json() : await res.text();

    if (!res.ok) {
        const msg = typeof data === "string" ? data : JSON.stringify(data);
        throw new Error(`${res.status} ${res.statusText}: ${msg}`);
    }

    return data;
}

async function refreshWhoAmI() {
    const el = document.getElementById("whoami");
    if (!el) return;

    const freelancerSection = document.getElementById("freelancerSection");
    const companySection = document.getElementById("companySection");

    if (freelancerSection) freelancerSection.hidden = true;
    if (companySection) companySection.hidden = true;

    try {
        const data = await apiFetch("/api/auth/me");
        el.textContent = `Logged in as ${data.user.email} (role: ${data.user.role}, id: ${data.user.id})`;

        const role = (data.user.role || "").toLowerCase();

        if (role === "freelancer") {
            if (freelancerSection) freelancerSection.hidden = false;

            initResumeUpload();
            initFreelancerMatchingButtons();
        } else if (role === "poster") {
            if (companySection) companySection.hidden = false;

            initCompanySettingsForm();
            initJobForm();
            initCompanyJobsList();
            initCompanyMatchingButtons();
        } else {
            el.textContent += " (no dashboard sections for this role)";
        }
    } catch (e) {
        el.textContent = "Not logged in.";
        if (freelancerSection) freelancerSection.hidden = true;
        if (companySection) companySection.hidden = true;
    }
}

let companySettingsInitialized = false;

function initCompanySettingsForm() {
    if (companySettingsInitialized) return;

    const form = document.getElementById("companySettingsForm");
    const btnLoad = document.getElementById("btnLoadCompanySettings");
    if (!form || !btnLoad) return;

    const companySection = document.getElementById("companySection");
    if (companySection && companySection.hidden) return;

    companySettingsInitialized = true;

    const out = document.getElementById("companyOut");

    async function loadSettings() {
        if (out) out.textContent = "Loading company settings...";
        try {
            const data = await apiFetch("/api/posters/company");
            const c = (data && data.company) ? data.company : null;

            if (!c) {
                if (out) out.textContent = "No company found for your user account.";
                return;
            }

            form.company_name.value = c.company_name || "";
            form.website.value = c.website || "";
            form.location.value = c.location || "";
            form.contact_name.value = c.contact_name || "";
            form.contact_email.value = c.contact_email || "";

            if (out) out.textContent = "Company settings loaded.";
        } catch (e) {
            if (out) out.textContent = String(e);
        }
    }

    btnLoad.addEventListener("click", loadSettings);

    form.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        if (out) out.textContent = "Saving company settings...";

        const payload = {
            company_name: String(form.company_name.value || "").trim(),
            website: String(form.website.value || "").trim(),
            location: String(form.location.value || "").trim(),
            contact_name: String(form.contact_name.value || "").trim(),
            contact_email: String(form.contact_email.value || "").trim(),
        };

        try {
            const data = await apiFetch("/api/posters/company", {
                method: "PUT",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify(payload),
            });
            if (out) out.textContent = JSON.stringify(data, null, 2);
        } catch (e) {
            if (out) out.textContent = String(e);
        }
    });

    // auto-load on first init (so it's persistent on dashboard)
    loadSettings();
}

let jobFormInitialized = false;

function initJobForm() {
    if (jobFormInitialized) return;

    const form = document.getElementById("jobForm");
    if (!form) return;

    const companySection = document.getElementById("companySection");
    if (companySection && companySection.hidden) return;

    jobFormInitialized = true;

    const out = document.getElementById("companyOut");

    form.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        if (out) out.textContent = "Creating job...";

        const fd = new FormData(form);

        const title = String(fd.get("title") || "").trim();
        const description = String(fd.get("description") || "").trim();

        const location = String(fd.get("location") || "").trim();
        const workMode = String(fd.get("work_mode") || "").trim();

        const contactEmail = String(fd.get("contact_email") || "").trim();
        const contactPhone = String(fd.get("contact_phone") || "").trim();

        const techStackRaw = String(fd.get("tech_stack") || "");
        const techStack = techStackRaw
            .split(",")
            .map(s => s.trim())
            .filter(Boolean);

        const payload = {
            jobs: [
                {
                    title: title,
                    description: description,
                    location: location || null,
                    work_mode: workMode || null,
                    contact_email: contactEmail || null,
                    contact_phone: contactPhone || null,
                    tech_stack: techStack,
                    requirements: {}
                }
            ]
        };

        try {
            const data = await apiFetch("/api/posters/company/jobs/bulk", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify(payload),
            });
            if (out) out.textContent = JSON.stringify(data, null, 2);
            form.reset();
        } catch (e) {
            if (out) out.textContent = String(e);
        }
    });
}

let companyJobsInitialized = false;

function initCompanyJobsList() {
    if (companyJobsInitialized) return;

    const btn = document.getElementById("btnLoadMyJobs");
    if (!btn) return;

    const companySection = document.getElementById("companySection");
    if (companySection && companySection.hidden) return;

    companyJobsInitialized = true;

    const out = document.getElementById("companyOut");

    btn.addEventListener("click", async () => {
        if (out) out.textContent = "Loading jobs...";
        try {
            const data = await apiFetch("/api/posters/company/jobs?page=1&per_page=50");
            const jobs = Array.isArray(data.jobs) ? data.jobs : [];

            if (!jobs.length) {
                if (out) out.textContent = "No jobs yet.";
                return;
            }

            const lines = [];
            lines.push(`Jobs (${jobs.length}):`);
            lines.push("");

            for (const j of jobs) {
                lines.push(`#${j.id} — ${j.title}`);

                if (j.location) lines.push(`  Location: ${j.location}`);
                if (j.work_mode) lines.push(`  Work mode: ${j.work_mode}`);

                const stack = Array.isArray(j.tech_stack) ? j.tech_stack.filter(Boolean) : [];
                if (stack.length) lines.push(`  Tech stack: ${stack.join(", ")}`);

                const req = (j.requirements && typeof j.requirements === "object") ? j.requirements : null;
                if (req) {
                    const must = Array.isArray(req.must) ? req.must : [];
                    const nice = Array.isArray(req.nice) ? req.nice : [];
                    if (must.length) lines.push(`  Requirements (must): ${must.join(", ")}`);
                    if (nice.length) lines.push(`  Requirements (nice): ${nice.join(", ")}`);
                }

                const desc = String(j.description || "").trim();
                if (desc) {
                    lines.push("  Description:");
                    lines.push(`  ${desc.replace(/\n/g, "\n  ")}`);
                }

                lines.push(`  Created: ${j.created_at}`);
                lines.push("");
            }

            if (out) out.textContent = lines.join("\n");
        } catch (e) {
            if (out) out.textContent = String(e);
        }
    });
}

function initRegisterForm() {
    const form = document.getElementById("registerForm");
    if (!form) return;

    const out = document.getElementById("registerOut");
    const roleSelect = document.getElementById("registerRole");

    const params = new URLSearchParams(window.location.search);
    const role = params.get("role");
    if (role && roleSelect) roleSelect.value = role;

    form.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        if (out) out.textContent = "Registering...";

        const fd = new FormData(form);
        const payload = {
            role: fd.get("role"), email: fd.get("email"), password: fd.get("password"),
        };

        // Route posters through the poster registration endpoint so company + OWNER membership is created.
        const chosenRole = String(payload.role || "").toLowerCase();
        const registerEndpoint = chosenRole === "poster" ? "/api/posters/register" : "/api/auth/register";

        try {
            const data = await apiFetch(registerEndpoint, {
                method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload),
            });
            if (out) out.textContent = JSON.stringify(data, null, 2);
            window.location.href = "/login";
        } catch (e) {
            if (out) out.textContent = String(e);
        }
    });
}

function initLoginForm() {
    const form = document.getElementById("loginForm");
    if (!form) return;

    const out = document.getElementById("loginOut");

    form.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        if (out) out.textContent = "Logging in...";

        const fd = new FormData(form);
        const payload = {
            email: fd.get("email"), password: fd.get("password"),
        };

        try {
            const data = await apiFetch("/api/auth/login", {
                method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload),
            });
            if (out) out.textContent = JSON.stringify(data, null, 2);
            window.location.href = "/dashboard";
        } catch (e) {
            if (out) out.textContent = String(e);
        }
    });
}

function initLogoutButton() {
    const btn = document.getElementById("btnLogout");
    if (!btn) return;

    btn.addEventListener("click", async () => {
        try {
            await apiFetch("/api/auth/logout", {method: "POST"});
            window.location.href = "/";
        } catch (e) {
            alert(String(e));
        }
    });
}

let resumeUploadInitialized = false;

function initResumeUpload() {
    if (resumeUploadInitialized) return;

    const form = document.getElementById("resumeForm");
    if (!form) return;

    const freelancerSection = document.getElementById("freelancerSection");
    if (freelancerSection && freelancerSection.hidden) return;

    resumeUploadInitialized = true;

    const out = document.getElementById("freelancerOut");

    function renderResumeUploadResult(data) {
        if (!out) return;

        if (!data || typeof data !== "object") {
            out.textContent = String(data);
            return;
        }

        const hasFound = Array.isArray(data.skills_found);
        const hasAdded = Array.isArray(data.skills_added);

        if (!hasFound && !hasAdded) {
            out.textContent = JSON.stringify(data, null, 2);
            return;
        }

        const resume = data.resume || {};
        const parseStatus = resume.parse_status || "(unknown)";
        const warnings = Array.isArray(resume.warnings) ? resume.warnings : [];

        const skillsFound = hasFound ? data.skills_found : [];
        const skillsAdded = hasAdded ? data.skills_added : [];

        const lines = [];
        lines.push(`Uploaded: ${data.uploaded === true ? "true" : "false"}`);
        lines.push(`Parse status: ${parseStatus}`);
        if (warnings.length) lines.push(`Warnings: ${warnings.join(", ")}`);
        lines.push("");
        lines.push(`Skills found (${skillsFound.length}):`);
        lines.push(skillsFound.length ? `- ${skillsFound.join("\n- ")}` : "- (none)");
        lines.push("");
        lines.push(`Skills added (${skillsAdded.length}):`);
        lines.push(skillsAdded.length ? `- ${skillsAdded.join("\n- ")}` : "- (none)");

        out.textContent = lines.join("\n");
    }

    form.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        if (out) out.textContent = "Uploading resume...";

        const fd = new FormData(form);

        try {
            const data = await apiFetch("/api/freelancers/me/resume", {
                method: "POST", body: fd,
            });
            renderResumeUploadResult(data);
        } catch (e) {
            if (out) out.textContent = String(e);
        }
    });
}

let freelancerMatchingInitialized = false;
let companyMatchingInitialized = false;

function initFreelancerMatchingButtons() {
    if (freelancerMatchingInitialized) return;
    freelancerMatchingInitialized = true;

    const btnRF = document.getElementById("btnRecomputeFreelancer");
    const btnRS = document.getElementById("btnRecomputeSkillsFromLatestResume");
    const btnLF = document.getElementById("btnLoadFreelancerReport");
    const outF = document.getElementById("freelancerOut");

    const table = document.getElementById("freelancerJobsTable");
    const tbody = document.getElementById("freelancerJobsTableBody");

    if (btnLF) {
    btnLF.addEventListener("click", async () => {
        if (outF) outF.textContent = "Loading freelancer report...";
        if (table) table.hidden = true;
        if (tbody) tbody.innerHTML = "";

        try {
            const data = await apiFetch("/api/matching/freelancer/jobs?min_score=0.0001&page=1&page_size=50");
            const items = Array.isArray(data.items) ? data.items : [];

            if (!items.length) {
                if (outF) outF.textContent = "No matching jobs yet. (Try recompute.)";
                return;
            }

            for (const it of items) {
                const job = it.job || {};
                const stack = Array.isArray(job.tech_stack) ? job.tech_stack : [];

                const score = String(it.score ?? "");
                const companyName = String(job.company_name ?? "");
                const title = String(job.title ?? "");
                const location = String(job.location ?? "");
                const workMode = String(job.work_mode ?? "");
                const techStack = stack.join(", ");
                const contact = [job.contact_email, job.contact_phone].filter(Boolean).join(" / ");

                const tr = document.createElement("tr");

                const tdScore = document.createElement("td");
                tdScore.textContent = score;

                const tdCompany = document.createElement("td");
                tdCompany.textContent = companyName;

                const tdTitle = document.createElement("td");
                tdTitle.textContent = title;

                const tdLoc = document.createElement("td");
                tdLoc.textContent = location;

                const tdMode = document.createElement("td");
                tdMode.textContent = workMode;

                const tdStack = document.createElement("td");
                tdStack.textContent = techStack;

                const tdContact = document.createElement("td");
                tdContact.textContent = contact;

                tr.appendChild(tdScore);
                tr.appendChild(tdCompany);
                tr.appendChild(tdTitle);
                tr.appendChild(tdLoc);
                tr.appendChild(tdMode);
                tr.appendChild(tdStack);
                tr.appendChild(tdContact);

                if (tbody) tbody.appendChild(tr);
            }

            if (table) table.hidden = false;
            if (outF) outF.textContent = "";
        } catch (e) {
            if (outF) outF.textContent = String(e);
        }
    });
}

}

function initCompanyMatchingButtons() {
    if (companyMatchingInitialized) return;
    companyMatchingInitialized = true;

    const btnRC = document.getElementById("btnRecomputeCompany");
    const btnLC = document.getElementById("btnLoadCompanyReport");
    const outC = document.getElementById("companyOut");

    const container = document.getElementById("companyMatchesByJob");

    function clearTables() {
        if (container) container.innerHTML = "";
    }

    function renderJobGroup(job, rows) {
        const jobTitle = String(job.title ?? "");
        const jobLoc = String(job.location ?? "");
        const jobMode = String(job.work_mode ?? "");
        const jobStack = Array.isArray(job.tech_stack) ? job.tech_stack : [];

        const headerBits = [
            jobTitle ? jobTitle : "(untitled job)",
            jobLoc ? `Location: ${jobLoc}` : null,
            jobMode ? `Mode: ${jobMode}` : null,
            jobStack.length ? `Stack: ${jobStack.join(", ")}` : null,
        ].filter(Boolean);

        const h = document.createElement("h4");
        h.textContent = headerBits.join(" | ");

        const table = document.createElement("table");
        table.border = "1";
        table.cellPadding = "6";
        table.style.marginBottom = "16px";
        table.style.width = "100%";

        const thead = document.createElement("thead");
        const trh = document.createElement("tr");

        const cols = ["Score", "Freelancer", "Headline", "Location", "Work mode", "Skills", "Contact"];
        for (const c of cols) {
            const th = document.createElement("th");
            th.textContent = c;
            trh.appendChild(th);
        }
        thead.appendChild(trh);

        const tbody = document.createElement("tbody");

        for (const it of rows) {
            const f = it.freelancer || {};
            const score = String(it.score ?? "");
            const name = String(f.full_name ?? "");
            const headline = String(f.headline ?? "");
            const loc = String(f.location ?? "");
            const mode = String(f.work_mode ?? "");
            const skills = Array.isArray(f.skills) ? f.skills : [];
            const contact = [f.contact_email, f.contact_phone].filter(Boolean).join(" / ");

            const tr = document.createElement("tr");

            const tdScore = document.createElement("td");
            tdScore.textContent = score;

            const tdName = document.createElement("td");
            tdName.textContent = name;

            const tdHeadline = document.createElement("td");
            tdHeadline.textContent = headline;

            const tdLoc = document.createElement("td");
            tdLoc.textContent = loc;

            const tdMode = document.createElement("td");
            tdMode.textContent = mode;

            const tdSkills = document.createElement("td");
            tdSkills.textContent = skills.join(", ");

            const tdContact = document.createElement("td");
            tdContact.textContent = contact;

            tr.appendChild(tdScore);
            tr.appendChild(tdName);
            tr.appendChild(tdHeadline);
            tr.appendChild(tdLoc);
            tr.appendChild(tdMode);
            tr.appendChild(tdSkills);
            tr.appendChild(tdContact);

            tbody.appendChild(tr);
        }

        table.appendChild(thead);
        table.appendChild(tbody);

        if (container) {
            container.appendChild(h);
            container.appendChild(table);
        }
    }

    if (btnRC) {
        btnRC.addEventListener("click", async () => {
            if (outC) outC.textContent = "Recomputing (company scope)...";
            clearTables();

            try {
                const data = await apiFetch("/api/matching/recompute", { method: "POST" });
                if (outC) outC.textContent = JSON.stringify(data, null, 2);
            } catch (e) {
                if (outC) outC.textContent = String(e);
            }
        });
    }

    if (btnLC) {
        btnLC.addEventListener("click", async () => {
            if (outC) outC.textContent = "Loading matching freelancers...";
            clearTables();

            try {
                const data = await apiFetch("/api/matching/company/freelancers?min_score=0.0001&page=1&page_size=200");
                const items = Array.isArray(data.items) ? data.items : [];

                if (!items.length) {
                    if (outC) outC.textContent = "No matching freelancers yet. (Try recompute.)";
                    return;
                }

                // Group by job.id
                const groups = new Map(); // jobId -> { job, rows: [] }
                for (const it of items) {
                    const job = it.job || {};
                    const jobId = job.id;
                    if (jobId == null) continue;

                    if (!groups.has(jobId)) {
                        groups.set(jobId, { job: job, rows: [] });
                    }
                    groups.get(jobId).rows.push(it);
                }

                // Render in job id order (API already sorts by job_id asc, but we’ll be explicit)
                const jobIds = Array.from(groups.keys()).sort((a, b) => Number(a) - Number(b));
                for (const jobId of jobIds) {
                    const g = groups.get(jobId);
                    renderJobGroup(g.job, g.rows);
                }

                if (outC) outC.textContent = "";
            } catch (e) {
                if (outC) outC.textContent = String(e);
            }
        });
    }
}


document.addEventListener("DOMContentLoaded", () => {
    initRegisterForm();
    initLoginForm();
    initLogoutButton();
    refreshWhoAmI();
});
