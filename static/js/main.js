/* ==========================================================================
   TravelMind AI — Client Orchestration, Live Agent Polling, Charts & Passport
   ========================================================================== */

(function () {
  "use strict";

  const STORAGE_PLAN_KEY = "travelmind_active_plan_v1";
  const STORAGE_JOB_KEY = "travelmind_active_job_v1";

  // ------------------------------------------------------------------------
  // Utilities
  // ------------------------------------------------------------------------
  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function showToast(message, type = "info") {
    const container = document.getElementById("toastContainer");
    if (!container) return;
    const toast = document.createElement("div");
    toast.className = `toast ${type === "error" ? "error" : ""}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = "0";
      toast.style.transition = "opacity 220ms ease";
      setTimeout(() => toast.remove(), 240);
    }, 3600);
  }

  function formatMoney(amount, symbol = "$") {
    const num = Number(amount || 0);
    return `${symbol}${num.toLocaleString(undefined, {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    })}`;
  }

  function savePlanToSession(plan) {
    try {
      sessionStorage.setItem(STORAGE_PLAN_KEY, JSON.stringify(plan));
    } catch (_err) {
      // Ignore quota issues gracefully
    }
  }

  function loadPlanFromSession() {
    try {
      const raw = sessionStorage.getItem(STORAGE_PLAN_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (_err) {
      return null;
    }
  }

  function getQueryParam(name) {
    return new URLSearchParams(window.location.search).get(name);
  }

  // ------------------------------------------------------------------------
  // Mobile Navigation
  // ------------------------------------------------------------------------
  function initNavigation() {
    const toggleBtn = document.getElementById("navToggleBtn");
    const navLinks = document.getElementById("primaryNavLinks");
    if (!toggleBtn || !navLinks) return;

    toggleBtn.addEventListener("click", () => {
      const isOpen = navLinks.classList.toggle("open");
      toggleBtn.setAttribute("aria-expanded", String(isOpen));
    });
  }

  // ------------------------------------------------------------------------
  // Journey Search / Plan Form Logic (Home & /plan)
  // ------------------------------------------------------------------------
  function initTripForm(formId) {
    const form = document.getElementById(formId);
    if (!form) return;

    const depInput = form.querySelector('input[name="departure_date"]');
    const retInput = form.querySelector('input[name="return_date"]');
    const durationBadge = form.querySelector("[data-duration-badge]");
    const interestsInput = form.querySelector('input[name="interests"]');
    const chipButtons = form.querySelectorAll(".chip-btn[data-interest]");
    const submitBtn = form.querySelector('button[type="submit"]');
    const errorBox = form.querySelector("[data-form-error]");

    // Set sensible default dates (+14 and +18 days) if empty
    if (depInput && retInput && !depInput.value && !retInput.value) {
      const now = new Date();
      const dep = new Date(now.getTime() + 14 * 86400000);
      const ret = new Date(now.getTime() + 18 * 86400000);
      depInput.value = dep.toISOString().slice(0, 10);
      retInput.value = ret.toISOString().slice(0, 10);
    }

    function updateDurationBadge() {
      if (!depInput || !retInput || !durationBadge) return;
      const d1 = new Date(depInput.value);
      const d2 = new Date(retInput.value);
      if (isNaN(d1) || isNaN(d2)) {
        durationBadge.textContent = "Select dates";
        return;
      }
      const diffDays = Math.round((d2 - d1) / 86400000);
      if (diffDays < 0) {
        durationBadge.textContent = "Invalid range";
        durationBadge.style.background = "#fee2e2";
        durationBadge.style.color = "#b91c1c";
      } else {
        const days = diffDays + 1;
        durationBadge.textContent = `${days} Day${days > 1 ? "s" : ""} / ${diffDays} Night${diffDays !== 1 ? "s" : ""}`;
        durationBadge.style.background = "";
        durationBadge.style.color = "";
      }
    }

    if (depInput && retInput) {
      depInput.addEventListener("change", updateDurationBadge);
      retInput.addEventListener("change", updateDurationBadge);
      updateDurationBadge();
    }

    // Sync clickable interest chips with text field
    function syncChipsFromInput() {
      if (!interestsInput) return;
      const current = interestsInput.value
        .split(",")
        .map((s) => s.trim().toLowerCase())
        .filter(Boolean);
      chipButtons.forEach((btn) => {
        const val = btn.dataset.interest.toLowerCase();
        btn.classList.toggle("selected", current.includes(val));
      });
    }

    chipButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        if (!interestsInput) return;
        const label = btn.dataset.interest;
        const parts = interestsInput.value
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean);
        const idx = parts.findIndex((p) => p.toLowerCase() === label.toLowerCase());
        if (idx >= 0) {
          parts.splice(idx, 1);
        } else {
          parts.push(label);
        }
        interestsInput.value = parts.join(", ");
        syncChipsFromInput();
      });
    });

    if (interestsInput) {
      interestsInput.addEventListener("input", syncChipsFromInput);
      syncChipsFromInput();
    }

    // Quick preset cards on home/plan page
    document.querySelectorAll("[data-preset]").forEach((card) => {
      card.addEventListener("click", () => {
        try {
          const preset = JSON.parse(card.dataset.preset);
          Object.entries(preset).forEach(([key, val]) => {
            const el = form.querySelector(`[name="${key}"]`);
            if (el) el.value = val;
          });
          syncChipsFromInput();
          updateDurationBadge();
          form.scrollIntoView({ behavior: "smooth", block: "center" });
          showToast(`Loaded inspiration: ${preset.destination_preference}`);
        } catch (_e) {}
      });
    });

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (errorBox) {
        errorBox.style.display = "none";
        errorBox.textContent = "";
      }

      const formData = new FormData(form);
      const payload = {
        destination_preference: String(formData.get("destination_preference") || "").trim(),
        starting_location: String(formData.get("starting_location") || "").trim(),
        departure_date: String(formData.get("departure_date") || "").trim(),
        return_date: String(formData.get("return_date") || "").trim(),
        travelers: Number(formData.get("travelers") || 1),
        budget: Number(formData.get("budget") || 0),
        currency: String(formData.get("currency") || "USD").trim(),
        interests: String(formData.get("interests") || "").trim(),
      };

      // Client-side sanity checks before API request
      if (payload.destination_preference.length < 2 || payload.starting_location.length < 2) {
        showFormError("Please enter both a destination preference and your starting location.");
        return;
      }
      if (!payload.departure_date || !payload.return_date || payload.return_date < payload.departure_date) {
        showFormError("Return date must be on or after your departure date.");
        return;
      }
      if (!(payload.budget > 0)) {
        showFormError("Please provide a valid positive travel budget.");
        return;
      }

      const origText = submitBtn ? submitBtn.innerHTML : "";
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = "Launching 5 Agents...";
      }

      try {
        const res = await fetch("/api/plan-trip/async", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok) {
          const detailMsg = data.details?.[0]?.msg || data.error || "Unable to start travel planning.";
          showFormError(detailMsg);
          if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.innerHTML = origText;
          }
          return;
        }
        sessionStorage.setItem(STORAGE_JOB_KEY, data.job_id);
        window.location.href = `/dashboard?job=${encodeURIComponent(data.job_id)}`;
      } catch (err) {
        showFormError("Network error communicating with TravelMind AI backend.");
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.innerHTML = origText;
        }
      }
    });

    function showFormError(msg) {
      if (errorBox) {
        errorBox.textContent = msg;
        errorBox.style.display = "flex";
      }
      showToast(msg, "error");
    }
  }

  // ------------------------------------------------------------------------
  // Active Plan Resolver & Shared Context Bar Actions
  // ------------------------------------------------------------------------
  async function resolveActivePlan() {
    const tripId = getQueryParam("trip_id");
    if (tripId) {
      try {
        const res = await fetch(`/api/trip/${encodeURIComponent(tripId)}`);
        if (res.ok) {
          const plan = await res.json();
          savePlanToSession(plan);
          return plan;
        }
      } catch (_e) {}
    }
    return loadPlanFromSession();
  }

  function renderContextBar(plan) {
    const bar = document.getElementById("tripContextBar");
    if (!bar) return;
    if (!plan) {
      bar.style.display = "none";
      return;
    }

    bar.style.display = "block";
    const prefs = plan.preferences || {};
    const sym = prefs.currency_symbol || "$";

    const destEl = bar.querySelector("[data-ctx-dest]");
    const datesEl = bar.querySelector("[data-ctx-dates]");
    const travelersEl = bar.querySelector("[data-ctx-travelers]");
    const budgetEl = bar.querySelector("[data-ctx-budget]");
    const modeEl = bar.querySelector("[data-ctx-mode]");
    const saveBtn = bar.querySelector("[data-action-save]");
    const pdfBtn = bar.querySelector("[data-action-pdf]");

    if (destEl) destEl.textContent = plan.selected_destination || prefs.destination_preference || "Trip Plan";
    if (datesEl) datesEl.textContent = `${prefs.departure_date || ""} → ${prefs.return_date || ""} (${prefs.trip_days || 1}d)`;
    if (travelersEl) travelersEl.textContent = `${prefs.travelers || 1} Traveler${(prefs.travelers || 1) > 1 ? "s" : ""}`;
    if (budgetEl) budgetEl.textContent = `Budget: ${formatMoney(prefs.budget, sym)}`;
    if (modeEl) {
      modeEl.textContent = plan.mode === "demo" ? "DEMO MODE (Sample)" : "LIVE GEMINI AI";
      modeEl.className = `mode-pill ${plan.mode === "demo" ? "demo" : "live"}`;
    }

    async function ensureTripSaved() {
      if (plan.id && plan.saved) {
        return plan.id;
      }
      const res = await fetch("/api/trips", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(plan),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.error || "Could not save trip.");
      }
      plan.id = data.id;
      plan.saved = true;
      savePlanToSession(plan);
      if (saveBtn) {
        saveBtn.textContent = `Saved in Passport (#${plan.id})`;
        saveBtn.disabled = true;
      }
      return plan.id;
    }

    if (saveBtn) {
      if (plan.id && plan.saved) {
        saveBtn.textContent = `Saved in Passport (#${plan.id})`;
        saveBtn.disabled = true;
      } else {
        saveBtn.textContent = "Save to Passport";
        saveBtn.disabled = false;
        saveBtn.onclick = async () => {
          saveBtn.disabled = true;
          saveBtn.textContent = "Saving...";
          try {
            const id = await ensureTripSaved();
            showToast(`Trip saved to My Travel Passport (#${id})!`);
          } catch (err) {
            saveBtn.disabled = false;
            saveBtn.textContent = "Save to Passport";
            showToast(err.message, "error");
          }
        };
      }
    }

    if (pdfBtn) {
      pdfBtn.onclick = async () => {
        const orig = pdfBtn.textContent;
        pdfBtn.disabled = true;
        pdfBtn.textContent = "Preparing PDF...";
        try {
          const id = await ensureTripSaved();
          window.location.href = `/api/download-pdf/${encodeURIComponent(id)}`;
          showToast("Downloading your TravelMind AI PDF dossier...");
        } catch (err) {
          showToast(err.message, "error");
        } finally {
          setTimeout(() => {
            pdfBtn.disabled = false;
            pdfBtn.textContent = orig;
          }, 800);
        }
      };
    }
  }

  // ------------------------------------------------------------------------
  // Page: AI Planning Dashboard (/dashboard)
  // ------------------------------------------------------------------------
  async function initDashboardPage() {
    const grid = document.getElementById("agentsCommandGrid");
    if (!grid) return;

    const jobId = getQueryParam("job");
    const tripId = getQueryParam("trip_id");

    if (jobId) {
      pollJobStatus(jobId);
      return;
    }

    if (tripId) {
      const plan = await resolveActivePlan();
      if (plan) {
        renderCompletedPlanOnDashboard(plan);
        return;
      }
    }

    const cached = loadPlanFromSession();
    if (cached) {
      renderCompletedPlanOnDashboard(cached);
    } else {
      const emptyEl = document.getElementById("dashboardEmptyState");
      if (emptyEl) emptyEl.style.display = "block";
    }
  }

  function updateAgentCards(statuses) {
    if (!Array.isArray(statuses)) return;
    statuses.forEach((st) => {
      const card = document.querySelector(`.agent-card[data-agent="${st.agent_key}"]`);
      if (!card) return;
      card.setAttribute("data-status", st.status);

      const badge = card.querySelector("[data-agent-status]");
      const preview = card.querySelector("[data-agent-preview]");
      const timing = card.querySelector("[data-agent-timing]");

      if (badge) {
        badge.className = `status-badge status-${st.status}`;
        badge.textContent = st.status.charAt(0).toUpperCase() + st.status.slice(1);
      }
      if (preview) {
        preview.textContent = st.error ? `Error: ${st.error}` : (st.preview || "Waiting...");
      }
      if (timing) {
        timing.textContent = st.duration_ms != null ? `${st.duration_ms} ms` : (st.status === "processing" ? "Running..." : "—");
      }
    });
  }

  async function pollJobStatus(jobId) {
    const emptyEl = document.getElementById("dashboardEmptyState");
    if (emptyEl) emptyEl.style.display = "none";

    const progressBanner = document.getElementById("liveExecutionBanner");
    if (progressBanner) {
      progressBanner.style.display = "flex";
      progressBanner.className = "alert-banner info";
      progressBanner.innerHTML = "<strong>Multi-Agent Orchestration Active:</strong> Streaming real backend execution status from Coordinator Agent...";
    }

    let timer = null;
    async function tick() {
      try {
        const res = await fetch(`/api/plan-status/${encodeURIComponent(jobId)}`);
        if (!res.ok) {
          clearInterval(timer);
          if (progressBanner) {
            progressBanner.className = "alert-banner error";
            progressBanner.textContent = "Planning job expired or not found. Please start a new plan.";
          }
          return;
        }
        const job = await res.json();
        updateAgentCards(job.agent_statuses);

        if (job.plan) {
          clearInterval(timer);
          if (progressBanner) progressBanner.style.display = "none";
          savePlanToSession(job.plan);
          renderCompletedPlanOnDashboard(job.plan);
          if (job.plan.plan_status === "completed") {
            showToast("All 5 agents completed your personalized journey!");
          } else {
            showToast("Plan finished with warnings — review Coordinator notes.", "error");
          }
        } else if (job.status === "failed") {
          clearInterval(timer);
          if (progressBanner) {
            progressBanner.className = "alert-banner error";
            progressBanner.textContent = job.error || "Orchestration failed.";
          }
        }
      } catch (_err) {
        clearInterval(timer);
      }
    }

    await tick();
    timer = setInterval(tick, 380);
  }

  function renderCompletedPlanOnDashboard(plan) {
    const emptyEl = document.getElementById("dashboardEmptyState");
    if (emptyEl) emptyEl.style.display = "none";

    updateAgentCards(plan.agent_statuses);
    renderContextBar(plan);

    const modeBanner = document.getElementById("planModeBanner");
    if (modeBanner) {
      modeBanner.style.display = "flex";
      if (plan.plan_status === "failed" && plan.mode === "live") {
        modeBanner.className = "alert-banner error";
        modeBanner.innerHTML = `
          <div style="display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:0.8rem; width:100%;">
            <div><strong>Live AI Execution Failed:</strong> Specialist agents could not complete (for example due to API quota or connectivity). Review errors below or preview using clearly labelled sample data.</div>
            <button type="button" class="btn btn-coral btn-sm" id="retryDemoModeBtn">Preview in Demo Mode</button>
          </div>`;
        const demoBtn = document.getElementById("retryDemoModeBtn");
        if (demoBtn && plan.preferences) {
          demoBtn.onclick = async () => {
            demoBtn.disabled = true;
            demoBtn.textContent = "Loading Demo Sample...";
            try {
              const res = await fetch("/api/plan-trip/async", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                  destination_preference: plan.preferences.destination_preference,
                  starting_location: plan.preferences.starting_location,
                  departure_date: plan.preferences.departure_date,
                  return_date: plan.preferences.return_date,
                  travelers: plan.preferences.travelers,
                  budget: plan.preferences.budget,
                  currency: plan.preferences.currency,
                  interests: plan.preferences.interests,
                  force_demo: true,
                }),
              });
              const data = await res.json();
              if (res.ok && data.job_id) {
                window.location.href = `/dashboard?job=${encodeURIComponent(data.job_id)}`;
              }
            } catch (_err) {
              demoBtn.disabled = false;
              demoBtn.textContent = "Preview in Demo Mode";
            }
          };
        }
      } else {
        modeBanner.className = `alert-banner ${plan.mode === "demo" ? "demo" : "info"}`;
        modeBanner.innerHTML = `<div><strong>${plan.mode === "demo" ? "Demo Mode Notice:" : "Live AI Execution:"}</strong> ${escapeHtml(plan.mode_notice)}</div>`;
      }
    }

    const resultsPanel = document.getElementById("dashboardResultsPanel");
    if (resultsPanel) {
      resultsPanel.style.display = "block";
      const summaryEl = document.getElementById("dashExecSummary");
      if (summaryEl) summaryEl.textContent = plan.executive_summary || "";

      const conflictsEl = document.getElementById("dashConflictsList");
      if (conflictsEl) {
        const items = [...(plan.conflicts_detected || [])];
        const notes = plan.coordinator_notes || [];
        let html = "";
        items.forEach((c) => {
          html += `
            <div class="alert-banner ${c.severity === "critical" ? "error" : "demo"}" style="margin-bottom:0.75rem;">
              <div>
                <strong>[${escapeHtml(c.severity.toUpperCase())}] ${escapeHtml(c.area)}:</strong> ${escapeHtml(c.message)}
                <div style="margin-top:0.25rem; font-size:0.84rem;"><em>Resolution: ${escapeHtml(c.resolution)}</em></div>
              </div>
            </div>`;
        });
        notes.forEach((n) => {
          html += `<div class="tag-item" style="display:block; border-radius:10px; padding:0.55rem 0.85rem; margin-bottom:0.45rem;">✓ ${escapeHtml(n)}</div>`;
        });
        conflictsEl.innerHTML = html || "<p style='color:var(--muted)'>No conflicts detected.</p>";
      }
    }
  }

  // ------------------------------------------------------------------------
  // Bespoke Layered SVG Artwork Generator for Destination Cards
  // ------------------------------------------------------------------------
  function generateDestinationArtwork(climateTag, index) {
    const tag = String(climateTag || "Cultural").toLowerCase();
    const palettes = {
      coastal: { sky1: "#0B132B", sky2: "#0D9488", sun: "#F4A261", hill1: "#164E63", hill2: "#14B8A6" },
      alpine: { sky1: "#0F172A", sky2: "#1E3A5F", sun: "#FDE68A", hill1: "#334155", hill2: "#64748B" },
      tropical: { sky1: "#064E3B", sky2: "#0D9488", sun: "#F59E0B", hill1: "#047857", hill2: "#10B981" },
      heritage: { sky1: "#1E1B4B", sky2: "#7C2D12", sun: "#E76F51", hill1: "#451A03", hill2: "#9A3412" },
      urban: { sky1: "#0B132B", sky2: "#1C2541", sun: "#2DD4BF", hill1: "#1E293B", hill2: "#334155" },
    };
    const key = Object.keys(palettes).find((k) => tag.includes(k)) || (index % 2 === 0 ? "coastal" : "heritage");
    const p = palettes[key];
    const gradId = `destGrad_${index}_${Math.random().toString(36).slice(2, 7)}`;

    if (key === "alpine") {
      return `
        <svg viewBox="0 0 420 180" preserveAspectRatio="xMidYMid slice" xmlns="http://www.w3.org/2000/svg">
          <defs><linearGradient id="${gradId}" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="${p.sky1}"/><stop offset="100%" stop-color="${p.sky2}"/></linearGradient></defs>
          <rect width="420" height="180" fill="url(#${gradId})"/>
          <circle cx="330" cy="48" r="24" fill="${p.sun}" fill-opacity="0.85"/>
          <polygon points="0,180 95,72 200,180" fill="${p.hill1}"/>
          <polygon points="120,180 245,45 375,180" fill="${p.hill2}"/>
          <polygon points="245,45 218,86 245,78 270,88" fill="#FAF8F5" fill-opacity="0.9"/>
          <polygon points="255,180 355,88 420,145 420,180" fill="#0B132B" fill-opacity="0.65"/>
        </svg>`;
    }
    if (key === "urban") {
      return `
        <svg viewBox="0 0 420 180" preserveAspectRatio="xMidYMid slice" xmlns="http://www.w3.org/2000/svg">
          <defs><linearGradient id="${gradId}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="${p.sky1}"/><stop offset="100%" stop-color="${p.sky2}"/></linearGradient></defs>
          <rect width="420" height="180" fill="url(#${gradId})"/>
          <circle cx="88" cy="54" r="26" fill="${p.sun}" fill-opacity="0.28"/>
          <rect x="28" y="92" width="38" height="88" fill="#0F172A"/>
          <rect x="74" y="64" width="46" height="116" fill="#1E293B"/>
          <rect x="132" y="42" width="34" height="138" fill="#0D9488" fill-opacity="0.7"/>
          <rect x="176" y="76" width="52" height="104" fill="#1E293B"/>
          <rect x="240" y="54" width="42" height="126" fill="#0F172A"/>
          <rect x="294" y="84" width="58" height="96" fill="#334155"/>
          <rect x="360" y="68" width="40" height="112" fill="#0F172A"/>
          <line x1="0" y1="158" x2="420" y2="158" stroke="#5EEAD4" stroke-opacity="0.45" stroke-width="2"/>
        </svg>`;
    }
    return `
      <svg viewBox="0 0 420 180" preserveAspectRatio="xMidYMid slice" xmlns="http://www.w3.org/2000/svg">
        <defs><linearGradient id="${gradId}" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="${p.sky1}"/><stop offset="100%" stop-color="${p.sky2}"/></linearGradient></defs>
        <rect width="420" height="180" fill="url(#${gradId})"/>
        <circle cx="315" cy="58" r="28" fill="${p.sun}" fill-opacity="0.9"/>
        <path d="M0 130 Q105 95 215 128 T420 116 L420 180 L0 180 Z" fill="${p.hill1}" fill-opacity="0.85"/>
        <path d="M0 146 Q140 120 275 148 T420 138 L420 180 L0 180 Z" fill="${p.hill2}" fill-opacity="0.82"/>
        <path d="M0 162 Q120 152 240 164 T420 160 L420 180 L0 180 Z" fill="#FAF8F5" fill-opacity="0.22"/>
      </svg>`;
  }

  // ------------------------------------------------------------------------
  // Page: Destination Results & Accommodations (/destinations)
  // ------------------------------------------------------------------------
  async function initDestinationsPage() {
    const gallery = document.getElementById("destinationsGallery");
    if (!gallery) return;

    const plan = await resolveActivePlan();
    renderContextBar(plan);

    if (!plan || !plan.destinations) {
      document.getElementById("destinationsEmptyState").style.display = "block";
      return;
    }

    document.getElementById("destinationsContent").style.display = "block";
    const destData = plan.destinations;

    const seasonalEl = document.getElementById("seasonalNotesBox");
    if (seasonalEl && destData.seasonal_notes) {
      seasonalEl.style.display = "flex";
      seasonalEl.innerHTML = `<div><strong>Seasonal Suitability:</strong> ${escapeHtml(destData.seasonal_notes)}</div>`;
    }

    gallery.innerHTML = destData.destinations
      .map((dest, idx) => {
        const attractionsHtml = (dest.recommended_attractions || [])
          .map((a) => `<li class="tag-item">${escapeHtml(a)}</li>`)
          .join("");
        return `
          <article class="card card-hover dest-card">
            <div class="dest-art">
              ${generateDestinationArtwork(dest.climate_tag, idx)}
              <div class="dest-badge-row">
                <span class="dest-pill ${idx === 0 ? "primary" : ""}">${idx === 0 ? "Primary Selection" : `Option #${idx + 1}`}</span>
                <span class="dest-pill">${escapeHtml(dest.climate_tag || "Curated")}</span>
              </div>
            </div>
            <div class="dest-body">
              <div>
                <div style="font-size:0.78rem; font-weight:700; color:var(--turquoise); text-transform:uppercase; letter-spacing:0.06em;">
                  ${escapeHtml(dest.country_or_region)}
                </div>
                <h3 style="margin:0.2rem 0 0.45rem; font-size:1.4rem;">${escapeHtml(dest.name)}</h3>
                <p style="font-size:0.92rem; color:var(--ink); margin-bottom:0;">${escapeHtml(dest.description)}</p>
              </div>
              <div>
                <div style="font-size:0.78rem; font-weight:700; color:var(--navy); margin-bottom:0.4rem;">SIGNATURE ATTRACTIONS</div>
                <ul class="tag-list">${attractionsHtml}</ul>
              </div>
              <div style="font-size:0.86rem; background:var(--ivory); padding:0.75rem; border-radius:10px; border:1px solid var(--border);">
                <div><strong>Best Time to Visit:</strong> ${escapeHtml(dest.best_time_to_visit)}</div>
                <div style="margin-top:0.35rem;"><strong>Why Recommended:</strong> ${escapeHtml(dest.reason_for_recommendation)}</div>
              </div>
            </div>
          </article>
        `;
      })
      .join("");

    // Render Hotel Agent recommendations honestly with disclaimers
    const hotelGrid = document.getElementById("hotelsGallery");
    const hotelDisclaimer = document.getElementById("hotelDisclaimerBanner");
    if (hotelGrid && plan.hotels && Array.isArray(plan.hotels.recommendations)) {
      if (hotelDisclaimer) {
        hotelDisclaimer.innerHTML = `<div><strong>Integrity Notice:</strong> ${escapeHtml(plan.hotels.general_disclaimer)}</div>`;
      }
      hotelGrid.innerHTML = plan.hotels.recommendations
        .map(
          (h) => `
          <article class="card card-hover" style="display:flex; flex-direction:column; gap:0.75rem;">
            <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:0.5rem;">
              <span class="tag-item" style="background:var(--turquoise-tint); border-color:transparent; color:#0b6b62;">
                ${escapeHtml(h.accommodation_type)}
              </span>
              <span class="tag-item" style="background:var(--coral-tint); border-color:transparent; color:#9a3412;">
                Estimate Only
              </span>
            </div>
            <div>
              <h3 style="margin:0 0 0.25rem; font-size:1.22rem;">${escapeHtml(h.name)}</h3>
              <div style="font-size:0.84rem; color:var(--muted); font-weight:600;">${escapeHtml(h.location)}</div>
            </div>
            <div style="font-family:var(--font-mono); font-size:0.9rem; font-weight:600; color:var(--navy); background:var(--ivory); padding:0.6rem 0.75rem; border-radius:8px; border:1px solid var(--border);">
              ${escapeHtml(h.estimated_price_range)}
            </div>
            <ul class="tag-list">
              ${(h.key_features || []).map((f) => `<li class="tag-item">${escapeHtml(f)}</li>`).join("")}
            </ul>
            <p style="font-size:0.88rem; margin:0; color:var(--ink);">${escapeHtml(h.reason_for_recommendation)}</p>
            <p style="font-size:0.77rem; color:var(--muted); margin-top:auto; margin-bottom:0; border-top:1px solid var(--border); padding-top:0.6rem;">
              ${escapeHtml(h.verification_disclaimer)}
            </p>
          </article>
        `
        )
        .join("");

      const guidanceEl = document.getElementById("hotelBookingGuidance");
      if (guidanceEl && plan.hotels.booking_guidance) {
        guidanceEl.textContent = plan.hotels.booking_guidance;
      }
    }
  }

  // ------------------------------------------------------------------------
  // Page: Budget Dashboard (/budget) — Interactive SVG Charts + Math Table
  // ------------------------------------------------------------------------
  async function initBudgetPage() {
    const kpiRow = document.getElementById("budgetKpiRow");
    if (!kpiRow) return;

    const plan = await resolveActivePlan();
    renderContextBar(plan);

    if (!plan || !plan.budget) {
      document.getElementById("budgetEmptyState").style.display = "block";
      return;
    }

    document.getElementById("budgetContent").style.display = "block";
    const b = plan.budget;
    const sym = b.currency_symbol || "$";
    const isUnder = b.remaining_budget >= 0;

    kpiRow.innerHTML = `
      <div class="kpi-card">
        <div class="kpi-label">Your Total Budget</div>
        <div class="kpi-value">${escapeHtml(formatMoney(b.user_budget, sym))}</div>
        <div style="font-size:0.8rem; color:var(--muted);">${b.travelers} traveler(s) · ${b.trip_days} days</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Estimated Trip Cost</div>
        <div class="kpi-value">${escapeHtml(formatMoney(b.total_estimated_cost, sym))}</div>
        <div style="font-size:0.8rem; color:var(--muted);">Computed deterministically in Python</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">${isUnder ? "Remaining Surplus" : "Projected Overage"}</div>
        <div class="kpi-value ${isUnder ? "positive" : "negative"}">
          ${isUnder ? "+" : "-"}${escapeHtml(formatMoney(Math.abs(b.remaining_budget), sym))}
        </div>
        <div style="font-size:0.8rem; color:var(--muted);">${escapeHtml(b.budget_status.replace("_", " ").toUpperCase())}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Per Traveler / Daily Avg</div>
        <div class="kpi-value" style="font-size:1.35rem;">${escapeHtml(formatMoney(b.per_person_cost, sym))}</div>
        <div style="font-size:0.8rem; color:var(--muted);">${escapeHtml(formatMoney(b.daily_average_cost, sym))} / trip day</div>
      </div>
    `;

    renderBudgetDonutChart(b.category_breakdown, sym, b.total_estimated_cost);
    renderBudgetComparisonBars(b, sym);

    const tbody = document.getElementById("budgetTableBody");
    if (tbody) {
      tbody.innerHTML = (b.category_breakdown || [])
        .map(
          (row) => `
          <tr>
            <td><strong>${escapeHtml(row.category)}</strong></td>
            <td style="font-family:var(--font-mono); font-size:0.82rem; color:var(--muted);">${escapeHtml(row.formula_explanation)}</td>
            <td><strong>${escapeHtml(row.percentage)}%</strong></td>
            <td style="text-align:right; font-family:var(--font-mono); font-weight:700;">${escapeHtml(formatMoney(row.amount, sym))}</td>
          </tr>`
        )
        .join("");
    }

    const savingsList = document.getElementById("budgetSavingsList");
    if (savingsList) {
      savingsList.innerHTML = (b.cost_saving_suggestions || [])
        .map((s) => `<li style="margin-bottom:0.5rem;">${escapeHtml(s)}</li>`)
        .join("");
    }

    const altList = document.getElementById("budgetAlternativesList");
    if (altList) {
      altList.innerHTML = (b.budget_friendly_alternatives || [])
        .map((s) => `<li style="margin-bottom:0.5rem;">${escapeHtml(s)}</li>`)
        .join("");
    }

    const assumptionsEl = document.getElementById("budgetAssumptionsNote");
    if (assumptionsEl) assumptionsEl.textContent = b.assumptions_note || "";
  }

  function renderBudgetDonutChart(categories, sym, total) {
    const svgHost = document.getElementById("budgetDonutSvgHost");
    const legendHost = document.getElementById("budgetDonutLegend");
    if (!svgHost || !legendHost || !Array.isArray(categories)) return;

    const palette = ["#0B132B", "#0D9488", "#E76F51", "#2563EB", "#D97706"];
    const radius = 84;
    const circumference = 2 * Math.PI * radius;
    let offset = 0;

    const circles = categories
      .map((item, idx) => {
        const fraction = total > 0 ? item.amount / total : 0;
        const dash = fraction * circumference;
        const color = palette[idx % palette.length];
        const circle = `
          <circle cx="120" cy="120" r="${radius}" fill="transparent"
            stroke="${color}" stroke-width="34"
            stroke-dasharray="${dash.toFixed(2)} ${(circumference - dash).toFixed(2)}"
            stroke-dashoffset="${(-offset).toFixed(2)}"
            data-cat="${escapeHtml(item.category)}"
            data-amt="${escapeHtml(formatMoney(item.amount, sym))}"
            data-pct="${item.percentage}%"
            style="cursor:pointer; transition: stroke-width 180ms ease;"
          />`;
        offset += dash;
        return circle;
      })
      .join("");

    svgHost.innerHTML = `
      <svg viewBox="0 0 240 240" width="240" height="240" role="img" aria-label="Category expense breakdown chart" style="display:block; margin:0 auto;">
        <g transform="rotate(-90 120 120)">${circles}</g>
        <text id="donutCenterTop" x="120" y="114" text-anchor="middle" font-family="Plus Jakarta Sans, sans-serif" font-size="11" font-weight="700" fill="#526077">ESTIMATED TOTAL</text>
        <text id="donutCenterVal" x="120" y="136" text-anchor="middle" font-family="Playfair Display, serif" font-size="17" font-weight="700" fill="#0B132B">${escapeHtml(formatMoney(total, sym))}</text>
      </svg>`;

    legendHost.innerHTML = categories
      .map((item, idx) => {
        const color = palette[idx % palette.length];
        return `
          <div class="legend-row">
            <div class="legend-left">
              <span class="legend-swatch" style="background:${color};"></span>
              <span>${escapeHtml(item.category)}</span>
            </div>
            <div style="font-family:var(--font-mono); font-size:0.84rem; font-weight:600;">
              ${escapeHtml(formatMoney(item.amount, sym))} <span style="color:var(--muted);">(${item.percentage}%)</span>
            </div>
          </div>`;
      })
      .join("");

    const topLabel = svgHost.querySelector("#donutCenterTop");
    const valLabel = svgHost.querySelector("#donutCenterVal");
    svgHost.querySelectorAll("circle[data-cat]").forEach((el) => {
      el.addEventListener("mouseenter", () => {
        el.setAttribute("stroke-width", "40");
        if (topLabel) topLabel.textContent = `${el.dataset.cat.toUpperCase()} (${el.dataset.pct})`;
        if (valLabel) valLabel.textContent = el.dataset.amt;
      });
      el.addEventListener("mouseleave", () => {
        el.setAttribute("stroke-width", "34");
        if (topLabel) topLabel.textContent = "ESTIMATED TOTAL";
        if (valLabel) valLabel.textContent = formatMoney(total, sym);
      });
    });
  }

  function renderBudgetComparisonBars(budget, sym) {
    const host = document.getElementById("budgetComparisonBars");
    if (!host) return;
    const maxVal = Math.max(budget.user_budget, budget.total_estimated_cost, 1);

    const rows = [
      { label: "Your Target Budget", value: budget.user_budget, color: "#0B132B" },
      {
        label: "Total Estimated Cost",
        value: budget.total_estimated_cost,
        color: budget.remaining_budget >= 0 ? "#0D9488" : "#E76F51",
      },
      ...(budget.category_breakdown || []).map((c) => ({
        label: c.category,
        value: c.amount,
        color: "#2563EB",
      })),
    ];

    host.innerHTML = rows
      .map((r) => {
        const pct = Math.min(100, Math.max(2, (r.value / maxVal) * 100));
        return `
          <div style="margin-bottom:0.85rem;">
            <div style="display:flex; justify-content:space-between; font-size:0.84rem; font-weight:600; margin-bottom:0.25rem;">
              <span>${escapeHtml(r.label)}</span>
              <span style="font-family:var(--font-mono);">${escapeHtml(formatMoney(r.value, sym))}</span>
            </div>
            <div style="height:12px; border-radius:999px; background:var(--ivory-deep); overflow:hidden;">
              <div style="width:${pct.toFixed(1)}%; height:100%; background:${r.color}; border-radius:999px; transition:width 420ms ease;"></div>
            </div>
          </div>`;
      })
      .join("");
  }

  // ------------------------------------------------------------------------
  // Page: Itinerary Timeline (/itinerary)
  // ------------------------------------------------------------------------
  async function initItineraryPage() {
    const listEl = document.getElementById("itineraryTimeline");
    if (!listEl) return;

    const plan = await resolveActivePlan();
    renderContextBar(plan);

    if (!plan || !plan.itinerary || !Array.isArray(plan.itinerary.days)) {
      document.getElementById("itineraryEmptyState").style.display = "block";
      return;
    }

    document.getElementById("itineraryContent").style.display = "block";
    const itin = plan.itinerary;

    const pacingEl = document.getElementById("itineraryPacingSummary");
    if (pacingEl) pacingEl.textContent = itin.pacing_summary || "";

    const pillsEl = document.getElementById("itineraryDayPills");
    if (pillsEl) {
      pillsEl.innerHTML =
        `<button class="day-pill active" data-day="all">All ${itin.days.length} Days</button>` +
        itin.days
          .map((d) => `<button class="day-pill" data-day="${d.day_number}">Day ${d.day_number}</button>`)
          .join("");

      pillsEl.querySelectorAll(".day-pill").forEach((btn) => {
        btn.addEventListener("click", () => {
          pillsEl.querySelectorAll(".day-pill").forEach((b) => b.classList.remove("active"));
          btn.classList.add("active");
          const target = btn.dataset.day;
          listEl.querySelectorAll(".timeline-day").forEach((card) => {
            card.style.display = target === "all" || card.dataset.day === target ? "block" : "none";
          });
        });
      });
    }

    listEl.innerHTML = itin.days
      .map(
        (day) => `
        <article class="card timeline-day" data-day="${day.day_number}">
          <span class="timeline-marker"></span>
          <div style="display:flex; flex-wrap:wrap; justify-content:space-between; align-items:baseline; gap:0.5rem;">
            <h3 style="margin:0; font-size:1.3rem;">Day ${day.day_number}: ${escapeHtml(day.theme)}</h3>
            <span class="duration-badge">${escapeHtml(day.date)}</span>
          </div>
          <div class="slot-grid">
            <div class="slot-box">
              <div class="slot-title">Morning</div>
              <ul>${(day.morning_activities || []).map((a) => `<li>${escapeHtml(a)}</li>`).join("")}</ul>
            </div>
            <div class="slot-box">
              <div class="slot-title">Afternoon</div>
              <ul>${(day.afternoon_activities || []).map((a) => `<li>${escapeHtml(a)}</li>`).join("")}</ul>
            </div>
            <div class="slot-box">
              <div class="slot-title">Evening</div>
              <ul>${(day.evening_activities || []).map((a) => `<li>${escapeHtml(a)}</li>`).join("")}</ul>
            </div>
          </div>
          <div class="grid-2" style="gap:0.9rem;">
            <div style="background:var(--turquoise-tint); padding:0.75rem 0.95rem; border-radius:10px; font-size:0.86rem;">
              <strong style="color:#0b6b62;">Food Suggestions:</strong>
              <ul style="margin:0.35rem 0 0; padding-left:1.1rem;">
                ${(day.food_suggestions || []).map((f) => `<li>${escapeHtml(f)}</li>`).join("")}
              </ul>
            </div>
            <div style="background:var(--ivory); border:1px solid var(--border); padding:0.75rem 0.95rem; border-radius:10px; font-size:0.86rem;">
              <strong>Logistics & Pacing:</strong>
              <ul style="margin:0.35rem 0 0; padding-left:1.1rem;">
                ${(day.travel_tips || []).map((t) => `<li>${escapeHtml(t)}</li>`).join("")}
              </ul>
              <div style="margin-top:0.35rem; color:var(--muted);"><em>${escapeHtml(day.relaxation_note)}</em></div>
            </div>
          </div>
        </article>
      `
      )
      .join("");

    const tipsEl = document.getElementById("itineraryGeneralTips");
    if (tipsEl && Array.isArray(itin.general_travel_tips)) {
      tipsEl.innerHTML = itin.general_travel_tips
        .map((t) => `<li style="margin-bottom:0.45rem;">${escapeHtml(t)}</li>`)
        .join("");
    }
  }

  // ------------------------------------------------------------------------
  // Page: My Travel Passport (/passport)
  // ------------------------------------------------------------------------
  async function initPassportPage() {
    const grid = document.getElementById("passportGrid");
    if (!grid) return;

    const searchInput = document.getElementById("passportSearch");
    let allTrips = [];

    async function loadTrips() {
      try {
        const res = await fetch("/api/trips");
        const data = await res.json();
        allTrips = data.trips || [];
        renderTrips(allTrips);
      } catch (_err) {
        grid.innerHTML = `<div class="alert-banner error">Could not load saved trips from database.</div>`;
      }
    }

    function renderTrips(list) {
      const emptyEl = document.getElementById("passportEmptyState");
      if (!list.length) {
        grid.innerHTML = "";
        if (emptyEl) emptyEl.style.display = "block";
        return;
      }
      if (emptyEl) emptyEl.style.display = "none";

      grid.innerHTML = list
        .map((t) => {
          const modeLabel = t.mode === "demo" ? "Demo Sample" : "Gemini Live";
          return `
            <article class="card card-hover" data-trip-card="${t.id}" style="display:flex; flex-direction:column; gap:0.85rem;">
              <div style="display:flex; justify-content:space-between; align-items:center; gap:0.5rem;">
                <span class="meta-pill">Trip #${t.id}</span>
                <span class="mode-pill ${t.mode === "demo" ? "demo" : "live"}">${modeLabel}</span>
              </div>
              <div>
                <h3 style="margin:0 0 0.25rem; font-size:1.28rem;">${escapeHtml(t.selected_destination)}</h3>
                <div style="font-size:0.85rem; color:var(--muted);">
                  From ${escapeHtml(t.starting_location)} · ${escapeHtml(t.departure_date)} → ${escapeHtml(t.return_date)}
                </div>
              </div>
              <div style="display:grid; grid-template-columns:1fr 1fr; gap:0.6rem; background:var(--ivory); padding:0.75rem; border-radius:10px; border:1px solid var(--border); font-size:0.85rem;">
                <div><div style="color:var(--muted); font-size:0.75rem;">BUDGET</div><strong>${escapeHtml(t.currency)} ${Number(t.user_budget).toLocaleString()}</strong></div>
                <div><div style="color:var(--muted); font-size:0.75rem;">ESTIMATED</div><strong>${escapeHtml(t.currency)} ${Number(t.estimated_total).toLocaleString()}</strong></div>
              </div>
              <div style="display:flex; flex-wrap:wrap; gap:0.5rem; margin-top:auto;">
                <a href="/dashboard?trip_id=${t.id}" class="btn btn-navy btn-sm">Open Plan</a>
                <a href="/api/download-pdf/${t.id}" class="btn btn-primary btn-sm">Download PDF</a>
                <button type="button" class="btn btn-outline btn-sm" data-delete-trip="${t.id}" style="color:#b91c1c; border-color:#fecaca;">Delete</button>
              </div>
            </article>
          `;
        })
        .join("");

      grid.querySelectorAll("[data-delete-trip]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const id = Number(btn.dataset.deleteTrip);
          if (!window.confirm(`Delete saved Trip #${id} permanently?`)) return;
          btn.disabled = true;
          try {
            const res = await fetch(`/api/trip/${id}`, { method: "DELETE" });
            if (res.ok) {
              allTrips = allTrips.filter((item) => item.id !== id);
              renderTrips(allTrips);
              const cached = loadPlanFromSession();
              if (cached && cached.id === id) {
                sessionStorage.removeItem(STORAGE_PLAN_KEY);
              }
              showToast(`Deleted Trip #${id} from My Travel Passport.`);
            } else {
              showToast("Failed to delete trip.", "error");
              btn.disabled = false;
            }
          } catch (_e) {
            showToast("Network error deleting trip.", "error");
            btn.disabled = false;
          }
        });
      });
    }

    if (searchInput) {
      searchInput.addEventListener("input", () => {
        const q = searchInput.value.trim().toLowerCase();
        const filtered = allTrips.filter(
          (t) =>
            t.selected_destination.toLowerCase().includes(q) ||
            t.starting_location.toLowerCase().includes(q) ||
            t.departure_date.includes(q)
        );
        renderTrips(filtered);
      });
    }

    loadTrips();
  }

  // ------------------------------------------------------------------------
  // Bootstrap on DOM Ready
  // ------------------------------------------------------------------------
  document.addEventListener("DOMContentLoaded", () => {
    initNavigation();
    initTripForm("heroTripForm");
    initTripForm("fullPlanTripForm");

    const page = document.body.dataset.page;
    if (page === "dashboard") initDashboardPage();
    if (page === "destinations") initDestinationsPage();
    if (page === "budget") initBudgetPage();
    if (page === "itinerary") initItineraryPage();
    if (page === "passport") initPassportPage();
  });
})();
