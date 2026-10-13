/* ═══════════════════════════════════════════════════════════════════
   Vedic Hora & Sukshma Hora Calculator — Frontend Application Logic
   ═══════════════════════════════════════════════════════════════════ */

(function () {
    "use strict";

    // ─── DOM References ─────────────────────────────────────────
    const dateInput = document.getElementById("dateInput");
    const btnToday = document.getElementById("btnToday");
    const locationSelect = document.getElementById("locationSelect");
    const fromTimeInput = document.getElementById("fromTimeInput");
    const toTimeInput = document.getElementById("toTimeInput");
    const generateBtn = document.getElementById("generateBtn");
    const btnText = generateBtn.querySelector(".btn-text");
    const btnIcon = generateBtn.querySelector(".btn-icon");
    const btnSpinner = generateBtn.querySelector(".btn-spinner");
    const errorBanner = document.getElementById("errorBanner");

    const summarySection = document.getElementById("summarySection");
    const summaryLocation = document.getElementById("summaryLocation");
    const summaryCoords = document.getElementById("summaryCoords");
    const summarySunrise = document.getElementById("summarySunrise");
    const summarySunset = document.getElementById("summarySunset");
    const summaryDayHora = document.getElementById("summaryDayHora");
    const summaryDayRuler = document.getElementById("summaryDayRuler");
    const summaryNextSunrise = document.getElementById("summaryNextSunrise");
    const summaryNakshatra = document.getElementById("summaryNakshatra");
    const summaryNakshatraSub = document.getElementById("summaryNakshatraSub");

    const toolbarSection = document.getElementById("toolbarSection");
    const planetFilters = document.getElementById("planetFilters");
    const btnHandwritingMode = document.getElementById("btnHandwritingMode");
    const btnCompactMode = document.getElementById("btnCompactMode");

    const tableSection = document.getElementById("tableSection");
    const tableWrapper = document.getElementById("tableWrapper");
    const rowCountBadge = document.getElementById("rowCountBadge");

    const downloadExcelBtn = document.getElementById("downloadExcelBtn");
    const downloadPdfBtn = document.getElementById("downloadPdfBtn");
    const printTableBtn = document.getElementById("printTableBtn");

    const themeToggleBtn = document.getElementById("themeToggleBtn");
    const iconSun = themeToggleBtn.querySelector(".icon-sun");
    const iconMoon = themeToggleBtn.querySelector(".icon-moon");
    const istClockText = document.getElementById("istClockText");

    // ─── State ──────────────────────────────────────────────────
    let isCalculating = false;
    let lastCalculationParams = null;
    let cachedRows = [];
    let activeRulerFilter = "all";
    let isHandwritingMode = true;

    // ─── Initialisation ─────────────────────────────────────────
    function init() {
        initTheme();
        startIstClock();
        setDefaultDate();
        loadLocations();
        attachEventListeners();
    }

    function attachEventListeners() {
        btnToday.addEventListener("click", setDefaultDate);
        generateBtn.addEventListener("click", handleGenerate);
        downloadExcelBtn.addEventListener("click", () => handleDownload("excel"));
        downloadPdfBtn.addEventListener("click", () => handleDownload("pdf"));
        printTableBtn.addEventListener("click", () => window.print());

        themeToggleBtn.addEventListener("click", toggleTheme);

        // View mode toggles
        btnHandwritingMode.addEventListener("click", () => setViewMode(true));
        btnCompactMode.addEventListener("click", () => setViewMode(false));

        // Quick Preset Pills
        document.querySelectorAll(".preset-pill").forEach((pill) => {
            pill.addEventListener("click", () => handleQuickPreset(pill.dataset.preset));
        });

        // Filter Pills
        planetFilters.querySelectorAll(".filter-pill").forEach((pill) => {
            pill.addEventListener("click", () => handlePlanetFilter(pill));
        });
    }

    // ─── Theme Management ───────────────────────────────────────
    function initTheme() {
        const savedTheme = localStorage.getItem("hora_theme") || "light";
        setTheme(savedTheme);
    }

    function toggleTheme() {
        const currentTheme = document.documentElement.getAttribute("data-theme") || "light";
        const newTheme = currentTheme === "light" ? "dark" : "light";
        setTheme(newTheme);
    }

    function setTheme(theme) {
        document.documentElement.setAttribute("data-theme", theme);
        localStorage.setItem("hora_theme", theme);
        if (theme === "dark") {
            iconSun.style.display = "none";
            iconMoon.style.display = "block";
        } else {
            iconSun.style.display = "block";
            iconMoon.style.display = "none";
        }
    }

    // ─── Live IST Clock ─────────────────────────────────────────
    function startIstClock() {
        function updateClock() {
            const now = new Date();
            // Indian Standard Time is UTC+5:30
            const istTime = new Date(now.toLocaleString("en-US", { timeZone: "Asia/Kolkata" }));
            const h = String(istTime.getHours()).padStart(2, "0");
            const m = String(istTime.getMinutes()).padStart(2, "0");
            const s = String(istTime.getSeconds()).padStart(2, "0");
            if (istClockText) {
                istClockText.textContent = `IST ${h}:${m}:${s}`;
            }
        }
        updateClock();
        setInterval(updateClock, 1000);
    }

    // ─── Default Date (IST Today) ───────────────────────────────
    function setDefaultDate() {
        const now = new Date();
        const istDate = new Date(now.toLocaleString("en-US", { timeZone: "Asia/Kolkata" }));
        const y = istDate.getFullYear();
        const m = String(istDate.getMonth() + 1).padStart(2, "0");
        const d = String(istDate.getDate()).padStart(2, "0");
        dateInput.value = `${y}-${m}-${d}`;
    }

    // ─── Load Location Presets ──────────────────────────────────
    async function loadLocations() {
        try {
            const res = await fetch("/api/locations");
            if (!res.ok) throw new Error("Failed to load locations.");
            const data = await res.json();
            locationSelect.innerHTML = "";
            data.locations.forEach((loc) => {
                const opt = document.createElement("option");
                opt.value = loc.id;
                opt.textContent = `${loc.name} (${loc.latitude.toFixed(2)}° N, ${loc.longitude.toFixed(2)}° E)`;
                locationSelect.appendChild(opt);
            });
            if (data.locations.length > 0) {
                locationSelect.value = data.locations[0].id;
            }
        } catch (err) {
            showError("Could not load locations: " + err.message);
        }
    }

    // ─── Quick Presets Handler ──────────────────────────────────
    async function handleQuickPreset(preset) {
        hideError();
        // Mark active pill
        document.querySelectorAll(".preset-pill").forEach((p) => {
            p.classList.toggle("active", p.dataset.preset === preset);
        });

        const dateVal = dateInput.value;
        const locVal = locationSelect.value;

        if (preset === "morning") {
            fromTimeInput.value = "08:00";
            toTimeInput.value = "12:00";
            return;
        }
        if (preset === "afternoon") {
            fromTimeInput.value = "12:00";
            toTimeInput.value = "16:00";
            return;
        }
        if (preset === "evening") {
            fromTimeInput.value = "16:00";
            toTimeInput.value = "20:00";
            return;
        }

        // Astronomical presets: fetch solar times
        if (!dateVal || !locVal) {
            showError("Please ensure both Date and Location are selected.");
            return;
        }

        try {
            const res = await fetch(`/api/solar-times?date=${encodeURIComponent(dateVal)}&location_id=${encodeURIComponent(locVal)}`);
            if (!res.ok) throw new Error("Failed to calculate solar times.");
            const solar = await res.json();

            if (preset === "full_day") {
                fromTimeInput.value = solar.sunrise;
                toTimeInput.value = solar.next_sunrise;
            } else if (preset === "dina") {
                fromTimeInput.value = solar.sunrise;
                toTimeInput.value = solar.sunset;
            } else if (preset === "ratri") {
                fromTimeInput.value = solar.sunset;
                toTimeInput.value = solar.next_sunrise;
            }
        } catch (err) {
            showError("Could not calculate solar times: " + err.message);
        }
    }

    // ─── Generate Handler ───────────────────────────────────────
    async function handleGenerate() {
        if (isCalculating) return;

        hideError();
        const params = getParams();
        if (!params) return;

        setLoading(true);

        try {
            const res = await fetch("/api/calculate", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(params),
            });

            if (!res.ok) {
                const errData = await res.json().catch(() => ({}));
                throw new Error(errData.detail || `Server error (${res.status}).`);
            }

            const data = await res.json();
            lastCalculationParams = params;
            cachedRows = data.rows || [];

            renderSummary(data);
            toolbarSection.style.display = "block";
            applyFilterAndRender();

            // Smooth scroll to summary/table
            setTimeout(() => {
                summarySection.scrollIntoView({ behavior: "smooth", block: "start" });
            }, 100);
        } catch (err) {
            showError(err.message);
        } finally {
            setLoading(false);
        }
    }

    function getParams() {
        const dateVal = dateInput.value;
        const locVal = locationSelect.value;
        const fromVal = fromTimeInput.value;
        const toVal = toTimeInput.value;

        if (!dateVal) {
            showError("Please select a date.");
            return null;
        }
        if (!locVal) {
            showError("Please select a location.");
            return null;
        }
        if (!fromVal) {
            showError("Please enter a FROM time.");
            return null;
        }
        if (!toVal) {
            showError("Please enter a TO time.");
            return null;
        }

        return {
            date_str: dateVal,
            from_time: fromVal,
            to_time: toVal,
            location_id: locVal,
        };
    }

    // ─── Render Astronomical Summary ────────────────────────────
    function renderSummary(data) {
        summaryLocation.textContent = data.location.name;
        summaryCoords.textContent = `${data.location.latitude.toFixed(4)}° N, ${data.location.longitude.toFixed(4)}° E (Elev: ${data.location.elevation || 0}m)`;

        summarySunrise.textContent = data.sunrise;
        summarySunset.textContent = data.sunset;
        summaryDayHora.textContent = `Dina Hora length: ~${data.day_hora_duration_mins} mins`;

        summaryDayRuler.textContent = data.day_ruler;
        summaryNextSunrise.textContent = `Next Sunrise: ${data.next_sunrise} (Ratri Hora: ~${data.night_hora_duration_mins}m)`;

        if (data.nakshatra) {
            summaryNakshatra.textContent = `${data.nakshatra.nakshatra_name} (Pada ${data.nakshatra.pada})`;
            summaryNakshatraSub.textContent = `Lord: ${data.nakshatra.ruler} · Moon Longitude: ${data.nakshatra.longitude}`;
        }

        summarySection.style.display = "block";
    }

    // ─── Filter & Render Table ──────────────────────────────────
    function handlePlanetFilter(pill) {
        planetFilters.querySelectorAll(".filter-pill").forEach((p) => p.classList.remove("active"));
        pill.classList.add("active");
        activeRulerFilter = pill.dataset.ruler;
        applyFilterAndRender();
    }

    function applyFilterAndRender() {
        let rowsToRender = cachedRows;
        if (activeRulerFilter !== "all") {
            rowsToRender = cachedRows.filter((r) => r.ruler_vedic === activeRulerFilter);
        }
        renderTable(rowsToRender);
    }

    function renderTable(rows) {
        if (!rows || rows.length === 0) {
            tableWrapper.innerHTML =
                '<div style="padding:40px;text-align:center;color:var(--color-text-muted);font-weight:500;">No subdivisions match the current filter or time range.</div>';
            rowCountBadge.textContent = "0 Subdivisions";
            tableSection.style.display = "block";
            return;
        }

        rowCountBadge.textContent = `${rows.length} Subdivisions`;

        // Determine max minute columns
        let maxMins = 0;
        rows.forEach((r) => {
            if (r.minutes.length > maxMins) maxMins = r.minutes.length;
        });

        // Build Table
        const table = document.createElement("table");
        table.className = "hora-table";

        // Thead
        const thead = document.createElement("thead");
        const headerRow = document.createElement("tr");

        const thSub = document.createElement("th");
        thSub.textContent = "Subdivision";
        headerRow.appendChild(thSub);

        const thTime = document.createElement("th");
        thTime.textContent = "Time";
        headerRow.appendChild(thTime);

        for (let i = 0; i < maxMins; i++) {
            const thMin = document.createElement("th");
            thMin.textContent = "";
            headerRow.appendChild(thMin);
        }
        thead.appendChild(headerRow);
        table.appendChild(thead);

        // Tbody
        const tbody = document.createElement("tbody");

        rows.forEach((row) => {
            const tr = document.createElement("tr");

            if (row.is_main_ruler) {
                tr.classList.add("main-ruler");
                tr.classList.add(`ruler-${row.ruler_vedic}`);
            }

            // Column A: Subdivision Name
            const tdName = document.createElement("td");
            const indicator = document.createElement("span");
            indicator.className = "sub-indicator";
            tdName.appendChild(indicator);
            tdName.appendChild(document.createTextNode(row.subdivision_name));
            tr.appendChild(tdName);

            // Column B: Time Range
            const tdTime = document.createElement("td");
            tdTime.textContent = row.time_range;
            tr.appendChild(tdTime);

            // Minute columns
            for (let i = 0; i < maxMins; i++) {
                const tdMin = document.createElement("td");
                if (i < row.minutes.length) {
                    tdMin.textContent = row.minutes[i].label;
                    tdMin.title = `${row.subdivision_name}: ${row.minutes[i].full_label}`;
                }
                tr.appendChild(tdMin);
            }

            tbody.appendChild(tr);
        });

        table.appendChild(tbody);
        tableWrapper.innerHTML = "";
        tableWrapper.appendChild(table);

        // Set handwriting vs compact class
        tableWrapper.className = isHandwritingMode ? "table-wrapper mode-handwriting" : "table-wrapper mode-compact";
        tableSection.style.display = "block";
    }

    function setViewMode(handwriting) {
        isHandwritingMode = handwriting;
        btnHandwritingMode.classList.toggle("active", handwriting);
        btnCompactMode.classList.toggle("active", !handwriting);
        tableWrapper.className = isHandwritingMode ? "table-wrapper mode-handwriting" : "table-wrapper mode-compact";
    }

    // ─── Download Handler ───────────────────────────────────────
    async function handleDownload(format) {
        if (!lastCalculationParams) {
            showError("Please generate a table first.");
            return;
        }

        const btn = format === "excel" ? downloadExcelBtn : downloadPdfBtn;
        btn.disabled = true;
        const originalHtml = btn.innerHTML;
        btn.innerHTML = `<span class="btn-spinner" style="border-color:currentColor;border-top-color:transparent;"></span> Generating…`;

        try {
            const res = await fetch(`/api/download/${format}`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(lastCalculationParams),
            });

            if (!res.ok) {
                const errData = await res.json().catch(() => ({}));
                throw new Error(errData.detail || `Download failed (${res.status}).`);
            }

            // Trigger file download
            const blob = await res.blob();
            const ext = format === "excel" ? "xlsx" : "pdf";
            const filename = `Hora_Table_${lastCalculationParams.date_str}.${ext}`;
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = filename;
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        } catch (err) {
            showError(err.message);
        } finally {
            btn.disabled = false;
            btn.innerHTML = originalHtml;
        }
    }

    // ─── UI Helpers ─────────────────────────────────────────────
    function setLoading(loading) {
        isCalculating = loading;
        generateBtn.disabled = loading;
        btnText.style.display = loading ? "none" : "inline";
        btnIcon.style.display = loading ? "none" : "inline";
        btnSpinner.style.display = loading ? "inline-block" : "none";
    }

    function showError(msg) {
        errorBanner.textContent = msg;
        errorBanner.style.display = "block";
    }

    function hideError() {
        errorBanner.style.display = "none";
        errorBanner.textContent = "";
    }

    // ─── Boot ───────────────────────────────────────────────────
    init();
})();
