/* Phase 6: independent exact live and selected-time calculations. */
(function () {
    "use strict";
    const el = id => document.getElementById(id);
    const timeFormat = new Intl.DateTimeFormat("en-GB", {timeZone: "Asia/Kolkata", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23"});
    const dateFormat = new Intl.DateTimeFormat("en-GB", {timeZone: "Asia/Kolkata", day: "numeric", month: "long", year: "numeric"});
    const inputFormat = new Intl.DateTimeFormat("en-CA", {timeZone: "Asia/Kolkata", year: "numeric", month: "2-digit", day: "2-digit"});
    let active = false, liveRequest = null, selectedRequest = null, lastSample = null;

    function updateClock() {
        const now = new Date();
        el("moonClock").textContent = timeFormat.format(now);
        el("moonClockDate").textContent = dateFormat.format(now);
        if (lastSample && Date.now() - Date.parse(lastSample) > 5000) {
            el("moonLiveStatus").textContent = "Delayed — showing the last calculated position; reconnecting…";
        }
    }

    function useNow() {
        const now = new Date();
        const parts = Object.fromEntries(inputFormat.formatToParts(now).map(p => [p.type, p.value]));
        el("moonDate").value = `${parts.year}-${parts.month}-${parts.day}`;
        el("moonTime").value = timeFormat.format(now);
    }

    async function calculate(timestamp, controller) {
        const timeout = setTimeout(() => controller.abort(), 12000);
        try {
            const response = await fetch("/api/moon/position", {
                method: timestamp ? "POST" : "GET", cache: "no-store", signal: controller.signal,
                ...(timestamp ? {headers: {"Content-Type": "application/json"}, body: JSON.stringify({timestamp})} : {})
            });
            const data = await response.json();
            if (!response.ok) {
                const detail = Array.isArray(data.detail) ? data.detail.map(error => error.msg).join("; ") : data.detail;
                throw new Error(detail || "Moon calculation unavailable. Please try again.");
            }
            return data;
        } catch (error) {
            if (error.name === "AbortError") throw new Error("Calculation timed out. Please try again.");
            throw error;
        } finally { clearTimeout(timeout); }
    }

    async function refreshLive() {
        if (!active || document.hidden || liveRequest) return;
        const controller = new AbortController();
        liveRequest = controller;
        try {
            const data = await calculate(null, controller);
            if (controller !== liveRequest) return;
            lastSample = data.timestamp_utc;
            el("moonLiveLongitude").textContent = data.longitude_dms;
            el("moonLiveDetails").textContent = `${data.zodiac_sign} · ${data.within_sign_dms} within sign · ${data.nakshatra} · Pada ${data.pada}`;
            el("moonLiveTimestamp").textContent = `Calculated at ${data.formatted_ist}`;
            el("moonLiveTimestamp").dataset.utc = data.timestamp_utc;
            el("moonLiveStatus").textContent = "Live · Exact calculation requested every second";
            el("moonLiveEngine").textContent = `${data.ephemeris_status.engine} · ${data.ephemeris_status.note}`;
            updateClock();
        } catch (error) {
            if (controller === liveRequest) {
                el("moonLiveStatus").textContent = `${lastSample ? "Last calculated position — " : "Live position unavailable — "}${error.message} Retrying…`;
            }
        } finally { if (controller === liveRequest) liveRequest = null; }
    }

    function resync() {
        if (liveRequest) liveRequest.abort();
        liveRequest = null;
        updateClock();
        refreshLive();
    }

    function clearResult() {
        if (selectedRequest) selectedRequest.abort();
        selectedRequest = null;
        el("moonResult").hidden = true;
        el("moonLookupError").hidden = true;
        el("moonFind").disabled = false;
        el("moonFind").textContent = "Find Moon Degree";
    }

    el("moonLookupForm").addEventListener("submit", async event => {
        event.preventDefault();
        if (!el("moonLookupForm").reportValidity()) return;
        clearResult();
        const date = el("moonDate").value, time = el("moonTime").value;
        const timestamp = `${date}T${time.length === 5 ? time + ":00" : time}+05:30`;
        const controller = new AbortController();
        selectedRequest = controller;
        el("moonFind").disabled = true;
        el("moonFind").textContent = "Calculating…";
        try {
            const data = await calculate(timestamp, controller);
            if (controller !== selectedRequest) return;
            const fields = {Date: data.selected_date, Time: data.selected_time, Longitude: data.longitude_dms,
                Sign: data.zodiac_sign, Within: data.within_sign_dms, Nakshatra: data.nakshatra, Pada: data.pada,
                Engine: `${data.ephemeris_status.engine} · ${data.ephemeris_status.note}`, UTC: `Calculation timestamp (UTC): ${data.timestamp_utc}`};
            Object.entries(fields).forEach(([name, value]) => { el(`moonResult${name}`).textContent = value; });
            el("moonResult").hidden = false;
        } catch (error) {
            if (controller !== selectedRequest) return;
            el("moonLookupError").textContent = error.message;
            el("moonLookupError").hidden = false;
        } finally {
            if (controller === selectedRequest) {
                selectedRequest = null;
                el("moonFind").disabled = false;
                el("moonFind").textContent = "Find Moon Degree";
            }
        }
    });
    el("moonUseNow").addEventListener("click", useNow);
    el("moonClear").addEventListener("click", clearResult);
    document.addEventListener("visibilitychange", resync);
    window.addEventListener("pageshow", resync);
    window.addEventListener("online", resync);
    window.moonTracker = {setActive(value) { active = value; resync(); }};
    useNow();
    updateClock();
    setInterval(() => { if (active && !document.hidden) { updateClock(); refreshLive(); } }, 1000);
})();
