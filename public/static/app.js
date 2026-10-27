/* ═══════════════════════════════════════════════════════════════════
   Vedic Hora & Sukshma Hora Calculator — Frontend Application Logic
   Phase 1: Vedic Hora & Sukshma Hora Calculator
   Phase 2: Nakshatra Calendar (27 Sidereal Divisions, Swiss Ephemeris)
   ═══════════════════════════════════════════════════════════════════ */

(function () {
    "use strict";

    // ─── Tab Navigation DOM References ──────────────────────────
    const tabBtnHora = document.getElementById("tabBtnHora");
    const tabBtnNakshatra = document.getElementById("tabBtnNakshatra");
    const horaTab = document.getElementById("horaTab");
    const nakshatraTab = document.getElementById("nakshatraTab");

    // ─── Phase 1: Hora Calculator DOM References ─────────────────
    const dateInput = document.getElementById("dateInput");
    const btnToday = document.getElementById("btnToday");
    const locationSelect = document.getElementById("locationSelect");
    const fromTimeInput = document.getElementById("fromTimeInput");
    const toTimeInput = document.getElementById("toTimeInput");
    const generateBtn = document.getElementById("generateBtn");
    const btnText = generateBtn ? generateBtn.querySelector(".btn-text") : null;
    const btnIcon = generateBtn ? generateBtn.querySelector(".btn-icon") : null;
    const btnSpinner = generateBtn ? generateBtn.querySelector(".btn-spinner") : null;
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

    // ─── Phase 2: Nakshatra Calendar DOM References ──────────────
    const nakshatraSelect = document.getElementById("nakshatraSelect");
    const nakshatraLocationSelect = document.getElementById("nakshatraLocationSelect");
    const nakshatraFromDate = document.getElementById("nakshatraFromDate");
    const nakshatraToDate = document.getElementById("nakshatraToDate");
    const findNakshatraBtn = document.getElementById("findNakshatraBtn");
    const nakBtnText = findNakshatraBtn ? findNakshatraBtn.querySelector(".btn-text") : null;
    const nakBtnIcon = findNakshatraBtn ? findNakshatraBtn.querySelector(".btn-icon") : null;
    const nakBtnSpinner = findNakshatraBtn ? findNakshatraBtn.querySelector(".btn-spinner") : null;
    const nakshatraErrorBanner = document.getElementById("nakshatraErrorBanner");

    const nakshatraSummarySection = document.getElementById("nakshatraSummarySection");
    const nakSummaryName = document.getElementById("nakSummaryName");
    const nakSummarySpan = document.getElementById("nakSummarySpan");
    const nakSummaryRuler = document.getElementById("nakSummaryRuler");
    const nakSummaryCount = document.getElementById("nakSummaryCount");
    const nakSummaryRange = document.getElementById("nakSummaryRange");

    const nakshatraResultsSection = document.getElementById("nakshatraResultsSection");
    const nakTableTitle = document.getElementById("nakTableTitle");
    const nakRowCountBadge = document.getElementById("nakRowCountBadge");

    const btnTableView = document.getElementById("btnTableView");
    const btnCalendarView = document.getElementById("btnCalendarView");
    const btn12HourFormat = document.getElementById("btn12HourFormat");
    const btn24HourFormat = document.getElementById("btn24HourFormat");

    const downloadNakshatraExcelBtn = document.getElementById("downloadNakshatraExcelBtn");
    const downloadNakshatraCsvBtn = document.getElementById("downloadNakshatraCsvBtn");
    const printNakshatraBtn = document.getElementById("printNakshatraBtn");

    const nakTableViewContainer = document.getElementById("nakTableViewContainer");
    const nakshatraTableWrapper = document.getElementById("nakshatraTableWrapper");

    const nakPaginationBar = document.getElementById("nakPaginationBar");
    const nakPaginationInfo = document.getElementById("nakPaginationInfo");
    const nakPageSizeSelect = document.getElementById("nakPageSizeSelect");
    const nakPrevPageBtn = document.getElementById("nakPrevPageBtn");
    const nakPageNumDisplay = document.getElementById("nakPageNumDisplay");
    const nakNextPageBtn = document.getElementById("nakNextPageBtn");

    const nakCalendarViewContainer = document.getElementById("nakCalendarViewContainer");
    const nakCalendarMonthsGrid = document.getElementById("nakCalendarMonthsGrid");

    // ─── State ──────────────────────────────────────────────────
    let isCalculating = false;
    let lastCalculationParams = null;
    let cachedRows = [];
    let activeRulerFilter = "all";
    let isHandwritingMode = true;

    // Phase 2 State
    let nakshatrasList = [];
    let nakOccurrences = [];
    let nakCurrentPage = 1;
    let nakPageSize = 25;
    let nakTimeFormat = "12h";
    let nakViewMode = "table";
    let lastNakshatraParams = null;
    let isNakCalculating = false;

    // Clone the existing input panel so its markup and design stay identical.
    const subSubPane = document.getElementById("subSubHoraTab");
    const subSubTabBtn = document.getElementById("tabBtnSubSub");
    const subSubPanel = document.getElementById("inputPanel").cloneNode(true);
    subSubPanel.querySelectorAll("[id], [for]").forEach((element) => {
        if (element.id) element.id = "subSub_" + element.id;
        if (element.htmlFor) element.htmlFor = "subSub_" + element.htmlFor;
    });
    subSubPanel.id = "subSubInputPanel";
    subSubPanel.querySelectorAll("[data-preset]").forEach((element) => {
        element.dataset.subSubPreset = element.dataset.preset;
        delete element.dataset.preset;
    });
    document.getElementById("subSubInputHost").appendChild(subSubPanel);
    const subSubControls = {
        date: document.getElementById("subSub_dateInput"),
        location: document.getElementById("subSub_locationSelect"),
        from: document.getElementById("subSub_fromTimeInput"),
        to: document.getElementById("subSub_toTimeInput"),
        error: showSubSubError,
    };
    const subSubGenerate = document.getElementById("subSub_generateBtn");
    subSubGenerate.querySelector(".btn-text").textContent = "Generate Sub-Sub Hora";
    let lastSubSubParams = null;
    const d2Feature = window.D2.createFeature({
        inputPanel: document.getElementById("inputPanel"),
        quickPreset: handleQuickPreset,
    });

    // ─── Initialisation ─────────────────────────────────────────
    const d1d9Feature = window.D1D9.createFeature();
    function init() {
        initTheme();
        startIstClock();
        initTabs();

        // Phase 1 Setup
        setDefaultDate();
        subSubControls.date.value = dateInput.value;
        d2Feature.setDate(dateInput.value);
        loadLocations();

        // Phase 2 Setup
        loadNakshatras();
        initNakshatraDateDefaults();

        attachEventListeners();
    }

    function attachEventListeners() {
        // Tab switching
        tabBtnHora.addEventListener("click", () => switchTab("horaTab"));
        tabBtnNakshatra.addEventListener("click", () => switchTab("nakshatraTab"));
        subSubTabBtn.addEventListener("click", () => switchTab("subSubHoraTab"));
        document.getElementById("tabBtnD2").addEventListener("click", () => switchTab("d2Tab"));
        document.getElementById("tabBtnD1D9").addEventListener("click", () => switchTab("d1d9Tab"));
        document.getElementById("tabBtnMoon").addEventListener("click", () => switchTab("moonTab"));
        document.getElementById("subSub_btnToday").addEventListener("click", () => {
            subSubControls.date.value = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date());
        });
        subSubPanel.querySelectorAll("[data-sub-sub-preset]").forEach((pill) => {
            pill.addEventListener("click", () => handleQuickPreset(pill.dataset.subSubPreset, subSubControls));
        });
        subSubGenerate.addEventListener("click", handleSubSubGenerate);
        for (const format of ["excel", "pdf"]) {
            document.getElementById(format === "excel" ? "subSubExcel" : "subSubPdf").addEventListener("click", () => {
                handleDownload(format, {
                    params: lastSubSubParams,
                    button: document.getElementById(format === "excel" ? "subSubExcel" : "subSubPdf"),
                    endpoint: `/api/download/sub-sub-${format}`,
                    filename: "Sub_Sub_Hora",
                    error: showSubSubError,
                });
            });
        }

        // Phase 1 Listeners
        btnToday.addEventListener("click", setDefaultDate);
        generateBtn.addEventListener("click", handleGenerate);
        downloadExcelBtn.addEventListener("click", () => handleDownload("excel"));
        downloadPdfBtn.addEventListener("click", () => handleDownload("pdf"));
        printTableBtn.addEventListener("click", () => window.print());

        themeToggleBtn.addEventListener("click", toggleTheme);

        btnHandwritingMode.addEventListener("click", () => setViewMode(true));
        btnCompactMode.addEventListener("click", () => setViewMode(false));

        document.querySelectorAll(".preset-pill[data-preset]").forEach((pill) => {
            pill.addEventListener("click", () => handleQuickPreset(pill.dataset.preset));
        });

        planetFilters.querySelectorAll(".filter-pill").forEach((pill) => {
            pill.addEventListener("click", () => handlePlanetFilter(pill));
        });

        // Phase 2 Listeners
        findNakshatraBtn.addEventListener("click", handleFindNakshatra);
        downloadNakshatraExcelBtn.addEventListener("click", () => handleNakshatraDownload("excel"));
        downloadNakshatraCsvBtn.addEventListener("click", () => handleNakshatraDownload("csv"));
        printNakshatraBtn.addEventListener("click", () => window.print());

        btnTableView.addEventListener("click", () => setNakViewMode("table"));
        btnCalendarView.addEventListener("click", () => setNakViewMode("calendar"));

        btn12HourFormat.addEventListener("click", () => setNakTimeFormat("12h"));
        btn24HourFormat.addEventListener("click", () => setNakTimeFormat("24h"));

        document.querySelectorAll("#nakshatraShortcuts .preset-pill").forEach((pill) => {
            pill.addEventListener("click", () => handleNakshatraShortcut(pill.dataset.nakRange));
        });

        nakPageSizeSelect.addEventListener("change", (e) => {
            nakPageSize = e.target.value === "all" ? "all" : parseInt(e.target.value, 10);
            nakCurrentPage = 1;
            renderNakshatraTable();
        });

        nakPrevPageBtn.addEventListener("click", () => {
            if (nakCurrentPage > 1) {
                nakCurrentPage--;
                renderNakshatraTable();
                nakshatraTableWrapper.scrollIntoView({ behavior: "smooth", block: "start" });
            }
        });

        nakNextPageBtn.addEventListener("click", () => {
            let pageSize = nakPageSize === "all" ? nakOccurrences.length : parseInt(nakPageSize, 10);
            let totalPages = Math.ceil(nakOccurrences.length / pageSize) || 1;
            if (nakCurrentPage < totalPages) {
                nakCurrentPage++;
                renderNakshatraTable();
                nakshatraTableWrapper.scrollIntoView({ behavior: "smooth", block: "start" });
            }
        });
    }

    // ─── Tab Switching ──────────────────────────────────────────
    function switchTab(tabId) {
        const isD1D9 = tabId === "d1d9Tab";
        document.getElementById("tabBtnD1D9").classList.toggle("active", isD1D9);
        document.getElementById("d1d9Tab").style.display = isD1D9 ? "block" : "none";
        if (isD1D9) {
            document.querySelectorAll(".nav-tab:not(#tabBtnD1D9)").forEach(button => button.classList.remove("active"));
            document.querySelectorAll(".tab-pane:not(#d1d9Tab)").forEach(pane => { pane.style.display = "none"; });
            d2Feature.pause(); window.moonTracker.setActive(false);
            history.replaceState(null, null, "#d1-d9");
            return;
        }
        const isMoon = tabId === "moonTab";
        document.getElementById("tabBtnMoon").classList.toggle("active", isMoon);
        document.getElementById("moonTab").style.display = isMoon ? "block" : "none";
        window.moonTracker.setActive(isMoon);
        if (isMoon) {
            document.querySelectorAll(".nav-tab:not(#tabBtnMoon)").forEach(button => button.classList.remove("active"));
            [horaTab, nakshatraTab, subSubPane, document.getElementById("d2Tab")].forEach(pane => { pane.style.display = "none"; });
            d2Feature.pause();
            history.replaceState(null, null, "#moon");
            return;
        }
        const isD2 = tabId === "d2Tab";
        document.getElementById("tabBtnD2").classList.toggle("active", isD2);
        document.getElementById("d2Tab").style.display = isD2 ? "block" : "none";
        if (!isD2) d2Feature.pause();
        if (isD2) {
            [tabBtnHora, tabBtnNakshatra, subSubTabBtn].forEach(button => button.classList.remove("active"));
            [horaTab, nakshatraTab, subSubPane].forEach(pane => { pane.style.display = "none"; });
            history.replaceState(null, null, "#d2");
            return;
        }
        const isSubSub = tabId === "subSubHoraTab";
        subSubTabBtn.classList.toggle("active", isSubSub);
        subSubPane.style.display = isSubSub ? "block" : "none";
        if (isSubSub) {
            tabBtnHora.classList.remove("active");
            tabBtnNakshatra.classList.remove("active");
            horaTab.style.display = "none";
            nakshatraTab.style.display = "none";
            history.replaceState(null, null, "#sub-sub-hora");
            return;
        }
        if (tabId === "nakshatraTab") {
            tabBtnNakshatra.classList.add("active");
            tabBtnHora.classList.remove("active");
            nakshatraTab.style.display = "block";
            horaTab.style.display = "none";
            if (window.location.hash !== "#nakshatra") {
                history.replaceState(null, null, "#nakshatra");
            }
        } else {
            tabBtnHora.classList.add("active");
            tabBtnNakshatra.classList.remove("active");
            horaTab.style.display = "block";
            nakshatraTab.style.display = "none";
            if (window.location.hash !== "#hora") {
                history.replaceState(null, null, "#hora");
            }
        }
    }

    function initTabs() {
        if (window.location.hash === "#d1-d9") {
            switchTab("d1d9Tab");
        } else if (window.location.hash === "#moon") {
            switchTab("moonTab");
        } else if (window.location.hash === "#d2") {
            switchTab("d2Tab");
        } else if (window.location.hash === "#sub-sub-hora") {
            switchTab("subSubHoraTab");
        } else if (window.location.hash === "#nakshatra") {
            switchTab("nakshatraTab");
        } else {
            switchTab("horaTab");
        }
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

            // Populate Phase 1 Hora location select
            d2Feature.setLocations(data.locations);
            d1d9Feature.setLocations(data.locations);
            locationSelect.innerHTML = "";
            nakshatraLocationSelect.innerHTML = "";

            data.locations.forEach((loc) => {
                const opt1 = document.createElement("option");
                opt1.value = loc.id;
                opt1.textContent = `${loc.name} (${loc.latitude.toFixed(2)}° N, ${loc.longitude.toFixed(2)}° E)`;
                locationSelect.appendChild(opt1);

                const opt2 = document.createElement("option");
                opt2.value = loc.id;
                opt2.textContent = `${loc.name} (${loc.latitude.toFixed(2)}° N, ${loc.longitude.toFixed(2)}° E)`;
                nakshatraLocationSelect.appendChild(opt2);
                subSubControls.location.appendChild(opt1.cloneNode(true));
            });

            if (data.locations.length > 0) {
                locationSelect.value = data.locations[0].id;
                nakshatraLocationSelect.value = data.locations[0].id;
                subSubControls.location.querySelector('option[value=""]').remove();
                subSubControls.location.value = data.locations[0].id;
            }
        } catch (err) {
            showError("Could not load locations: " + err.message);
            d1d9Feature.setLocationError("Could not load locations: " + err.message);
        }
    }

    // ─── Phase 1: Quick Presets Handler ─────────────────────────
    async function handleQuickPreset(preset, controls = null) {
        const fromInput = controls ? controls.from : fromTimeInput;
        const toInput = controls ? controls.to : toTimeInput;
        const reportError = controls ? controls.error : showError;
        if (controls) reportError(""); else hideError();
        const pills = controls ? (controls.panel || subSubPanel).querySelectorAll("[data-sub-sub-preset]") : document.querySelectorAll(".preset-pill[data-preset]");
        pills.forEach((p) => {
            p.classList.toggle("active", (controls ? p.dataset.subSubPreset : p.dataset.preset) === preset);
        });

        const dateVal = controls ? controls.date.value : dateInput.value;
        const locVal = controls ? controls.location.value : locationSelect.value;

        if (preset === "morning") {
            fromInput.value = "08:00";
            toInput.value = "12:00";
            return;
        }
        if (preset === "afternoon") {
            fromInput.value = "12:00";
            toInput.value = "16:00";
            return;
        }
        if (preset === "evening") {
            fromInput.value = "16:00";
            toInput.value = "20:00";
            return;
        }

        if (!dateVal || !locVal) {
            reportError("Please ensure both Date and Location are selected.");
            return;
        }

        try {
            const res = await fetch(`/api/solar-times?date=${encodeURIComponent(dateVal)}&location_id=${encodeURIComponent(locVal)}`);
            if (!res.ok) throw new Error("Failed to calculate solar times.");
            const solar = await res.json();

            if (preset === "full_day") {
                fromInput.value = solar.sunrise;
                toInput.value = solar.next_sunrise;
            } else if (preset === "dina") {
                fromInput.value = solar.sunrise;
                toInput.value = solar.sunset;
            } else if (preset === "ratri") {
                fromInput.value = solar.sunset;
                toInput.value = solar.next_sunrise;
            }
        } catch (err) {
            reportError("Could not calculate solar times: " + err.message);
        }
    }

    // ─── Phase 1: Generate Handler ──────────────────────────────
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

    // ─── Phase 1: Render Astronomical Summary ───────────────────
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

    // ─── Phase 1: Filter & Render Table ─────────────────────────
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

        let maxMins = 0;
        rows.forEach((r) => {
            if (r.minutes.length > maxMins) maxMins = r.minutes.length;
        });

        const table = document.createElement("table");
        table.className = "hora-table";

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

        const tbody = document.createElement("tbody");

        rows.forEach((row) => {
            const tr = document.createElement("tr");

            if (row.is_main_ruler) {
                tr.classList.add("main-ruler");
                tr.classList.add(`ruler-${row.ruler_vedic}`);
            }

            const tdName = document.createElement("td");
            const indicator = document.createElement("span");
            indicator.className = "sub-indicator";
            tdName.appendChild(indicator);
            tdName.appendChild(document.createTextNode(row.subdivision_name));
            tr.appendChild(tdName);

            const tdTime = document.createElement("td");
            tdTime.textContent = row.time_range;
            tr.appendChild(tdTime);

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

        tableWrapper.className = isHandwritingMode ? "table-wrapper mode-handwriting" : "table-wrapper mode-compact";
        tableSection.style.display = "block";
    }

    function setViewMode(handwriting) {
        isHandwritingMode = handwriting;
        btnHandwritingMode.classList.toggle("active", handwriting);
        btnCompactMode.classList.toggle("active", !handwriting);
        tableWrapper.className = isHandwritingMode ? "table-wrapper mode-handwriting" : "table-wrapper mode-compact";
    }

    // ─── Phase 1: Download Handler ──────────────────────────────
    async function handleDownload(format, options = {}) {
        const params = options.params === undefined ? lastCalculationParams : options.params;
        const reportError = options.error || showError;
        if (!params) {
            reportError("Please generate a table first.");
            return;
        }

        const btn = options.button || (format === "excel" ? downloadExcelBtn : downloadPdfBtn);
        btn.disabled = true;
        const originalHtml = btn.innerHTML;
        btn.innerHTML = `<span class="btn-spinner" style="border-color:currentColor;border-top-color:transparent;"></span> Generating…`;

        try {
            const res = await fetch(options.endpoint || `/api/download/${format}`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(params),
            });

            if (!res.ok) {
                const errData = await res.json().catch(() => ({}));
                throw new Error(errData.detail || `Download failed (${res.status}).`);
            }

            const blob = await res.blob();
            const ext = format === "excel" ? "xlsx" : "pdf";
            const filename = `${options.filename || "Hora_Table"}_${params.date_str}.${ext}`;
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = filename;
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        } catch (err) {
            reportError(err.message);
        } finally {
            btn.disabled = false;
            btn.innerHTML = originalHtml;
        }
    }

    function showSubSubError(message) {
        const banner = document.getElementById("subSub_errorBanner");
        banner.textContent = message;
        banner.style.display = message ? "block" : "none";
    }

    async function handleSubSubGenerate() {
        if (subSubGenerate.disabled) return;
        showSubSubError("");
        if (![subSubControls.date, subSubControls.location, subSubControls.from, subSubControls.to].every(input => input.reportValidity() && input.value)) {
            showSubSubError("Please select a date, location, FROM and TO time.");
            return;
        }
        const params = {
            date_str: subSubControls.date.value, location_id: subSubControls.location.value,
            from_time: subSubControls.from.value, to_time: subSubControls.to.value,
        };
        subSubGenerate.disabled = true;
        subSubGenerate.querySelector(".btn-spinner").style.display = "inline-block";
        try {
            const response = await fetch("/api/sub-sub-hora", {
                method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(params),
            });
            const data = await response.json();
            if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Could not generate Sub-Sub Horas.");
            lastSubSubParams = params;
            const table = document.createElement("table");
            table.className = "sub-sub-table";
            const header = table.createTHead().insertRow();
            ["Main Hora", "Sub-Hora", "Sub-Sub Hora", "Start Time", "End Time"].forEach(label => {
                const th = document.createElement("th");
                th.scope = "col";
                th.textContent = label;
                header.appendChild(th);
            });
            const body = table.createTBody();
            for (const row of data.rows) {
                const tr = body.insertRow();
                ["main_hora", "sub_hora", "sub_sub_hora", "start_time", "end_time"].forEach((key, index) => {
                    const cell = tr.insertCell();
                    cell.textContent = row[key];
                    if (index === 0) cell.style.backgroundColor = `var(--fill-${row.main_hora})`;
                    if (index === 3) cell.title = `${row.start_date} IST`;
                    if (index === 4) cell.title = `${row.end_date} IST`;
                });
            }
            document.getElementById("subSubTableWrapper").replaceChildren(table);
            document.getElementById("subSubCount").textContent = `${data.rows.length} Sub-Sub Horas`;
            document.getElementById("subSubResults").style.display = "block";
        } catch (error) {
            showSubSubError(error.message);
        } finally {
            subSubGenerate.disabled = false;
            subSubGenerate.querySelector(".btn-spinner").style.display = "none";
        }
    }

    // ═════════════════════════════════════════════════════════════
    // ───── PHASE 2: NAKSHATRA CALENDAR LOGIC ────────────────────
    // ═════════════════════════════════════════════════════════════

    // ─── Load Nakshatras ────────────────────────────────────────
    async function loadNakshatras() {
        try {
            const res = await fetch("/api/nakshatras");
            if (!res.ok) throw new Error("Failed to load Nakshatras.");
            const data = await res.json();
            nakshatrasList = data.nakshatras || [];
            nakshatraSelect.innerHTML = "";

            nakshatrasList.forEach((nak) => {
                const opt = document.createElement("option");
                opt.value = nak.index;
                const deg = Math.floor(nak.span_start_deg);
                const min = Math.round((nak.span_start_deg - deg) * 60);
                const degStr = `${deg}°${String(min).padStart(2, "0")}′`;
                opt.textContent = `${nak.index}. ${nak.name} (${nak.ruler} · ${degStr})`;
                nakshatraSelect.appendChild(opt);
            });

            if (nakshatrasList.length > 0) {
                nakshatraSelect.value = "1"; // Default to Ashwini
            }
        } catch (err) {
            showNakError("Could not load Nakshatra list: " + err.message);
        }
    }

    // ─── Date Defaults for Nakshatra Calendar ───────────────────
    function initNakshatraDateDefaults() {
        const now = new Date();
        const istDate = new Date(now.toLocaleString("en-US", { timeZone: "Asia/Kolkata" }));
        const y = istDate.getFullYear();
        nakshatraFromDate.value = `${y}-01-01`;
        nakshatraToDate.value = `${y}-12-31`;
    }

    // ─── Nakshatra Date Range Shortcuts ─────────────────────────
    function handleNakshatraShortcut(rangeKey) {
        document.querySelectorAll("#nakshatraShortcuts .preset-pill").forEach((p) => {
            p.classList.toggle("active", p.dataset.nakRange === rangeKey);
        });

        const now = new Date();
        const istDate = new Date(now.toLocaleString("en-US", { timeZone: "Asia/Kolkata" }));
        const y = istDate.getFullYear();
        const m = istDate.getMonth();

        function fmtDate(d) {
            const yy = d.getFullYear();
            const mm = String(d.getMonth() + 1).padStart(2, "0");
            const dd = String(d.getDate()).padStart(2, "0");
            return `${yy}-${mm}-${dd}`;
        }

        if (rangeKey === "this_year") {
            nakshatraFromDate.value = `${y}-01-01`;
            nakshatraToDate.value = `${y}-12-31`;
        } else if (rangeKey === "prev_year") {
            nakshatraFromDate.value = `${y - 1}-01-01`;
            nakshatraToDate.value = `${y - 1}-12-31`;
        } else if (rangeKey === "next_year") {
            nakshatraFromDate.value = `${y + 1}-01-01`;
            nakshatraToDate.value = `${y + 1}-12-31`;
        } else if (rangeKey === "this_month") {
            const firstDay = new Date(y, m, 1);
            const lastDay = new Date(y, m + 1, 0);
            nakshatraFromDate.value = fmtDate(firstDay);
            nakshatraToDate.value = fmtDate(lastDay);
        } else if (rangeKey === "next_month") {
            const firstDay = new Date(y, m + 1, 1);
            const lastDay = new Date(y, m + 2, 0);
            nakshatraFromDate.value = fmtDate(firstDay);
            nakshatraToDate.value = fmtDate(lastDay);
        } else if (rangeKey === "today") {
            const todayStr = fmtDate(istDate);
            nakshatraFromDate.value = todayStr;
            nakshatraToDate.value = todayStr;
        }
    }

    // ─── Time Format Toggle ─────────────────────────────────────
    function setNakTimeFormat(format) {
        nakTimeFormat = format;
        btn12HourFormat.classList.toggle("active", format === "12h");
        btn24HourFormat.classList.toggle("active", format === "24h");
        if (nakOccurrences.length > 0) {
            renderNakshatraView();
        }
    }

    // ─── View Mode Toggle (Table vs Calendar) ───────────────────
    function setNakViewMode(mode) {
        nakViewMode = mode;
        btnTableView.classList.toggle("active", mode === "table");
        btnCalendarView.classList.toggle("active", mode === "calendar");
        renderNakshatraView();
    }

    // ─── Find Nakshatra Handler ─────────────────────────────────
    async function handleFindNakshatra() {
        if (isNakCalculating) return;
        hideNakError();

        const nakId = parseInt(nakshatraSelect.value, 10);
        const locId = nakshatraLocationSelect.value;
        const fromD = nakshatraFromDate.value;
        const toD = nakshatraToDate.value;

        if (isNaN(nakId) || nakId < 1 || nakId > 27) {
            showNakError("Please select a valid Nakshatra.");
            return;
        }
        if (!locId) {
            showNakError("Please select a location preset.");
            return;
        }
        if (!fromD) {
            showNakError("Please select a From Date.");
            return;
        }
        if (!toD) {
            showNakError("Please select a To Date.");
            return;
        }
        if (toD < fromD) {
            showNakError("To Date must be on or after From Date.");
            return;
        }

        const params = {
            nakshatra_id: nakId,
            location_id: locId,
            from_date: fromD,
            to_date: toD,
            time_format: nakTimeFormat,
        };

        setNakLoading(true);

        try {
            const res = await fetch("/api/nakshatra-calendar", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(params),
            });

            if (!res.ok) {
                const errData = await res.json().catch(() => ({}));
                throw new Error(errData.detail || `Server error (${res.status}).`);
            }

            const data = await res.json();
            lastNakshatraParams = params;
            nakOccurrences = data.occurrences || [];
            nakCurrentPage = 1;

            renderNakSummary(data);
            nakshatraResultsSection.style.display = "block";
            renderNakshatraView();

            setTimeout(() => {
                nakshatraSummarySection.scrollIntoView({ behavior: "smooth", block: "start" });
            }, 100);
        } catch (err) {
            showNakError(err.message);
        } finally {
            setNakLoading(false);
        }
    }

    // ─── Render Nakshatra Summary Metrics ───────────────────────
    function renderNakSummary(data) {
        nakSummaryName.textContent = `${data.nakshatra.name} (#${data.nakshatra.index})`;
        const startDeg = Math.floor(data.nakshatra.span_start_deg);
        const startMin = Math.round((data.nakshatra.span_start_deg - startDeg) * 60);
        const endDeg = Math.floor(data.nakshatra.span_end_deg);
        const endMin = Math.round((data.nakshatra.span_end_deg - endDeg) * 60);
        nakSummarySpan.textContent = `Span: ${startDeg}°${String(startMin).padStart(2, "0")}′ – ${endDeg}°${String(endMin).padStart(2, "0")}′ (Lahiri Sidereal)`;

        nakSummaryRuler.textContent = data.nakshatra.ruler;
        nakSummaryCount.textContent = `${data.total_count}`;
        nakSummaryRange.textContent = `${data.query.from_date} to ${data.query.to_date}`;

        nakTableTitle.textContent = `${data.nakshatra.name} Occurrences Schedule`;
        nakRowCountBadge.textContent = `${data.total_count} ${data.total_count === 1 ? "Occurrence" : "Occurrences"}`;

        nakshatraSummarySection.style.display = "block";
    }

    // ─── Render Active View (Table or Calendar) ─────────────────
    function renderNakshatraView() {
        if (nakViewMode === "table") {
            nakTableViewContainer.style.display = "block";
            nakCalendarViewContainer.style.display = "none";
            renderNakshatraTable();
        } else {
            nakTableViewContainer.style.display = "none";
            nakCalendarViewContainer.style.display = "block";
            renderNakshatraCalendar();
        }
    }

    // ─── Render Authoritative Results Table ─────────────────────
    function renderNakshatraTable() {
        if (!nakOccurrences || nakOccurrences.length === 0) {
            nakshatraTableWrapper.innerHTML =
                '<div style="padding:40px;text-align:center;color:var(--color-text-muted);font-weight:500;">No occurrences of this Nakshatra overlap the selected date range.</div>';
            nakPaginationBar.style.display = "none";
            return;
        }

        nakPaginationBar.style.display = "flex";

        let pageSize = nakPageSize === "all" ? nakOccurrences.length : parseInt(nakPageSize, 10);
        let totalPages = Math.ceil(nakOccurrences.length / pageSize) || 1;
        if (nakCurrentPage > totalPages) nakCurrentPage = totalPages;
        if (nakCurrentPage < 1) nakCurrentPage = 1;

        let startIndex = (nakCurrentPage - 1) * pageSize;
        let endIndex = Math.min(startIndex + pageSize, nakOccurrences.length);
        let pageRows = nakOccurrences.slice(startIndex, endIndex);

        nakPaginationInfo.textContent = `Showing ${startIndex + 1} to ${endIndex} of ${nakOccurrences.length} occurrences`;
        nakPageNumDisplay.textContent = `Page ${nakCurrentPage} of ${totalPages}`;
        nakPrevPageBtn.disabled = nakCurrentPage <= 1;
        nakNextPageBtn.disabled = nakCurrentPage >= totalPages;

        const table = document.createElement("table");
        table.className = "nakshatra-table";

        const thead = document.createElement("thead");
        thead.innerHTML = `
            <tr>
                <th>No.</th>
                <th>Start Date</th>
                <th>Start Time (IST)</th>
                <th>End Date</th>
                <th>End Time (IST)</th>
                <th>Duration</th>
                <th>Start Weekday</th>
            </tr>
        `;
        table.appendChild(thead);

        const tbody = document.createElement("tbody");
        pageRows.forEach((occ) => {
            const tr = document.createElement("tr");

            const startTimeDisplay = nakTimeFormat === "24h" ? occ.start_time_24h : occ.start_time;
            const endTimeDisplay = nakTimeFormat === "24h" ? occ.end_time_24h : occ.end_time;

            let badgesHtml = "";
            if (occ.spans_multiple_days) {
                badgesHtml += '<span class="badge-tag badge-multiday" title="This occurrence crosses midnight into the next day">+1 Day</span>';
            }
            if (occ.crosses_month) {
                badgesHtml += '<span class="badge-tag badge-cross-month" title="Transitions across month boundary">Month-End</span>';
            }
            if (occ.crosses_year) {
                badgesHtml += '<span class="badge-tag badge-cross-year" title="Transitions across year boundary">Year-End</span>';
            }

            const badgesCell = badgesHtml ? `<div class="transition-badges-cell">${badgesHtml}</div>` : "";

            tr.innerHTML = `
                <td><strong>${occ.index}</strong></td>
                <td>${occ.start_date}</td>
                <td class="td-time">${startTimeDisplay}</td>
                <td>${occ.end_date}</td>
                <td class="td-time">${endTimeDisplay}</td>
                <td class="td-duration" title="${occ.duration_verbose}">${occ.duration}</td>
                <td class="td-weekday">
                    <span>${occ.start_weekday}</span>
                    ${badgesCell}
                </td>
            `;

            tbody.appendChild(tr);
        });

        table.appendChild(tbody);
        nakshatraTableWrapper.innerHTML = "";
        nakshatraTableWrapper.appendChild(table);
    }

    // ─── Render Visual Calendar View ────────────────────────────
    function renderNakshatraCalendar() {
        if (!nakOccurrences || nakOccurrences.length === 0) {
            nakCalendarMonthsGrid.innerHTML =
                '<div style="padding:40px;text-align:center;color:var(--color-text-muted);font-weight:500;">No occurrences found to display in calendar view.</div>';
            return;
        }

        const activeDateMap = new Map();
        nakOccurrences.forEach((occ) => {
            const startD = occ.start_iso.slice(0, 10);
            const endD = occ.end_iso.slice(0, 10);

            if (occ.active_dates) {
                occ.active_dates.forEach((dStr) => {
                    const isStart = dStr === startD;
                    const isEnd = dStr === endD;
                    let type = "full";
                    if (isStart || isEnd) {
                        type = "partial";
                    }
                    activeDateMap.set(dStr, { occ, type, isStart, isEnd });
                });
            }
        });

        const fromD = new Date(lastNakshatraParams.from_date);
        const toD = new Date(lastNakshatraParams.to_date);

        const months = [];
        let cur = new Date(fromD.getFullYear(), fromD.getMonth(), 1);
        const maxMonths = 24;
        let count = 0;

        while (cur <= toD && count < maxMonths) {
            months.push(new Date(cur));
            cur.setMonth(cur.getMonth() + 1);
            count++;
        }

        const monthNames = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
        const weekdayNames = ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"];

        nakCalendarMonthsGrid.innerHTML = "";

        months.forEach((mDate) => {
            const y = mDate.getFullYear();
            const m = mDate.getMonth();
            const firstDayIndex = new Date(y, m, 1).getDay();
            const daysInMonth = new Date(y, m + 1, 0).getDate();

            const card = document.createElement("div");
            card.className = "month-card";

            const title = document.createElement("div");
            title.className = "month-card-title";
            title.textContent = `${monthNames[m]} ${y}`;
            card.appendChild(title);

            const weekdaysRow = document.createElement("div");
            weekdaysRow.className = "month-weekdays-row";
            weekdayNames.forEach((w) => {
                const sp = document.createElement("span");
                sp.textContent = w;
                weekdaysRow.appendChild(sp);
            });
            card.appendChild(weekdaysRow);

            const daysGrid = document.createElement("div");
            daysGrid.className = "month-days-grid";

            for (let i = 0; i < firstDayIndex; i++) {
                const emp = document.createElement("div");
                emp.className = "cal-day-cell empty";
                daysGrid.appendChild(emp);
            }

            for (let d = 1; d <= daysInMonth; d++) {
                const cell = document.createElement("div");
                cell.className = "cal-day-cell";
                cell.textContent = d;

                const dateStr = `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
                if (activeDateMap.has(dateStr)) {
                    const info = activeDateMap.get(dateStr);
                    const occ = info.occ;
                    if (info.type === "full") {
                        cell.classList.add("active-full");
                    } else {
                        cell.classList.add("active-partial");
                    }

                    const timeStr1 = nakTimeFormat === "24h" ? occ.start_time_24h : occ.start_time;
                    const timeStr2 = nakTimeFormat === "24h" ? occ.end_time_24h : occ.end_time;
                    cell.title = `Occurrence #${occ.index} (${occ.nakshatra_name})\nBegins: ${occ.start_date} at ${timeStr1} IST\nEnds: ${occ.end_date} at ${timeStr2} IST\nDuration: ${occ.duration}\n(Click to view in table)`;

                    cell.addEventListener("click", () => {
                        nakViewMode = "table";
                        if (nakPageSize !== "all") {
                            const pSize = parseInt(nakPageSize, 10);
                            nakCurrentPage = Math.ceil(occ.index / pSize);
                        }
                        renderNakshatraView();
                        setTimeout(() => {
                            nakshatraTableWrapper.scrollIntoView({ behavior: "smooth", block: "center" });
                        }, 50);
                    });
                }

                daysGrid.appendChild(cell);
            }

            card.appendChild(daysGrid);
            nakCalendarMonthsGrid.appendChild(card);
        });

        if (count >= maxMonths && cur <= toD) {
            const note = document.createElement("div");
            note.style.gridColumn = "1 / -1";
            note.style.textAlign = "center";
            note.style.padding = "10px";
            note.style.color = "var(--color-text-muted)";
            note.style.fontSize = "0.85rem";
            note.textContent = "Showing first 24 months in calendar view. Use Table View above for complete multi-year list.";
            nakCalendarMonthsGrid.appendChild(note);
        }
    }

    // ─── Phase 2: Download Handler ──────────────────────────────
    async function handleNakshatraDownload(format) {
        if (!lastNakshatraParams) {
            showNakError("Please find Nakshatra occurrences first.");
            return;
        }

        const btn = format === "excel" ? downloadNakshatraExcelBtn : downloadNakshatraCsvBtn;
        btn.disabled = true;
        const originalHtml = btn.innerHTML;
        btn.innerHTML = `<span class="btn-spinner" style="border-color:currentColor;border-top-color:transparent;"></span> Generating…`;

        try {
            const url = format === "excel" ? "/download/nakshatra-excel" : "/download/nakshatra-csv";
            const res = await fetch(url, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(lastNakshatraParams),
            });

            if (!res.ok) {
                const errData = await res.json().catch(() => ({}));
                throw new Error(errData.detail || `Download failed (${res.status}).`);
            }

            const blob = await res.blob();
            const ext = format === "excel" ? "xlsx" : "csv";
            const nakName = nakSummaryName.textContent.split(" ")[0] || "Nakshatra";
            const filename = `Nakshatra_Calendar_${nakName}_${lastNakshatraParams.from_date}_to_${lastNakshatraParams.to_date}.${ext}`;
            const blobUrl = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = blobUrl;
            a.download = filename;
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(blobUrl);
        } catch (err) {
            showNakError(err.message);
        } finally {
            btn.disabled = false;
            btn.innerHTML = originalHtml;
        }
    }

    // ─── UI Helpers ─────────────────────────────────────────────
    function setLoading(loading) {
        isCalculating = loading;
        generateBtn.disabled = loading;
        if (btnText) btnText.style.display = loading ? "none" : "inline";
        if (btnIcon) btnIcon.style.display = loading ? "none" : "inline";
        if (btnSpinner) btnSpinner.style.display = loading ? "inline-block" : "none";
    }

    function setNakLoading(loading) {
        isNakCalculating = loading;
        findNakshatraBtn.disabled = loading;
        if (nakBtnText) nakBtnText.style.display = loading ? "none" : "inline";
        if (nakBtnIcon) nakBtnIcon.style.display = loading ? "none" : "inline";
        if (nakBtnSpinner) nakBtnSpinner.style.display = loading ? "inline-block" : "none";
    }

    function showError(msg) {
        errorBanner.textContent = msg;
        errorBanner.style.display = "block";
    }

    function hideError() {
        errorBanner.style.display = "none";
        errorBanner.textContent = "";
    }

    function showNakError(msg) {
        nakshatraErrorBanner.textContent = msg;
        nakshatraErrorBanner.style.display = "block";
    }

    function hideNakError() {
        nakshatraErrorBanner.style.display = "none";
        nakshatraErrorBanner.textContent = "";
    }

    // ─── Boot ───────────────────────────────────────────────────
    init();
})();
