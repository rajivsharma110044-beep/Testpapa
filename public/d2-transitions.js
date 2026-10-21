/* One event collection feeds the timeline, Hora cards and simulation markers. */
(function(root) {
    "use strict";
    const escape = value => String(value).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
    const eventTime = event => event.timestamp_ist;
    function instantMicros(iso) {
        const fraction = String(iso).match(/\.(\d+)/);
        return BigInt(Date.parse(iso))*1000n + BigInt(fraction ? fraction[1].slice(3,6).padEnd(3,"0") : "0");
    }
    function changeTarget(events,current,direction) {
        const instant = instantMicros(current);
        const candidates = events.filter(event => direction > 0 ? instantMicros(eventTime(event)) > instant : instantMicros(eventTime(event)) < instant);
        return direction > 0 ? candidates[0] : candidates[candidates.length-1];
    }
    function markerPosition(event,start,end) {
        return Math.max(0,Math.min(100,(Date.parse(eventTime(event))-Date.parse(start))/(Date.parse(end)-Date.parse(start))*100));
    }
    function eventsForHora(events,horaStart) {
        return events.filter(event => event.card_hora_start === horaStart);
    }
    function eventDescription(event) {
        return `${event.object === "Ascendant" ? "D2 Ascendant" : event.object + " D2"}: ${event.old_d2_sign_name} → ${event.new_d2_sign_name}`;
    }
    function createFeature({getContext,ensureCharts,post,LatestRequest,renderSVG,renderPositions,format,jump,showError}) {
        const $ = id => document.getElementById(id);
        let events = null, result = null, busy = false, detailedEvent = null;
        const find = $("d2FindChanges");
        function openDetail(event) {
            detailedEvent = event;
            $("d2TransitionDialogTitle").textContent = eventDescription(event);
            $("d2TransitionDetails").innerHTML = `<p class="d2-note" title="${escape(event.timestamp_ist)}">${escape(event.formatted_ist)} · Active ${escape(event.hora_ruler)} Hora</p><p>${escape(event.impact)}</p><p class="d2-note">D1 sidereal longitude: ${event.longitude.toFixed(8)}° · D2 house ${event.old_d2_house} → ${event.new_d2_house} · Numerical bracket: ${event.bracket_width_seconds.toFixed(6)} seconds</p>${event.nearby_event_ids.length ? '<p class="d2-note">Other detected events are close to this event. The charts show all actual changes across the requested ±1 second comparison.</p>' : ""}`;
            $("d2BeforeTime").textContent = format(event.before_chart.timestamp) + " IST · −1 second";
            $("d2AfterTime").textContent = format(event.after_chart.timestamp) + " IST · +1 second";
            $("d2BeforeTime").title = event.before_chart.timestamp;
            $("d2AfterTime").title = event.after_chart.timestamp;
            const beforeHouses = event.before_chart.positions.filter(p=>event.changed_placements.includes(p.abbreviation)).map(p=>p.d2_house);
            const afterHouses = event.after_chart.positions.filter(p=>event.changed_placements.includes(p.abbreviation)).map(p=>p.d2_house);
            $("d2BeforeChart").innerHTML = renderSVG(event.before_chart,event.changed_placements,beforeHouses);
            $("d2AfterChart").innerHTML = renderSVG(event.after_chart,event.changed_placements,afterHouses);
            $("d2TransitionDialog").showModal();
        }
        function bindEvents(container) {
            container.querySelectorAll("[data-d2-event]").forEach(button => button.addEventListener("click",() => {
                openDetail(events.find(event=>event.id===button.dataset.d2Event));
            }));
        }
        function renderTable() {
            if (!events) return;
            const selected = $("d2TransitionFilter").value;
            const filtered = events.filter(event=>selected === "all" || event.event_type === selected);
            const summary = result.summary;
            $("d2TransitionSummary").textContent = `${summary.total} transitions · ${summary.ascendant} Ascendant · ${summary.planetary} planetary D2 sign changes${summary.first ? " · First: " + format(summary.first) + " IST · Last: " + format(summary.last) + " IST" : ""}`;
            $("d2TransitionPrecision").textContent = result.precision_note;
            $("d2TransitionTable").innerHTML = filtered.length ? `<table class="d2-position-table d2-transition-table"><thead><tr><th>Time (IST)</th><th>Planet / Ascendant</th><th>Previous D2</th><th>New D2</th><th>Change Type</th><th>Active Hora</th></tr></thead><tbody>${filtered.map(event=>`<tr data-event-row="${event.id}" tabindex="0" role="button" aria-label="Compare charts: ${escape(event.formatted_ist)} ${escape(eventDescription(event))}"><td><button type="button" data-d2-event="${event.id}" title="${escape(event.timestamp_ist)}">${escape(event.formatted_ist)}</button></td><td>${escape(event.object)}</td><td>${escape(event.old_d2_sign_name)}</td><td>${escape(event.new_d2_sign_name)}</td><td>${event.event_type === "ascendant_change" ? "Ascendant change" : "Planet D2 sign change"}</td><td>${escape(event.hora_ruler)}</td></tr>`).join("")}</tbody></table>` : `<p class="d2-no-changes">${events.length ? "No transitions match this filter." : "No D2 placement changes detected during this interval."}</p>`;
            bindEvents($("d2TransitionTable"));
            $("d2TransitionTable").querySelectorAll("[data-event-row]").forEach(row=>{
                const open = () => openDetail(events.find(event=>event.id===row.dataset.eventRow));
                row.addEventListener("click",event=>{if (!event.target.closest("button")) open();});
                row.addEventListener("keydown",event=>{if (event.target === row && ["Enter"," "].includes(event.key)) {event.preventDefault();open();}});
            });
        }
        function renderCards() {
            document.querySelectorAll("[data-hora-changes]").forEach(container=>{
                const matching = eventsForHora(events,container.dataset.horaChanges);
                container.innerHTML = matching.length ? `<ul>${matching.map(event=>`<li><button type="button" data-d2-event="${event.id}">${escape(event.formatted_ist)} — ${escape(eventDescription(event))}</button></li>`).join("")}</ul>` : '<p class="d2-note">No D2 placement changes detected during this interval.</p>';
                bindEvents(container);
            });
        }
        function renderMarkers() {
            const context = getContext();
            $("d2TransitionMarkers").innerHTML = events.map(event=>`<button type="button" class="d2-transition-marker ${event.event_type === "ascendant_change" ? "d2-asc-marker" : "d2-planet-marker"}" data-transition-marker="${event.id}" style="left:${markerPosition(event,context.data.start,context.data.end)}%" title="${escape(event.formatted_ist)} · ${escape(eventDescription(event))} · ${event.event_type === "ascendant_change" ? "Ascendant change" : "Planetary D2 sign change"}" aria-label="Simulate ${escape(eventDescription(event))} at ${escape(event.formatted_ist)}">${event.event_type === "ascendant_change" ? "◆" : "●"}</button>`).join("");
            $("d2TransitionMarkers").querySelectorAll("[data-transition-marker]").forEach(button=>button.addEventListener("click",()=>jump(events.find(event=>event.id===button.dataset.transitionMarker))));
            $("d2TransitionMarkerLegend").hidden = !events.length;
        }
        function sync(iso) {
            $("d2PreviousChange").disabled = !events || !changeTarget(events,iso,-1);
            $("d2NextChange").disabled = !events || !changeTarget(events,iso,1);
        }
        function selected(iso) {
            const matching = events ? events.filter(event=>instantMicros(eventTime(event)) === instantMicros(iso)) : [];
            $("d2SelectedTransition").hidden = !matching.length;
            $("d2SelectedTransition").textContent = matching.map(event=>`${event.formatted_ist} · ${eventDescription(event)} · ${event.impact}`).join(" | ");
            return [...new Set(matching.flatMap(event=>event.changed_placements))];
        }
        const requests = new LatestRequest((params,signal)=>post("/api/d2/transitions",params,signal),data=>{
            result = data; events = data.events;
            $("d2TransitionTimeline").hidden = false;
            renderTable(); renderCards(); renderMarkers(); sync(getContext().target);
            $("d2TransitionStatus").textContent = `${events.length} transitions found`;
        },error=>{
            $("d2TransitionStatus").textContent = "Search failed: " + error.message;
            showError(error.message);
        });
        async function findChanges() {
            if (busy) return;
            busy = true; find.disabled = true;
            $("d2TransitionStatus").textContent = "Scanning the complete interval…";
            try {
                if (!await ensureCharts()) {$("d2TransitionStatus").textContent = "Select valid parameters and generate charts first.";return;}
                $("d2TransitionStatus").textContent = "Scanning the complete interval…";
                await requests.run({...getContext().params});
            } finally {busy=false;find.disabled=false;}
        }
        function reset() {
            requests.invalidate(); events = null; result = null;
            $("d2TransitionTimeline").hidden = true;
            $("d2TransitionMarkers").innerHTML = "";
            $("d2TransitionMarkerLegend").hidden = true;
            $("d2SelectedTransition").hidden = true;
            $("d2PreviousChange").disabled = true; $("d2NextChange").disabled = true;
            if ($("d2TransitionDialog").open) $("d2TransitionDialog").close();
            $("d2TransitionStatus").textContent = "";
        }
        find.addEventListener("click",findChanges);
        $("d2TransitionFilter").addEventListener("change",renderTable);
        $("d2TransitionDialogClose").addEventListener("click",()=>$("d2TransitionDialog").close());
        $("d2TransitionSimulate").addEventListener("click",()=>{$("d2TransitionDialog").close();jump(detailedEvent);});
        for (const [id,direction] of [["d2PreviousChange",-1],["d2NextChange",1]]) {
            $(id).addEventListener("click",()=>{const event=changeTarget(events||[],getContext().target,direction);if(event)jump(event);});
        }
        return {reset,sync,selected};
    }
    const api = {createFeature,changeTarget,markerPosition,eventsForHora,instantMicros,eventDescription};
    if (typeof module !== "undefined" && module.exports) module.exports=api;
    else root.D2Transitions=api;
})(typeof window !== "undefined" ? window : globalThis);
