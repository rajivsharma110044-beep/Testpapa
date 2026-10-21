/* Run with node --test tests/test_d2_frontend.cjs. No external packages. */
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {LatestRequest,Playback,horaTarget,renderSVG,renderPositions,regions,istInputToISO} = require('../d2.js');

test('rapid slider requests never display a stale response, including before debounce', async () => {
    const pending = {}, shown = [], errors = [];
    const request = new LatestRequest((key,signal) => new Promise((resolve,reject) => {pending[key]={resolve,reject,signal};}), result => shown.push(result), error => errors.push(error));
    const old = request.run('08:00');
    request.invalidate(); // user moved, newer request has not yet been sent
    pending['08:00'].resolve('old');
    await old;
    assert.deepEqual(shown,[]);
    const middle = request.run('09:00'), latest = request.run('10:00');
    assert.equal(pending['09:00'].signal.aborted,true);
    pending['10:00'].resolve('new'); await latest;
    pending['09:00'].resolve('middle'); await middle;
    assert.deepEqual(shown,['new']); assert.deepEqual(errors,[]);
});

test('cancellation and old errors cannot overwrite the current result',async () => {
    const pending = {}, errors = [];
    const request = new LatestRequest(key => new Promise((resolve,reject) => {pending[key]={resolve,reject};}), () => {}, error => errors.push(error.message));
    const old = request.run('a'), fresh = request.run('b');
    pending.a.reject(new Error('stale')); await old;
    pending.b.reject(new Error('current')); await fresh;
    assert.deepEqual(errors,['current']);
});

test('playback serializes calculation, supports pause and stops at the end',async () => {
    let timer, resolveStep, calls = 0;
    const timers = {setTimeout:callback => {timer=callback;return callback;},clearTimeout:() => {timer=null;}};
    const states = [];
    const playback = new Playback(() => {calls++;return new Promise(resolve => {resolveStep=resolve;});},state => states.push(state),timers);
    playback.play(); playback.play();
    const tick = timer; timer=null;
    const work = tick(); assert.equal(calls,1); assert.equal(timer,null);
    playback.pause(); resolveStep(true); await work;
    assert.equal(timer,null); assert.equal(playback.running,false);
    playback.play(); const last=timer(); resolveStep(false); await last;
    assert.equal(playback.running,false); assert.deepEqual(states,[true,false,true,false]);
});

test('previous/next Hora preserves exact starts, omits starts outside selected range',() => {
    const horas = ['07:22:05.758584','08:18:48.327991','09:15:30.897398'].map(time=>({start:`2026-10-21T${time}+05:30`}));
    const start=Date.parse('2026-10-21T08:00:00+05:30'),end=start+7200000;
    assert.equal(horaTarget(horas,start,1,start,end),horas[1].start);
    assert.equal(horaTarget(horas,Date.parse(horas[2].start),-1,start,end),horas[1].start);
    assert.equal(horaTarget(horas,start,-1,start,end),undefined);
    assert.equal(horaTarget(horas,Date.parse(horas[2].start),1,start,end),undefined);
});

test('North Indian renderer keeps twelve fixed regions and crowded placements visible',() => {
    const positions = ['Asc','Su','Mo','Ma','Me','Ju','Ve','Sa','Ra','Ke'].map((abbreviation,index)=>({abbreviation,name:abbreviation,retrograde:false,longitude:index,d1_sign_name:'Aries',degrees_in_sign:index,d2_sign_name:'Leo',d2_sign:5,d2_house:1,speed:1}));
    const chart = {timestamp:'2026-10-21T08:00:00+05:30',ascendant_sign_name:'Leo',positions,houses:Array.from({length:12},(_,index)=>({house:index+1,sign:(index+4)%12+1,occupants:index===0?positions.map(p=>p.abbreviation):[]}))};
    const svg=renderSVG(chart,['Asc']);
    assert.equal((svg.match(/data-house=/g)||[]).length,12);
    assert.equal((svg.match(/class="d2-planet/g)||[]).length,10);
    assert.ok(svg.includes('5 · Lagna')); assert.ok(svg.includes('d2-changed'));
    assert.equal(regions[0][0],'300,0 450,150 300,300 150,150');
    assert.equal(regions[1][1],150); assert.equal(regions[11][1],450);
    assert.equal((renderPositions(chart).match(/<td(?:\s|>)/g)||[]).length,60);
});

test('typed IST time converts independently of browser timezone, including historical dates',() => {
    assert.equal(istInputToISO('2026-10-22T00:00:01'),'2026-10-21T18:30:01.000Z');
    assert.equal(istInputToISO('2026-10-21T08:00'),'2026-10-21T02:30:00.000Z');
    assert.equal(istInputToISO('1850-01-01T08:00:00'),'1850-01-01T02:06:32.000Z');
});
