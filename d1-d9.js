/* D1 and D9 share one request, one timestamp, and the North Indian D2 renderer. */
(function (root) {
    "use strict";
    const escape = value => String(value).replace(/[&<>"']/g, c => ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"}[c]));
    function istTimestamp(date, time) {
        if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !/^\d{2}:\d{2}(:\d{2})?$/.test(time)) {
            throw new Error("Enter a date and exact IST time.");
        }
        // Explicit standard IST, consistent with the existing Moon lookup.
        return `${date}T${time.length === 5 ? time + ":00" : time}+05:30`;
    }
    function renderPositions(positions) {
        return `<table class="d2-position-table"><thead><tr><th>Object</th><th>Sidereal Longitude</th><th>D1 Sign / Degree</th><th>D1 House</th><th>D9 Sign</th><th>D9 House</th><th>Motion</th></tr></thead><tbody>${positions.map(p => `<tr><td>${escape(p.name)} (${escape(p.abbreviation)})</td><td title="${p.longitude}°">${p.longitude.toFixed(8)}°</td><td>${escape(p.d1_sign_name)} (${p.d1_sign}) · ${p.degrees_in_sign.toFixed(6)}°</td><td>${p.d1_house}</td><td>${escape(p.d9_sign_name)} (${p.d9_sign})</td><td>${p.d9_house}</td><td>${p.retrograde === null ? "—" : p.retrograde ? "Retrograde" : "Direct"}</td></tr>`).join("")}</tbody></table>`;
    }
    function createFeature() {
        const $ = id => document.getElementById(id);
        const form = $("d1d9Form"), date = $("d1d9Date"), time = $("d1d9Time");
        const location = $("d1d9Location"), button = $("d1d9Generate");
        const error = $("d1d9Error"), results = $("d1d9Results"), status = $("d1d9Status");
        let data = null, pending = false;
        const parts = Object.fromEntries(new Intl.DateTimeFormat("en-GB", {
            timeZone:"Asia/Kolkata",year:"numeric",month:"2-digit",day:"2-digit",
            hour:"2-digit",minute:"2-digit",second:"2-digit",hourCycle:"h23"
        }).formatToParts(new Date()).map(p => [p.type,p.value]));
        date.value = `${parts.year}-${parts.month}-${parts.day}`;
        time.value = `${parts.hour}:${parts.minute}:${parts.second}`;
        const summary = result => `${result.timestamp.slice(0,10)} · ${result.timestamp.slice(11,19)} IST · ${result.location.name} (${result.location.latitude}°, ${result.location.longitude}°) · ${result.ayanamsha}`;
        form.addEventListener("input", () => {
            results.hidden = true; data = null; error.hidden = true;
            status.textContent = "Generate charts for the selected instant.";
        });
        form.addEventListener("submit", async event => {
            event.preventDefault();
            if (pending || !form.reportValidity()) return;
            pending = true; error.hidden = true; results.hidden = true;
            button.disabled = true; date.disabled = time.disabled = location.disabled = true;
            form.setAttribute("aria-busy", "true");
            button.textContent = "Calculating…"; status.textContent = "Calculating D1 and D9…";
            try {
                const response = await fetch("/api/charts/d1-d9", {method:"POST",
                    headers:{"Content-Type":"application/json"},
                    body:JSON.stringify({timestamp:istTimestamp(date.value,time.value),location_id:location.value})});
                const result = await response.json();
                if (!response.ok) throw new Error(Array.isArray(result.detail) ? result.detail.map(d => d.msg).join("; ") : result.detail || "Chart calculation failed.");
                data = result;
                $("d1d9Summary").textContent = summary(data);
                $("d1Chart").innerHTML = root.D2.renderSVG(data.d1);
                $("d9Chart").innerHTML = root.D2.renderSVG(data.d9);
                const asc = data.positions[0];
                $("d1d9Facts").textContent = `D1 Ascendant: ${asc.d1_sign_name} ${asc.degrees_in_sign.toFixed(6)}° · D9 Ascendant: ${asc.d9_sign_name} · Moon: ${data.moon_nakshatra.name}, Pada ${data.moon_nakshatra.pada}`;
                $("d1d9Positions").innerHTML = renderPositions(data.positions);
                $("d1d9Metadata").textContent = `${data.node_convention} · Whole-sign houses · ${data.ephemeris_note}`;
                results.hidden = false; status.textContent = "Calculated for the exact selected second.";
            } catch (err) {
                data = null; error.textContent = err.message; error.hidden = false;
                status.textContent = "Calculation unavailable. Check your inputs and try again.";
            } finally {
                pending = false; button.disabled = false;
                date.disabled = time.disabled = location.disabled = false;
                form.setAttribute("aria-busy", "false");
                button.textContent = "Generate D1 & D9 Charts";
            }
        });
        for (const division of ["d1", "d9"]) {
            $(division + "Expand").addEventListener("click", () => {
                if (!data) return;
                $("d1d9DialogTitle").textContent = division === "d1" ? "D1 — Lagna / Rashi Chart" : "D9 — Navamsa Chart";
                $("d1d9DialogSummary").textContent = summary(data);
                $("d1d9DialogChart").innerHTML = root.D2.renderSVG(data[division]);
                $("d1d9Dialog").showModal();
            });
        }
        $("d1d9DialogClose").addEventListener("click", () => $("d1d9Dialog").close());
        $("d1d9Dialog").addEventListener("click", event => {
            if (event.target === $("d1d9Dialog")) {
                const box = event.target.getBoundingClientRect();
                if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) event.target.close();
            }
        });
        return {setLocations(locations) {
            location.replaceChildren(...locations.map(loc => new Option(loc.name, loc.id)));
        }, setLocationError(message) {
            error.textContent = message; error.hidden = false;
            status.textContent = "Refresh the page to reload locations.";
        }};
    }
    const api = {createFeature, istTimestamp, renderPositions};
    if (typeof module !== "undefined" && module.exports) module.exports = api;
    else root.D1D9 = api;
})(typeof window !== "undefined" ? window : globalThis);
