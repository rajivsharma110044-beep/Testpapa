/* Shared SVG renderer and exact-instant simulation. No interpolated placements. */
(function (root) {
    "use strict";
    const escape = value => String(value).replace(/[&<>"']/g, c => ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"}[c]));
    // Fixed houses anticlockwise: top diamond, two upper-left triangles,
    // left diamond, two lower-left triangles, bottom, then the right side.
    const regions = [
        ["300,0 450,150 300,300 150,150",300,108],
        ["0,0 300,0 150,150",150,25], ["0,0 150,150 0,300",50,125],
        ["0,300 150,150 300,300 150,450",150,258],
        ["0,300 150,450 0,600",50,425], ["0,600 150,450 300,600",150,510],
        ["300,300 450,450 300,600 150,450",300,408],
        ["300,600 450,450 600,600",450,510], ["600,300 600,600 450,450",550,425],
        ["300,300 450,150 600,300 450,450",450,258],
        ["600,0 600,300 450,150",550,125], ["300,0 600,0 450,150",450,25],
    ];

    function horizontalRange(points, y) {
        const vertices = points.split(" ").map(point => point.split(",").map(Number));
        const intersections = [];
        vertices.forEach(([x1,y1], index) => {
            const [x2,y2] = vertices[(index+1) % vertices.length];
            if (y1 === y2) {
                if (y === y1) intersections.push(x1,x2);
            } else if (y >= Math.min(y1,y2) && y <= Math.max(y1,y2)) {
                intersections.push(x1+(y-y1)*(x2-x1)/(y2-y1));
            }
        });
        return [Math.min(...intersections),Math.max(...intersections)];
    }

    function renderSVG(chart, changed = [], changedHouses = []) {
        const division = chart.division || "D2";
        return `<svg class="d2-chart" viewBox="-10 -10 620 620" role="img" aria-label="North Indian classical Parashari ${escape(division)} chart, Lagna ${escape(chart.ascendant_sign_name)}">
            <title>${escape(division)} · ${escape(chart.timestamp)} · Lagna ${escape(chart.ascendant_sign_name)}</title>
            <rect x="-10" y="-10" width="620" height="620" fill="white" />
            ${chart.houses.map((house, index) => {
                const [points,x,originalY] = regions[index];
                const upper = [1,11].includes(index), lower = [5,7].includes(index);
                const triangle = [1,2,4,5,7,8,10,11].includes(index);
                const y = lower ? 490 : originalY;
                const fontSize = triangle ? 18 : 22;
                const lineHeight = triangle ? (upper || lower ? 24 : 22) : 28;
                const firstBaseline = upper ? 52 : y+28;
                const occupants = house.occupants.map(abbreviation => chart.positions.find(p => p.abbreviation === abbreviation));
                const rows = [];
                let offset = 0;
                const capacities = upper ? [4,3,2,1] : lower ? [1,2,3,4] : triangle ? [3,3,2,2] : [3,3,3,1];
                for (const capacity of capacities) {
                    if (offset >= occupants.length) break;
                    rows.push(occupants.slice(offset,offset+capacity)); offset += capacity;
                }
                return `<g data-house="${house.house}" data-sign="${house.sign}">
                    <title>House ${house.house} · Sign ${house.sign}</title>
                    <polygon points="${points}" class="${changedHouses.includes(house.house) ? "d2-house-changed" : ""}" fill="${changedHouses.includes(house.house) ? "#fff4dc" : index === 0 ? "#f0f7ff" : "white"}" stroke="${changedHouses.includes(house.house) ? "#b45309" : "#1c304d"}" stroke-width="1.4" />
                    <text x="${x}" y="${y}" class="d2-sign">${house.sign}${index === 0 ? " · Lagna" : ""}</text>
                    ${rows.map((row, line) => {
                        const baseline = firstBaseline + line*lineHeight;
                        const top = horizontalRange(points,baseline-fontSize);
                        const bottom = horizontalRange(points,baseline+5);
                        const left = Math.max(top[0],bottom[0])+4, right = Math.min(top[1],bottom[1])-4;
                        const centre = (left+right)/2, spacing = Math.min(48,(right-left)/row.length);
                        return row.map((p,column) => `<text x="${centre + (column - (row.length-1)/2)*spacing}" y="${baseline}" style="font-size:${fontSize}px" class="d2-planet ${changed.includes(p.abbreviation) ? "d2-changed" : ""}"><title>${escape(p.name)}${p.retrograde ? " · Retrograde" : ""}</title>${p.abbreviation}${p.retrograde ? "ᵣ" : ""}</text>`).join("");
                    }).join("")}
                </g>`;
            }).join("")}</svg>`;
    }

    function renderPositions(chart, changed = []) {
        return `<table class="d2-position-table"><thead><tr><th>Planet</th><th>D1 Sidereal Longitude</th><th>D1 Sign</th><th>D2 Sign</th><th>D2 House</th><th>Motion</th></tr></thead><tbody>${chart.positions.map(p => `<tr class="${changed.includes(p.abbreviation) ? "d2-placement-change" : ""}"><td>${escape(p.name)} (${p.abbreviation})</td><td title="${p.longitude}°">${p.longitude.toFixed(8)}°</td><td>${escape(p.d1_sign_name)} ${p.degrees_in_sign.toFixed(6)}°</td><td>${escape(p.d2_sign_name)} (${p.d2_sign})</td><td>${p.d2_house}</td><td>${p.speed === null ? "—" : p.retrograde ? "Retrograde" : "Direct"}</td></tr>`).join("")}</tbody></table>`;
    }

    class LatestRequest {
        constructor(loader, onResult, onError) {
            this.loader = loader; this.onResult = onResult; this.onError = onError; this.version = 0;
        }
        invalidate() {
            this.version++;
            if (this.controller) this.controller.abort();
        }
        async run(value) {
            this.invalidate();
            const version = this.version;
            const controller = this.controller = new AbortController();
            try {
                const result = await this.loader(value, controller.signal);
                if (version !== this.version) return false;
                this.onResult(result);
                return true;
            } catch (error) {
                if (version === this.version && error.name !== "AbortError") this.onError(error);
                return false;
            }
        }
    }

    class Playback {
        constructor(step, onChange, timers = root) {
            this.step = step; this.onChange = onChange; this.timers = timers;
            this.running = false; this.generation = 0;
        }
        play() {
            if (this.running) return;
            this.running = true;
            const generation = ++this.generation;
            this.onChange(true);
            const tick = async () => {
                if (!this.running || generation !== this.generation) return;
                const more = await this.step();
                if (generation !== this.generation) return;
                if (!more) { this.pause(); return; }
                if (this.running) this.timer = this.timers.setTimeout(tick, 1000);
            };
            this.timer = this.timers.setTimeout(tick, 1000);
        }
        pause() {
            this.running = false; this.generation++;
            this.timers.clearTimeout(this.timer); this.onChange(false);
        }
    }

    function horaTarget(horas, current, direction, start, end) {
        const candidates = horas.map(h => h.start).filter(iso => {
            const ms = Date.parse(iso);
            return ms >= start && ms <= end && (direction > 0 ? ms > current : ms < current);
        });
        return direction > 0 ? candidates[0] : candidates[candidates.length - 1];
    }

    function istInputToISO(value) {
        // Resolve the IANA zone at the chosen date, including historical offsets.
        const components = value.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?$/);
        if (!components) throw new Error("Enter a valid date and time.");
        const wall = new Date(value + (components[6] ? "Z" : ":00Z")).getTime();
        let instant = wall;
        for (let i = 0; i < 3; i++) {
            const parts = new Intl.DateTimeFormat("en-GB", {timeZone:"Asia/Kolkata",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit",hourCycle:"h23"}).formatToParts(new Date(instant));
            const values = Object.fromEntries(parts.map(p => [p.type,p.value]));
            const local = Date.parse(`${values.year.padStart(4,"0")}-${values.month}-${values.day}T${values.hour}:${values.minute}:${values.second}Z`);
            const correction = wall - local;
            if (correction === 0) return new Date(instant).toISOString();
            instant += correction;
        }
        throw new Error("This local time does not exist in Asia/Kolkata. Choose another instant.");
    }

    function createFeature({inputPanel, quickPreset}) {
        const $ = id => document.getElementById(id);
        const panel = inputPanel.cloneNode(true);
        panel.querySelectorAll("[id], [for]").forEach(element => {
            if (element.id) element.id = "d2_" + element.id;
            if (element.htmlFor) element.htmlFor = "d2_" + element.htmlFor;
        });
        panel.id = "d2InputPanel";
        panel.querySelectorAll("[data-preset]").forEach(element => {
            element.dataset.subSubPreset = element.dataset.preset;
            delete element.dataset.preset;
        });
        $("d2InputHost").appendChild(panel);
        const controls = {date: $("d2_dateInput"), location: $("d2_locationSelect"),
            from: $("d2_fromTimeInput"), to: $("d2_toTimeInput"), panel, error: showError};
        const generate = $("d2_generateBtn");
        generate.querySelector(".btn-text").textContent = "Generate D2 Charts";
        let data = null, params = null, target = null, displayed = null, debounce = null;
        let mode = "batch", start = 0, end = 0, dirty = false;
        const cache = new Map();
        const format = iso => new Intl.DateTimeFormat("en-GB", {
            timeZone: "Asia/Kolkata", year: "numeric", month: "short", day: "2-digit",
            hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23"
        }).format(new Date(iso));
        // Retain the complete ISO value for exact microsecond Hora starts.
        const localInput = iso => {
            const parts = new Intl.DateTimeFormat("sv-SE", {timeZone: "Asia/Kolkata",
                year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit",hourCycle:"h23"}).format(new Date(iso));
            return parts.replace(/^(\d{1,3})-/, (_,year) => year.padStart(4,"0") + "-").replace(" ", "T");
        };
        function showError(message) {
            $("d2_errorBanner").textContent = message;
            $("d2_errorBanner").style.display = message ? "block" : "none";
        }
        async function post(endpoint, payload, signal) {
            const response = await fetch(endpoint, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload), signal});
            const result = await response.json();
            if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Please check the date, location and time inputs.");
            return result;
        }
        function remember(iso, result) {
            if (cache.size >= 400) cache.delete(cache.keys().next().value);
            cache.set(iso, result);
        }
        function showInstant(result) {
            const chart = result.chart;
            const changed = displayed && $("d2Highlight").checked ? chart.positions.filter(p => {
                const before = displayed.positions.find(old => old.abbreviation === p.abbreviation);
                return before && (before.d2_sign !== p.d2_sign || before.d2_house !== p.d2_house);
            }).map(p => p.abbreviation) : [];
            changed.push(...transitionUI.selected(chart.timestamp));
            displayed = chart;
            $("d2Instant").textContent = format(chart.timestamp) + " IST";
            $("d2Instant").title = chart.timestamp;
            $("d2SimMeta").textContent = `${result.active_hora ? result.active_hora.ruler + " Hora" : "Between Hora boundaries"} · D2 Lagna: ${chart.ascendant_sign_name} · ${data.location.name}`;
            $("d2LargeChart").innerHTML = renderSVG(chart, changed);
            $("d2Positions").innerHTML = renderPositions(chart, changed);
            $("d2Status").textContent = "Calculated";
            $("d2LargeChart").setAttribute("aria-busy", "false");
            $("d2Target").textContent = "";
            showError("");
        }
        const requests = new LatestRequest(async (iso, signal) => {
            if (cache.has(iso)) return cache.get(iso);
            const result = await post("/api/d2/chart-at-time", {...params, timestamp:iso}, signal);
            remember(iso, result);
            return result;
        }, showInstant, error => {
            playback.pause(); showError(error.message);
            $("d2Status").textContent = "Calculation failed";
            $("d2LargeChart").setAttribute("aria-busy", "false");
        });
        const playback = new Playback(async () => {
            if (!data || dirty || Date.parse(target) >= end) return false;
            const next = Math.min(end, Date.parse(target) + 60000 * Number($("d2Speed").value));
            const success = await selectInstant(new Date(next).toISOString(), false, false);
            return success && next < end;
        }, running => {
            $("d2Play").disabled = running || !data || dirty;
            $("d2Pause").disabled = !running;
        });
        const transitionUI = root.D2Transitions.createFeature({
            getContext:() => ({data,params,target,dirty}),
            ensureCharts:async () => {if (!data || dirty) await generateCharts(); return !!data && !dirty;},
            post,LatestRequest,renderSVG,renderPositions,format,showError,
            jump:event => {setMode("simulation");return selectInstant(event.timestamp_ist);},
        });
        function syncNavigation() {
            transitionUI.sync(target);
            $("d2PreviousHora").disabled = !horaTarget(data.horas, Date.parse(target), -1, start, end);
            $("d2NextHora").disabled = !horaTarget(data.horas, Date.parse(target), 1, start, end);
            $("d2PreviousMinute").disabled = Date.parse(target) <= start;
            $("d2NextMinute").disabled = Date.parse(target) >= end;
        }
        function selectInstant(iso, delayed = false, manual = true) {
            if (!data || dirty) return Promise.resolve(false);
            if (manual) playback.pause();
            clearTimeout(debounce);
            requests.invalidate(); // Immediately supersede pending work, even during debounce.
            const ms = Math.max(start, Math.min(end, Date.parse(iso)));
            target = ms === Date.parse(iso) ? iso : new Date(ms).toISOString();
            $("d2Slider").value = String(ms - start);
            $("d2TypedTime").value = localInput(target);
            $("d2Slider").setAttribute("aria-valuetext", format(target) + " IST");
            $("d2Target").textContent = "Requested: " + format(target) + " IST";
            $("d2Status").textContent = "Calculating…";
            $("d2LargeChart").setAttribute("aria-busy", "true");
            syncNavigation();
            if (delayed) {
                debounce = setTimeout(() => requests.run(target), 120);
                return Promise.resolve(false);
            }
            return requests.run(target);
        }
        function setMode(value) {
            mode = value;
            playback.pause();
            $("d2Batch").hidden = mode !== "batch";
            $("d2Simulation").hidden = mode !== "simulation";
            for (const [id,active] of [["d2BatchMode",mode === "batch"],["d2SimMode",mode === "simulation"]]) {
                $(id).classList.toggle("active",active); $(id).setAttribute("aria-pressed",String(active));
            }
        }
        function expand(item) {
            $("d2DialogTitle").textContent = item.hora.ruler + " Hora · D2";
            $("d2DialogTime").textContent = `${format(item.hora.start)} – ${format(item.hora.end)} IST. Calculated at ${item.chart.timestamp}`;
            $("d2DialogChart").innerHTML = renderSVG(item.chart);
            $("d2DialogPositions").innerHTML = renderPositions(item.chart);
            $("d2Dialog").showModal();
        }
        async function generateCharts() {
            if (generate.disabled) return;
            transitionUI.reset();
            playback.pause(); clearTimeout(debounce); requests.invalidate();
            if (![controls.date,controls.location,controls.from,controls.to].every(input => input.value && input.checkValidity())) {
                showError("Please select a valid date, location and FROM/TO time."); return;
            }
            const query = {date_str:controls.date.value, location_id:controls.location.value, from_time:controls.from.value, to_time:controls.to.value};
            generate.disabled = true;
            panel.querySelectorAll("input, select, button").forEach(input => {input.disabled = true;});
            generate.querySelector(".btn-text").textContent = "Calculating D2 Charts…";
            showError("");
            try {
                const result = await post("/api/d2/hora-charts", query);
                data = result; params = query; cache.clear(); displayed = null; dirty = false;
                start = Date.parse(data.start); end = Date.parse(data.end); target = data.start;
                $("d2Grid").innerHTML = data.charts.map((item,index) => `<article class="card d2-chart-card"><button type="button" class="d2-chart-expand" data-d2-index="${index}" aria-label="Expand ${escape(item.hora.ruler)} Hora chart at ${escape(format(item.hora.start))}"><div class="d2-card-heading"><h3>${escape(item.hora.ruler)} Hora</h3><span>${item.hora.is_daytime ? "Daytime" : "Nighttime"}</span></div><p>${escape(format(item.hora.start))} – ${escape(format(item.hora.end))} IST</p>${renderSVG(item.chart)}<p title="${escape(item.chart.timestamp)}">D2 calculated at ${escape(format(item.chart.timestamp))} IST</p><span class="d2-expand-hint">Expand chart &amp; planetary positions ↗</span></button><details class="d2-hora-changes"><summary>Changes During This Hora</summary><div data-hora-changes="${escape(item.hora.start)}"><p class="d2-note">Use Find Exact D2 Changes to scan the selected interval.</p></div></details></article>`).join("");
                $("d2Grid").querySelectorAll("[data-d2-index]").forEach(card => card.addEventListener("click", () => expand(data.charts[Number(card.dataset.d2Index)])));
                data.charts.forEach(item => remember(item.chart.timestamp,{chart:item.chart,active_hora:item.hora}));
                remember(data.start,{chart:data.initial_chart,active_hora:data.active_hora});
                $("d2Slider").max = String(end - start); $("d2Slider").value = "0";
                $("d2TypedTime").min = localInput(data.start); $("d2TypedTime").max = localInput(data.end);
                $("d2RangeStart").textContent = format(data.start); $("d2RangeEnd").textContent = format(data.end);
                $("d2Markers").innerHTML = data.horas.filter(h => Date.parse(h.start) >= start && Date.parse(h.start) <= end).map((h,index) => `<button type="button" class="d2-marker" data-marker="${index}" data-instant="${escape(h.start)}" style="left:${(Date.parse(h.start)-start)/(end-start)*100}%" title="${escape(h.ruler)} Hora: ${escape(format(h.start))} – ${escape(format(h.end))} IST" aria-label="Jump to ${escape(h.ruler)} Hora at ${escape(format(h.start))}"></button>`).join("");
                $("d2Markers").querySelectorAll("button").forEach(button => button.addEventListener("click", () => selectInstant(button.dataset.instant)));
                $("d2QuerySummary").textContent = `${data.charts.length} Hora-start charts · ${data.location.name} (${data.location.latitude}° N, ${data.location.longitude}° E) · ${format(data.start)} – ${format(data.end)} IST`;
                $("d2Results").hidden = false; $("d2Empty").hidden = true;
                $("d2Simulation").querySelectorAll("input,select,button").forEach(input => {input.disabled = false;});
                setMode(mode);
                await selectInstant(data.start);
            } catch (error) {showError(error.message);}
            finally {
                panel.querySelectorAll("input, select, button").forEach(input => {input.disabled = false;});
                generate.querySelector(".btn-text").textContent = "Generate D2 Charts";
            }
        }
        function invalidateQuery() {
            transitionUI.reset();
            if (!data) return;
            dirty = true; playback.pause(); requests.invalidate(); clearTimeout(debounce);
            $("d2Results").hidden = true; $("d2Empty").hidden = false;
            $("d2Empty").textContent = "Parameters changed. Generate D2 Charts to use the new date, location and range.";
        }
        generate.addEventListener("click", generateCharts);
        [controls.date,controls.location,controls.from,controls.to].forEach(input => input.addEventListener("input",invalidateQuery));
        $("d2_btnToday").addEventListener("click", () => {
            controls.date.value = new Intl.DateTimeFormat("en-CA",{timeZone:"Asia/Kolkata"}).format(new Date()); invalidateQuery();
        });
        panel.querySelectorAll("[data-sub-sub-preset]").forEach(button => button.addEventListener("click", async () => {
            invalidateQuery(); await quickPreset(button.dataset.subSubPreset, controls);
        }));
        $("d2BatchMode").addEventListener("click", () => setMode("batch"));
        $("d2SimMode").addEventListener("click", () => setMode("simulation"));
        $("d2Slider").addEventListener("input", () => selectInstant(new Date(start + Number($("d2Slider").value)).toISOString(),true));
        $("d2Slider").addEventListener("change", () => selectInstant(target));
        $("d2Precision").addEventListener("change", () => {$("d2Slider").step = $("d2Precision").value;});
        $("d2TypedTime").addEventListener("change", () => {
            const input = $("d2TypedTime");
            if (!input.value || !input.checkValidity()) {showError("Enter a date and time within the selected range."); return;}
            try {selectInstant(istInputToISO(input.value));} catch (error) {showError(error.message);}
        });
        $("d2Play").addEventListener("click", () => {
            clearTimeout(debounce);
            // Complete the selected instant before beginning serialized playback.
            const pending = selectInstant(target);
            const generation = playback.generation;
            pending.then(success => {if (success && playback.generation === generation) playback.play();});
        });
        $("d2Pause").addEventListener("click", () => playback.pause());
        $("d2Reset").addEventListener("click", () => selectInstant(data.start));
        for (const [id,delta] of [["d2PreviousMinute",-60000],["d2NextMinute",60000]]) {
            $(id).addEventListener("click", () => selectInstant(new Date(Date.parse(target)+delta).toISOString()));
        }
        for (const [id,direction] of [["d2PreviousHora",-1],["d2NextHora",1]]) {
            $(id).addEventListener("click", () => {
                const iso = horaTarget(data.horas,Date.parse(target),direction,start,end);
                if (iso) selectInstant(iso);
            });
        }
        $("d2DialogClose").addEventListener("click", () => $("d2Dialog").close());
        document.addEventListener("visibilitychange", () => {if (document.hidden) playback.pause();});
        return {pause:() => playback.pause(), setDate: date => {controls.date.value = date;}, setLocations: locations => {
            controls.location.innerHTML = locations.map(loc => `<option value="${escape(loc.id)}">${escape(loc.name)} (${loc.latitude.toFixed(2)}° N, ${loc.longitude.toFixed(2)}° E)</option>`).join("");
        }};
    }
    const api = {renderSVG, renderPositions, LatestRequest, Playback, horaTarget, istInputToISO, createFeature, regions};
    if (typeof module !== "undefined" && module.exports) module.exports = api;
    else root.D2 = api;
})(typeof window !== "undefined" ? window : globalThis);
