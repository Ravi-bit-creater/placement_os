// ==========================================================================
// PlacementOS — app logic
// Three guided flows (A: Resume Check, B: Skill Gap, C: Learning Roadmap),
// each hitting the same /api/analyze endpoint with a purpose-built payload.
// ==========================================================================

const API_URL = "http://127.0.0.1:8000/api/analyze";
let pipelineData = null;              // raw_payloads from the most recent run
let completedAgents = new Set();      // agent keys ('resume' | 'skill' | 'learning') with real data to show

// ==========================================================================
// MODALS
// ==========================================================================
function openModal(flow) {
    document.getElementById('modal' + flow).style.display = 'flex';
}

function closeModal(flow) {
    document.getElementById('modal' + flow).style.display = 'none';
}

// Close a modal on backdrop click, and reset the learning-handoff form state
// whenever the skill section leaves view.
document.querySelectorAll('.modal-overlay').forEach(overlay => {
    overlay.addEventListener('click', (e) => {
        if (e.target === overlay) overlay.style.display = 'none';
    });
});

// ==========================================================================
// FILE PICKERS — show selected filename, highlight the drop zone
// ==========================================================================
function wireFileInput(inputId, dropId, nameId) {
    const input = document.getElementById(inputId);
    const drop = document.getElementById(dropId);
    const nameEl = document.getElementById(nameId);
    if (!input) return;

    input.addEventListener('change', () => {
        if (input.files[0]) {
            nameEl.textContent = "📎 " + input.files[0].name;
            nameEl.style.display = "block";
            drop.classList.add('has-file');
        } else {
            nameEl.style.display = "none";
            drop.classList.remove('has-file');
        }
    });
}

wireFileInput('fileA-resume', 'dropA-resume', 'nameA-resume');
wireFileInput('fileA-jd', 'dropA-jd', 'nameA-jd');
wireFileInput('fileB-resume', 'dropB-resume', 'nameB-resume');
wireFileInput('fileB-jd', 'dropB-jd', 'nameB-jd');

// ==========================================================================
// GAUGE — draw tick marks once on load
// ==========================================================================
function drawGaugeTicks() {
    const g = document.querySelector('.gauge-ticks');
    if (!g) return;
    const cx = 50, cy = 50, r = 40;
    for (let pct = 0; pct <= 100; pct += 10) {
        const angle = Math.PI - (pct / 100) * Math.PI; // 0%=left(180deg), 100%=right(0deg)
        const inner = r - 5, outer = r + 2;
        const x1 = cx + inner * Math.cos(angle);
        const y1 = cy - inner * Math.sin(angle);
        const x2 = cx + outer * Math.cos(angle);
        const y2 = cy - outer * Math.sin(angle);

        const tick = document.createElementNS('http://www.w3.org/2000/svg', 'line');
        tick.setAttribute('x1', x1); tick.setAttribute('y1', y1);
        tick.setAttribute('x2', x2); tick.setAttribute('y2', y2);
        tick.setAttribute('class', 'gauge-tick');
        g.appendChild(tick);
    }
}
drawGaugeTicks();

// ==========================================================================
// SIDEBAR NAVIGATION
// ==========================================================================
function setActiveNav(view) {
    document.querySelectorAll('.step-row').forEach(el => el.classList.remove('active'));
    if (view === 'dashboard') {
        document.getElementById('nav-dashboard').classList.add('active');
    } else {
        document.getElementById('nav-' + view).classList.add('active');
    }
}

// Unlike a fixed linear pipeline, each flow can complete a different subset
// of agents (A → resume only, B → resume + skill [+ learning], C → learning
// only), so nav state is driven by membership in `completedAgents`, not by
// a single "how far did we get" index.
function refreshStepStates() {
    ['resume', 'skill', 'learning'].forEach(agent => {
        const row = document.getElementById('nav-' + agent);
        const status = row.querySelector('[data-status]');
        row.classList.remove('locked', 'complete');
        if (completedAgents.has(agent)) {
            row.classList.add('complete');
            status.textContent = 'Ready to view';
        } else {
            row.classList.add('locked');
            status.textContent = 'Not in this run';
        }
    });
}

function goDashboard() {
    document.querySelectorAll('.agent-section').forEach(el => el.style.display = 'none');
    document.getElementById('input-card').style.display = 'block';
    document.getElementById('viewEyebrow').textContent = 'Command Center';
    document.getElementById('viewTitle').textContent = 'Dashboard';
    setActiveNav('dashboard');
}

