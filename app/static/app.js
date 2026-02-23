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

    if (btnRF) {
        btnRF.addEventListener("click", async () => {
            if (outF) outF.textContent = "Recomputing (freelancer scope)...";
            try {
                const data = await apiFetch("/api/matching/recompute", { method: "POST" });
                if (outF) outF.textContent = JSON.stringify(data, null, 2);
            } catch (e) {
                if (outF) outF.textContent = String(e);
            }
        });
    }

    if (btnRS) {
        btnRS.addEventListener("click", async () => {
            if (outF) outF.textContent = "Resetting skills from latest resume...";
            try {
                const data = await apiFetch("/api/freelancers/me/resume/recompute-skills", { method: "POST" });
                if (outF) outF.textContent = JSON.stringify(data, null, 2);
            } catch (e) {
                if (outF) outF.textContent = String(e);
            }
        });
    }

    if (btnLF) {
        btnLF.addEventListener("click", async () => {
            if (outF) outF.textContent = "Loading freelancer report...";
            try {
                const data = await apiFetch("/api/matching/freelancer/jobs?min_score=0&page=1&page_size=20");
                if (outF) outF.textContent = JSON.stringify(data, null, 2);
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

    if (btnRC) {
        btnRC.addEventListener("click", async () => {
            if (outC) outC.textContent = "Recomputing (company scope)...";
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
            if (outC) outC.textContent = "Loading company report...";
            try {
                const data = await apiFetch("/api/matching/company/freelancers?min_score=0&page=1&page_size=20");
                if (outC) outC.textContent = JSON.stringify(data, null, 2);
            } catch (e) {
                if (outC) outC.textContent = String(e);
            }
        });
    }
}
// ... existing code ...

document.addEventListener("DOMContentLoaded", () => {
    initRegisterForm();
    initLoginForm();
    initLogoutButton();
    refreshWhoAmI();
});
