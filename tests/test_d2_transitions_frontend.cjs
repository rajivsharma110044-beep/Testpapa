const {test} = require('node:test');
const assert = require('node:assert/strict');
const {changeTarget,markerPosition,eventsForHora,instantMicros,eventDescription} = require('../d2-transitions.js');
const start='2026-10-21T23:00:00+05:30',end='2026-10-22T02:00:00+05:30';
const events=[
    {id:'a',timestamp_ist:start,card_hora_start:'hora-a',object:'Ascendant',old_d2_sign_name:'Leo',new_d2_sign_name:'Cancer'},
    {id:'b',timestamp_ist:'2026-10-22T00:30:00.123456+05:30',card_hora_start:'hora-b'},
    {id:'c',timestamp_ist:'2026-10-22T00:30:00.123789+05:30',card_hora_start:'hora-b'},
    {id:'d',timestamp_ist:end,card_hora_start:'hora-c'},
];

test('marker percentages use actual timestamps across midnight and include endpoints',()=>{
    assert.equal(markerPosition(events[0],start,end),0);
    assert.equal(markerPosition(events[3],start,end),100);
    assert.ok(Math.abs(markerPosition(events[1],start,end)-50)<.002);
});
test('Previous/Next D2 Change preserves exact submillisecond instants',()=>{
    assert.equal(changeTarget(events,start,-1),undefined);
    assert.equal(changeTarget(events,start,1),events[1]);
    assert.equal(changeTarget(events,events[1].timestamp_ist,1),events[2]);
    assert.equal(changeTarget(events,events[2].timestamp_ist,-1),events[1]);
    assert.equal(changeTarget(events,end,1),undefined);
    assert.equal(instantMicros(events[2].timestamp_ist)-instantMicros(events[1].timestamp_ist),333n);
    assert.equal(instantMicros('2026-10-21T17:30:00Z'),instantMicros(start));
});
test('Hora grouping uses the single backend ownership field, including TO',()=>{
    assert.deepEqual(eventsForHora(events,'hora-b').map(e=>e.id),['b','c']);
    assert.deepEqual(eventsForHora(events,'hora-c').map(e=>e.id),['d']);
    assert.deepEqual(eventsForHora(events,'unrelated'),[]);
});
test('Ascendant cause remains explicit rather than inventing individual planet sign changes',()=>{
    assert.equal(eventDescription(events[0]),'D2 Ascendant: Leo → Cancer');
    assert.equal(eventDescription({...events[0],object:'Mercury'}),'Mercury D2: Leo → Cancer');
});