document.getElementById('nav-dashboard').addEventListener('click', goDashboard);

['resume', 'skill', 'learning'].forEach(agent => {
    document.getElementById('nav-' + agent).addEventListener('click', () => {
        if (!completedAgents.has(agent)) return; // still locked for this run
        showAgent(agent);
    });
});

// ==========================================================================
// LOADER
// ==========================================================================
let loaderInterval = null;

function startLoader(messages) {
    const loading = document.getElementById('loading');
    document.getElementById('input-card').style.display = 'none';
    document.querySelectorAll('.agent-section').forEach(el => el.style.display = 'none');
    loading.style.display = 'block';

    let i = 0;
    document.getElementById('loaderLabel').textContent = messages[0][0];
    document.getElementById('loaderSub').textContent = messages[0][1];

    clearInterval(loaderInterval);
    loaderInterval = setInterval(() => {
        i = (i + 1) % messages.length;
        document.getElementById('loaderLabel').textContent = messages[i][0];
        document.getElementById('loaderSub').textContent = messages[i][1];
    }, 1600);

    document.getElementById('statusDot').classList.add('live');
    document.getElementById('statusText').textContent = 'Running…';
}

function stopLoader() {
    clearInterval(loaderInterval);
    document.getElementById('loading').style.display = 'none';
}

function setIdleStatus(success) {
    document.getElementById('statusDot').classList.toggle('live', success && completedAgents.size > 0);
    document.getElementById('statusText').textContent = success && completedAgents.size > 0
        ? 'Pipeline complete'
        : 'Pipeline idle';
}

// ==========================================================================
// CORE REQUEST HELPER
// ==========================================================================
async function callAnalyze({ message, resumeFile, jdFile, duration, planType }) {
    const formData = new FormData();
    formData.append("message", message);
    if (duration) formData.append("duration", duration);
    if (planType) formData.append("plan_type", planType);
    if (resumeFile) formData.append("resume", resumeFile);
    if (jdFile) formData.append("jd", jdFile);

    const response = await fetch(API_URL, { method: "POST", body: formData });
    const data = await response.json();

    if (data.status !== "success") {
        throw new Error(data.detail || "Unknown error");
    }
    return data.reports.raw_payloads;
}

function handleRunError(error) {
    console.error(error);
    stopLoader();
    document.getElementById('input-card').style.display = 'block';
    setIdleStatus(false);
    alert("Failed to run the pipeline. Is FastAPI running on 127.0.0.1:8000?\n\n" + error.message);
}

// ==========================================================================
// FLOW DISPATCH
// ==========================================================================
function runPipeline(flow) {
    if (flow === 'A') return runFlowA();
    if (flow === 'B') return runFlowB();
    if (flow === 'C') return runFlowC();
}

// --- FLOW A: Resume Check (resume required, JD optional) -------------------
async function runFlowA() {
    const resumeInput = document.getElementById('fileA-resume');
    const jdInput = document.getElementById('fileA-jd');

    if (!resumeInput.files[0]) {
        alert("Please upload your resume to continue.");
        return;
    }

    closeModal('A');
    startLoader([
        ["Reading your resume", "Parsing structure and content…"],
        ["Scoring against ATS norms", "Checking keywords and formatting…"],
        ["Assembling your report", "Almost there…"]
    ]);

    const message = jdInput.files[0]
        ? "Check my resume for ATS issues and score it against the attached job description."
        : "Check my resume for ATS issues and give me an overall score.";

    try {
        pipelineData = await callAnalyze({
            message,
            resumeFile: resumeInput.files[0],
            jdFile: jdInput.files[0] || null
        });

        completedAgents = new Set();
        if (pipelineData.resume_agent) completedAgents.add('resume');

        stopLoader();
        setIdleStatus(true);

        if (completedAgents.has('resume')) {
            showAgent('resume');
        } else {
            document.getElementById('input-card').style.display = 'block';
            alert("Pipeline finished, but no resume analysis came back. Check the backend logs.");
        }
    } catch (error) {
        handleRunError(error);
    }
}

