const {test} = require('node:test');
const assert = require('node:assert/strict');
const {renderSVG,regions} = require('../d2.js');
const {istTimestamp,renderPositions} = require('../d1-d9.js');
test('exact seconds and historic dates use standard IST independent of host timezone', () => {
    assert.equal(istTimestamp('1850-01-01','00:00:01'),'1850-01-01T00:00:01+05:30');
    assert.equal(Date.parse(istTimestamp('2000-01-01','17:30:00')),Date.UTC(2000,0,1,12));
    assert.equal(istTimestamp('2100-12-31','23:59'),'2100-12-31T23:59:00+05:30');
    assert.throws(()=>istTimestamp('','08:00'));
});
test('generic renderer supports every house, all objects, D1/D9 labels and sign numbers', () => {
    const positions = ['Asc','Su','Mo','Ma','Me','Ju','Ve','Sa','Ra','Ke'].map((abbreviation,index)=>({
        abbreviation,name:abbreviation,retrograde:index===0?null:true,longitude:index,
        d1_sign_name:'Aries',d1_sign:1,degrees_in_sign:index,d1_house:1,
        d9_sign_name:'Libra',d9_sign:7,d9_house:1}));
    for (const division of ['D1','D9']) for (let crowded=1;crowded<=12;crowded++) {
        const chart={division,positions,timestamp:'2026-10-27T08:00:17+05:30',ascendant_sign_name:'Libra',
            houses:Array.from({length:12},(_,i)=>({house:i+1,sign:(6+i)%12+1,occupants:i+1===crowded?positions.map(p=>p.abbreviation):[]}))};
        const svg=renderSVG(chart);
        assert.equal((svg.match(/data-house=/g)||[]).length,12);
        assert.equal((svg.match(/class="d2-planet /g)||[]).length,10);
        assert.ok(svg.includes(`${division} ·`));
        assert.ok(svg.includes('7 · Lagna'));
        assert.equal(regions.length,12);
    }
    const table=renderPositions(positions);
    assert.equal((table.match(/<tr>/g)||[]).length,11);
    assert.ok(table.includes('<td>—</td>'));
});
