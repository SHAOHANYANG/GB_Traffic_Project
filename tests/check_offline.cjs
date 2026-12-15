// Data integration check for the approved frozen release, not a browser visual test.
const fs = require('node:fs');
const path = require('node:path');
const zlib = require('node:zlib');
const assert = require('node:assert/strict');
const {selectRows,summarizeRows,severityDisplay,rankHotspots,supplementRows,authorityLabel,matchingAuthorities,gridMonthlyCounts} = require('../src/dashboard_offline.js');
const filename = process.argv[2] || path.join(__dirname,'../dashboard/GB_STATS19_Dashboard.html');
const html = fs.readFileSync(filename,'utf8');
const embedded = html.match(/<script id="payload" type="application\/octet-stream">([A-Za-z0-9+/=]+)<\/script>/);
assert.ok(embedded,'Embedded snapshot was not found');
const data = JSON.parse(zlib.gunzipSync(Buffer.from(embedded[1],'base64')).toString('utf8'));
assert.equal(data.sha,'7b80a3a8d9df7b54633a4019e73c8512ca052b166ca2afac0fff4d1448565edc',
    'This integration fixture covers the approved frozen collision release');
assert.equal(data.collisions.length,202452);
assert.equal(authorityLabel('E06000001',data.authority_names),'Hartlepool (E06000001)');
assert.deepEqual(matchingAuthorities(data.authorities,data.authority_names,'HARTLEPOOL'),['E06000001']);
assert.deepEqual(matchingAuthorities(data.authorities,data.authority_names,'stockton on tees'),['E06000004']);
assert.deepEqual(matchingAuthorities(data.authorities,data.authority_names,'E09000033'),['E09000033']);
assert.deepEqual(matchingAuthorities(data.authorities,data.authority_names,'no such place exists'),[]);
assert.equal(data.authority_names.E08000038,'Barnsley');
assert.equal(data.authority_names.E08000039,'Sheffield');
assert.ok(data.authority_notes.E08000038.includes('2025'));
assert.ok(data.authorities.every(code=>data.authority_names[code]),'Every recent authority needs a readable name');
const national = selectRows(data,'2024-01-01','2025-12-31','Great Britain');
assert.equal(national.filter(row=>row[2]!==null).length,202450);
assert.equal(rankHotspots(national)[0].collisions,303);
assert.match(html,/id="severity-note"/);
const counts = summarizeRows(selectRows(data,'2024-01-01','2025-12-31','E08000012'),1);
const view = severityDisplay(counts,1,data.authority_names);
assert.deepEqual(view.columns.map(key=>view.rows[0][key]),['Liverpool',1694,376,'22.2%','20.3%–24.2%']);
assert.equal(counts[0].severity_known,1694);
assert.ok(counts[0].ci_low < counts[0].ci_high);
const local = selectRows(data,'2025-01-01','2025-03-31','E09000033');
assert.equal(local.length,235);
assert.equal(summarizeRows(local,8).reduce((sum,row)=>sum+row.collisions,0),235);
assert.equal(supplementRows(data,'casualties','2024-01-01','2025-12-31','Great Britain')
    .reduce((sum,row)=>sum+row.records,0),256155);
assert.equal(supplementRows(data,'vehicles','2024-01-01','2025-12-31','Great Britain')
    .reduce((sum,row)=>sum+row.records,0),367462);
assert.equal(selectRows(data,'2025-12-31','2025-12-31','NONEXISTENT').length,0);
assert.ok(data.changes.every(row=>row.coverage_status));
assert.ok(data.history.some(row=>row.scope.startsWith('legacy:')));
assert.equal(data.projection.length,10);
const cell = data.projection[0];
const history = gridMonthlyCounts(data.collisions,cell,data.start,data.end);
assert.equal(history.length,24);
assert.equal(history.reduce((sum,[,count])=>sum+count,0),
    national.filter(row=>row[2]===cell.grid_lat && row[3]===cell.grid_lon).length);
assert.match(html,/id="projection-map"/);
console.log('PASS: embedded data, national/local filters, map counts, conditions, road users, coverage flags and legacy history.');