// --- FLOW B: Skill Gap Analysis (resume + JD both required) ----------------
async function runFlowB() {
    const resumeInput = document.getElementById('fileB-resume');
    const jdInput = document.getElementById('fileB-jd');

    if (!resumeInput.files[0] || !jdInput.files[0]) {
        alert("Both a resume and a job description are required for skill gap analysis.");
        return;
    }

    closeModal('B');
    startLoader([
        ["Reading your resume", "Parsing structure and content…"],
        ["Comparing against the role", "Matching skills to the job description…"],
        ["Prioritizing the gaps", "Almost there…"]
    ]);

    const message = "Compare my resume to the attached job description and identify prioritized skill gaps.";

    try {
        pipelineData = await callAnalyze({
            message,
            resumeFile: resumeInput.files[0],
            jdFile: jdInput.files[0]
        });

        completedAgents = new Set();
        if (pipelineData.resume_agent) completedAgents.add('resume');
        if (pipelineData.skill_gap_agent) completedAgents.add('skill');

        // Reset any leftover learning-handoff UI state from a previous run
        document.getElementById('learningHandoffPrompt').style.display = 'flex';
        document.getElementById('learningHandoffForm').style.display = 'none';

        stopLoader();
        setIdleStatus(true);

        if (completedAgents.has('skill')) {
            showAgent('skill');
        } else if (completedAgents.has('resume')) {
            showAgent('resume');
        } else {
            document.getElementById('input-card').style.display = 'block';
            alert("Pipeline finished, but no skill gap analysis came back. Check the backend logs.");
        }
    } catch (error) {
        handleRunError(error);
    }
}

// --- FLOW C: Learning Roadmap (no files — skill, plan type, duration) ------
async function runFlowC() {
    const skill = document.getElementById('fieldC-skill').value.trim();
    const planType = document.getElementById('fieldC-planType').value;
    const duration = document.getElementById('fieldC-duration').value;

    if (!skill) {
        alert("Tell us which skill or topic to build a roadmap for.");
        return;
    }
    if (!duration || Number(duration) < 1) {
        alert("Enter how many units the plan should span (e.g. 8).");
        return;
    }

    closeModal('C');
    startLoader([
        ["Scoping the roadmap", `Structuring a ${planType}-by-${planType} plan…`],
        ["Sequencing the topics", "Ordering by dependency and difficulty…"],
        ["Assembling your report", "Almost there…"]
    ]);

    // Keep the message readable for any narrative/logging use, but the
    // actual numbers now travel as real fields, not parsed from this string.
    const message = `Build a ${duration}-unit ${planType}-by-${planType} learning roadmap for ${skill}.`;

    try {
        pipelineData = await callAnalyze({
            message,
            resumeFile: null,
            jdFile: null,
            duration: Number(duration),
            planType
        });

        completedAgents = new Set();
        if (pipelineData.learning_agent) completedAgents.add('learning');

        stopLoader();
        setIdleStatus(true);

        if (completedAgents.has('learning')) {
            showAgent('learning');
        } else {
            document.getElementById('input-card').style.display = 'block';
            alert("Pipeline finished, but no roadmap came back. Check the backend logs.");
        }
    } catch (error) {
        handleRunError(error);
    }
}

// --- Optional handoff: Skill Gap → Learning Roadmap ------------------------
async function runLearningHandoff() {
    const planType = document.getElementById('handoffPlanType').value;
    const duration = document.getElementById('handoffDuration').value;

    if (!duration || Number(duration) < 1) {
        alert("Enter how many units the plan should span (e.g. 8).");
        return;
    }

    const skillData = pipelineData ? pipelineData.skill_gap_agent : null;
    const focus = (skillData && skillData.primary_focus_area) || "the identified skill gaps";
    const gapNames = skillData && Array.isArray(skillData.analyzed_gaps)
        ? skillData.analyzed_gaps.map(g => g.skill_name).join(', ')
        : "";

    const message = gapNames
        ? `Build a ${duration}-unit ${planType}-by-${planType} learning roadmap focused on ${focus}, covering: ${gapNames}.`
        : `Build a ${duration}-unit ${planType}-by-${planType} learning roadmap focused on ${focus}.`;

    startLoader([
        ["Reading your skill gaps", "Carrying the priorities forward…"],
        ["Sequencing the topics", "Ordering by dependency and difficulty…"],
        ["Assembling your report", "Almost there…"]
    ]);

    try {
        const result = await callAnalyze({
            message,
            resumeFile: null,
            jdFile: null,
            duration: Number(duration),
            planType
        });
        if (result.learning_agent) {
            pipelineData.learning_agent = result.learning_agent;
            completedAgents.add('learning');
        }

        stopLoader();
        setIdleStatus(true);

        if (completedAgents.has('learning')) {
            showAgent('learning');
        } else {
            showAgent('skill');
            alert("Roadmap generation finished, but no plan came back. Check the backend logs.");
        }
    } catch (error) {
        handleRunError(error);
    }
}
// ==========================================================================
// SHOW A GIVEN AGENT'S SECTION, POPULATING WITH ITS SLICE OF pipelineData
// ==========================================================================
function showAgent(agent) {
    document.querySelectorAll('.agent-section').forEach(el => el.style.display = 'none');
    document.getElementById('input-card').style.display = 'none';

    const titles = {
        resume: ['Agent 01', 'Resume Agent'],
        skill: ['Agent 02', 'Skill Gap Agent'],
        learning: ['Agent 03', 'Learning Agent']
    };

    document.getElementById('viewEyebrow').textContent = titles[agent][0];
    document.getElementById('viewTitle').textContent = titles[agent][1];
    document.getElementById(agent + '-section').style.display = 'block';

    setActiveNav(agent);
    refreshStepStates();

    if (!pipelineData) return;

    if (agent === 'resume' && pipelineData.resume_agent) populateResumeAgent(pipelineData.resume_agent);
    if (agent === 'skill' && pipelineData.skill_gap_agent) populateSkillAgent(pipelineData.skill_gap_agent);
    if (agent === 'learning' && pipelineData.learning_agent) populateLearningAgent(pipelineData.learning_agent);
}

// AGENT 1: Resume + gauge
function populateResumeAgent(data) {
    const score = (data.ats_breakdown && data.ats_breakdown.overall_score) || 0;
    document.getElementById('atsScoreText').innerText = score;
    const offset = 125.6 - (125.6 * (score / 100));
    setTimeout(() => {
        document.getElementById('gaugeFill').style.strokeDashoffset = offset;
    }, 200);

    const table = document.getElementById('resumeTable');
    while (table.rows.length > 1) table.deleteRow(1);

    (data.bullet_point_rewrites || []).forEach(item => {
        let row = table.insertRow();
        row.insertCell(0).innerText = item.original;
        row.insertCell(1).innerHTML = `<strong>${item.rewritten}</strong><span class="rewrite-note">${item.justification}</span>`;
    });

    // NEW: section-by-section coverage, including "no suggestion needed" rows
    const sectionTable = document.getElementById('sectionReviewTable');
    if (sectionTable) {
        while (sectionTable.rows.length > 1) sectionTable.deleteRow(1);

        (data.section_reviews || []).forEach(item => {
            let row = sectionTable.insertRow();
            row.insertCell(0).innerHTML = `<strong>${item.section}</strong>`;
            const cell = row.insertCell(1);
            if (item.needs_suggestion) {
                cell.innerHTML = item.suggestion;
            } else {
                cell.innerHTML = `<span class="pill pill-low">✓ No suggestion needed</span>`;
            }
        });
    }
}
// AGENT 2: Skill Gap
function populateSkillAgent(data) {
    const table = document.getElementById('skillTable');
    while (table.rows.length > 1) table.deleteRow(1);

    (data.analyzed_gaps || []).forEach(gap => {
        let row = table.insertRow();
        row.insertCell(0).innerText = gap.skill_name;
        row.insertCell(1).innerText = gap.category;
        const critClass = 'pill-' + gap.criticality.toLowerCase();
        row.insertCell(2).innerHTML = `<span class="pill ${critClass}">${gap.criticality}</span>`;
    });

    // Reset the handoff UI each time this section is (re)populated
    document.getElementById('learningHandoffForm').style.display = 'none';
    document.getElementById('learningHandoffPrompt').style.display = completedAgents.has('learning') ? 'none' : 'flex';
}

// AGENT 3: Learning Roadmap
function populateLearningAgent(data) {
    document.getElementById('focusAreaText').innerText = "Focus: " + data.focus_area;
    document.getElementById('capstoneText').innerText = data.capstone_project;

    const table = document.getElementById('learningTable');
    while (table.rows.length > 1) table.deleteRow(1);

    (data.daily_schedule || []).forEach(task => {
        let row = table.insertRow();
        row.insertCell(0).innerHTML = `<span class="day-badge">Day ${task.day}</span>`;
        row.insertCell(1).innerText = task.topic;
        row.insertCell(2).innerText = task.action_item;
        row.insertCell(3).innerText = task.estimated_hours + " hrs";
    });
}