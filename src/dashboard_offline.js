/* The standalone dashboard reads only its embedded, frozen release. */
function authorityLabel(code, names) {
    if (code === 'Great Britain') return 'Great Britain — all areas';
    return names[code] ? `${names[code]} (${code})` : code;
}

function placeSearchText(value) {
    return String(value).normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase()
        .replace(/[^\p{L}\p{N}_]+/gu,' ').trim();
}

function matchingAuthorities(codes, names, query='') {
    const terms=placeSearchText(query).split(/\s+/).filter(Boolean);
    return [...new Set(codes)].filter(code=>code!=='Great Britain' &&
        terms.every(term=>placeSearchText(`${names[code] || ''} ${code}`).includes(term)))
        .sort((a,b)=>(names[a] || a).localeCompare(names[b] || b,'en',{sensitivity:'base'}) || a.localeCompare(b));
}

function selectRows(data, start, end, authority) {
    return data.collisions.filter(row => row[0] >= start && row[0] <= end && (authority === 'Great Britain' || row[1] === authority));
}

function summarizeRows(rows, keyIndex) {
    const groups = new Map();
    for (const row of rows) {
        const key = String(row[keyIndex] ?? 'Unknown');
        const item = groups.get(key) || {group: key, collisions: 0, severity_known: 0, severe_or_fatal: 0};
        item.collisions += 1;
        if (row[4] !== null) {
            item.severity_known += 1;
            item.severe_or_fatal += row[4] <= 2 ? 1 : 0;
        }
        groups.set(key, item);
    }
    return [...groups.values()].map(item => {
        const n = item.severity_known;
        const p = n ? item.severe_or_fatal / n : null;
        const z = 1.959963984540054;
        const denominator = n ? 1 + z * z / n : null;
        const centre = n ? (p + z * z / (2 * n)) / denominator : null;
        const half = n ? z * Math.sqrt(p * (1-p) / n + z*z / (4*n*n)) / denominator : null;
        return {...item, ksi_share: p, ci_low: n ? Math.max(0, centre-half) : null, ci_high: n ? Math.min(1, centre+half) : null};
    }).sort((a,b) => b.collisions-a.collisions || a.group.localeCompare(b.group));
}

function conditionDisplay(summary, key) {
    const heading = {8:'Weather', 9:'Lighting', 10:'Road surface'}[key];
    const columns = [heading, 'Valid records', 'Serious or fatal', 'Serious or fatal (%)'];
    const rows = summary.map(item => ({
        [heading]:item.group, 'Valid records':item.severity_known, 'Serious or fatal':item.severe_or_fatal,
        'Serious or fatal (%)':item.ksi_share == null ? '—' : (100 * item.ksi_share).toFixed(1) + '%'
    }));
    return {columns, rows};
}

function severityDisplay(summary, key, names) {
    const heading = {1:'Local authority', 6:'Weekday', 7:'Hour', 11:'Road type'}[key];
    const columns = [heading, 'Total collisions', 'Serious or fatal', 'Serious or fatal (%)', '95% confidence interval'];
    const percent = value => value == null ? '—' : (100 * value).toFixed(1) + '%';
    const counts = new Map();
    if (key === 1) for (const {group} of summary) {
        const name = names[group] || group;
        counts.set(name, (counts.get(name) || 0) + 1);
    }
    const rows = summary.map(item => {
        let label = item.group;
        if (key === 1) {
            label = names[item.group] || item.group;
            if (counts.get(label) > 1) label = authorityLabel(item.group, names);
        } else if (key === 6) {
            label = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'][item.group-1] || 'Unknown';
        } else if (key === 7 && label !== 'Unknown') label = label.padStart(2, '0') + ':00';
        return {[heading]:label, 'Total collisions':item.collisions, 'Serious or fatal':item.severe_or_fatal,
            'Serious or fatal (%)':percent(item.ksi_share),
            '95% confidence interval':item.ci_low == null ? '—' : percent(item.ci_low)+'–'+percent(item.ci_high)};
    });
    return {columns, rows};
}

function adjustedDisplay(rows, names) {
    const change = ratio => (ratio >= 1 ? '+' : '') + ((ratio - 1) * 100).toFixed(1) + '%';
    return rows.map(row => {
        const estimated = row.status === 'estimated';
        const reason = row.status === 'insufficient_counts' ? 'Under 100 collisions in a year' : 'Missing months';
        return {'Area':names[row.region] || row.region, '2024 collisions':row.count_2024, '2025 collisions':row.count_2025,
            'Daily change (%)':estimated ? change(row.rate_ratio) : '—',
            '95% confidence interval':estimated ? change(row.ci_low)+' to '+change(row.ci_high) : reason};
    });
}

function rankHotspots(rows) {
    const cells = new Map();
    for (const row of rows) {
        if (row[2] === null || row[3] === null) continue;
        const key = `${row[2]},${row[3]}`;
        const cell = cells.get(key) || {grid_lat: row[2], grid_lon: row[3], collisions: 0};
        cell.collisions += 1;
        cells.set(key, cell);
    }
    return [...cells.values()].sort((a,b) => b.collisions-a.collisions || a.grid_lat-b.grid_lat || a.grid_lon-b.grid_lon)
        .slice(0,10).map((cell,index) => ({rank: index+1, ...cell}));
}

function hotspotComparison(change) {
    if (change?.coverage_status !== 'present_in_final_release') {
        return 'A full-year comparison is unavailable because some months are missing.';
    }
    const ranking = change.persistent_top10_both_years
        ? 'This cell ranked in the top 10 in both years.'
        : 'This cell fell outside the top 10 in at least one year.';
    return `Full-year collision counts · ${change.count_2024} in 2024 and ${change.count_2025} in 2025. ${ranking}`;
}

function supplementRows(data, key, start, end, authority) {
    const rows = data[key].filter(row => row[0]>=start && row[0]<=end && (authority==='Great Britain' || row[1]===authority));
    const groups = new Map();
    for (const row of rows) {
        const item = groups.get(row[2]) || {category: row[2], records: 0, fatal_casualties: 0, collisions: new Set(),
            severity: new Map()};
        item.records += 1;
        item.fatal_casualties += key==='casualties' && row[3]===1 ? 1 : 0;
        item.collisions.add(row[4]);
        if (key==='vehicles' && !item.severity.has(row[4])) item.severity.set(row[4], row[3]);
        groups.set(row[2], item);
    }
    return [...groups.values()].map(({collisions, severity, ...item}) => {
        const known = [...severity.values()].filter(value => value !== null);
        const recorded = known.reduce((sum, value) => sum + value, 0);
        return {...item, distinct_collisions: collisions.size,
            ...(key==='vehicles' ? {severity_known: known.length, recorded_ksi: recorded,
                recorded_ksi_share: known.length ? recorded / known.length : null} : {})};
    }).sort((a,b) => b.records-a.records);
}

function gridMonthlyCounts(rows, cell, start, end) {
    const months = new Map();
    const date = new Date(`${start.slice(0,7)}-01T00:00:00Z`);
    const last = end.slice(0,7);
    while (date.toISOString().slice(0,7) <= last) {
        months.set(date.toISOString().slice(0,7), 0);
        date.setUTCMonth(date.getUTCMonth()+1);
    }
    if (cell) for (const row of rows) {
        const month = row[0].slice(0,7);
        if (row[2] === cell.grid_lat && row[3] === cell.grid_lon && months.has(month))
            months.set(month, months.get(month)+1);
    }
    return [...months];
}

if (typeof module !== 'undefined') module.exports = {
    adjustedDisplay,
    selectRows, summarizeRows, conditionDisplay, severityDisplay, rankHotspots, hotspotComparison, supplementRows, authorityLabel, matchingAuthorities, gridMonthlyCounts
};

const STREAMLIT_COLORS = ['#0068c9','#83c9ff','#ff2b2b','#ffabab','#29b09d','#7defa1','#ff8700','#ffd16a','#6d3fc0','#d5dae5'];
const PERCENT = 'Serious or fatal (%)';
const INTERVAL = '95% confidence interval';
const INTERVAL_NOTE = 'The 95% confidence interval shows a plausible range for the underlying percentage. ' +
    'A narrower range means a more precise estimate.';
const SEVERITY_HEADINGS = {'Total collisions':'Collisions','Serious or fatal':'KSI count',[PERCENT]:'KSI (%)',[INTERVAL]:'95% range'};

async function startDashboard() {
    const bytes = Uint8Array.from(atob(document.getElementById('payload').textContent), character => character.charCodeAt(0));
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    const data = JSON.parse(await new Response(stream).text());
    const element = id => document.getElementById(id);
    const comma = value => Number(value).toLocaleString('en-GB');
    const authority = element('authority');
    const authorityNames = data.authority_names || {};
    const authorityNotes = data.authority_notes || {};
    const areaName = code => code === 'Great Britain' ? code : (authorityNames[code] || code);
    const streets = element('online-basemap');
    streets.checked = navigator.onLine !== false;

    function authorityOption(code) {
        return new Option(authorityLabel(code, authorityNames), code);
    }
    function refreshAuthorityOptions() {
        const query = element('authority-search').value;
        const selected = authority.value || 'Great Britain';
        const matches = matchingAuthorities(data.authorities, authorityNames, query);
        const options = ['Great Britain', ...matches];
        if (!options.includes(selected)) options.splice(1, 0, selected);
        authority.replaceChildren(...options.map(authorityOption));
        authority.value = selected;
        const results = element('authority-results');
        results.hidden = !query.trim();
        results.textContent = `${matches.length} matching areas. Select an area above to apply. Your current selection remains available.`;
    }
    refreshAuthorityOptions();
    element('authority-search').addEventListener('input', refreshAuthorityOptions);
    for (const code of matchingAuthorities(data.history.map(row => row.scope), authorityNames))
        element('history-authority').appendChild(authorityOption(code));
    element('start').value = data.start;
    element('end').value = data.end;
    element('snapshot').textContent = `Source · UK Department for Transport (STATS19) · Final data through ${data.latest}`;
    const state = data.source_state || {};
    element('version').textContent = `Data version ${data.sha.slice(0,12)} · Last checked ${state.last_checked_at || 'unavailable'} · ` +
        `Status ${state.status || 'unavailable'} · Last successful download ${state.last_successful_fetch_at || 'unavailable'}`;

    // Plotly charts follow Streamlit's chart theme; line charts mirror st.line_chart.
    const axis = {gridcolor:'#e6eaf1', linecolor:'#e6eaf1', zeroline:false, automargin:true,
        tickfont:{color:'#808495', size:12}, title:{font:{color:'#808495', size:12}}};
    const base = {paper_bgcolor:'#fff', plot_bgcolor:'#fff', colorway:STREAMLIT_COLORS, autosize:true, height:450,
        font:{family:"'Source Sans Pro', sans-serif", color:'#31333f', size:12},
        margin:{l:60, r:30, t:40, b:50}, hoverlabel:{font:{family:"'Source Sans Pro', sans-serif"}},
        legend:{font:{size:12}, title:{font:{size:12, color:'#808495'}}}};
    function merge(extra = {}) {
        const layout = {...base, ...extra, legend:{...base.legend, ...(extra.legend || {})}};
        for (const key of Object.keys(extra)) if (/^[xy]axis\d*$/.test(key)) layout[key] = {...axis, ...extra[key],
            title:{...axis.title, ...(extra[key].title || {})}};
        if (!extra.xaxis) layout.xaxis = axis;
        if (!extra.yaxis) layout.yaxis = axis;
        return layout;
    }
    function plot(id, traces, extra = {}) {
        return Plotly.react(id, traces, merge(extra), {responsive:true, displaylogo:false});
    }
    function lineChart(id, x, series, xTitle, yTitle, extra = {}) {
        const traces = series.map(([name, y, color]) => ({x, y, name, type:'scatter', mode:'lines',
            line:{color, width:2}, hovertemplate:`%{x}<br>${name}: %{y:,.4~f}<extra></extra>`}));
        return plot(id, traces, {height:350, showlegend:series.length > 1,
            legend:{orientation:'h', x:0, y:1.12}, margin:{l:60, r:20, t:series.length > 1 ? 40 : 15, b:50},
            xaxis:{title:{text:xTitle || ''}, showgrid:false}, yaxis:{title:{text:yTitle || ''}, rangemode:'tozero'}, ...extra});
    }
    function mapLayout(latitudes, longitudes, zoom, height) {
        const mean = values => values.reduce((sum, value) => sum + value, 0) / (values.length || 1);
        return {height, margin:{l:0, r:0, t:20, b:0},
            map:{style:'open-street-map', zoom, center:{lat:mean(latitudes), lon:mean(longitudes)}}};
    }
    function streetsUnavailable() {
        if (!streets.checked) return;
        streets.checked = false;
        streets.dispatchEvent(new Event('change'));
    }
    // Draws the street version when selected; without internet access every map falls back to latitude and longitude.
    async function mapPlot(id, street, plain) {
        const config = {responsive:true, displaylogo:false};
        Plotly.purge(id);
        if (streets.checked) {
            try {
                const chart = await Promise.race([Plotly.newPlot(id, street[0], merge(street[1]), config),
                    new Promise((_, reject) => setTimeout(() => reject(new Error('Street map timed out')), 10000))]);
                chart._fullLayout?.map?._subplot?.map?.once('error', streetsUnavailable);
                return chart;
            } catch {
                Plotly.purge(id);
                streetsUnavailable();
            }
        }
        return Plotly.newPlot(id, plain[0], merge(plain[1]), config);
    }

    function display(value) {
        if (typeof value !== 'number') return String(value ?? '');
        return Number.isInteger(value) ? String(value) : value.toFixed(4);
    }
    function table(id, rows, columns, headings = {}) {
        const target = element(id);
        const grid = document.createElement('table');
        const head = document.createElement('tr');
        for (const column of columns) {
            const cell = document.createElement('th');
            cell.textContent = headings[column] || column;
            head.appendChild(cell);
        }
        grid.appendChild(head);
        for (const row of rows) {
            const line = document.createElement('tr');
            for (const column of columns) {
                const cell = document.createElement('td');
                cell.textContent = display(row[column]);
                if (typeof row[column] === 'number' || /^[+−-]?\d[\d.,]*%$/.test(row[column])) cell.className = 'num';
                line.appendChild(cell);
            }
            grid.appendChild(line);
        }
        target.replaceChildren(grid);
    }
    const percent = value => value == null ? '—' : `${(100 * value).toFixed(1)}%`;

    const downloads = {};
    function download(id, rows, metadata = true) {
        downloads[id] = metadata ? rows.map(row => ({...row, authority_filter:authority.value,
            authority_name:areaName(authority.value), start_date:element('start').value,
            end_date:element('end').value, snapshot_sha256:data.sha})) : rows.map(row => ({...row, snapshot_sha256:data.sha}));
    }
    for (const button of document.querySelectorAll('[data-download]')) button.addEventListener('click', () => {
        const rows = downloads[button.dataset.download] || [];
        if (!rows.length) return;
        const columns = Object.keys(rows[0]);
        const quote = value => `"${String(value ?? '').replaceAll('"','""')}"`;
        const csv = [columns.map(quote).join(','), ...rows.map(row => columns.map(column => quote(row[column])).join(','))].join('\r\n');
        const url = URL.createObjectURL(new Blob(['﻿', csv], {type:'text/csv;charset=utf-8'}));
        const link = document.createElement('a');
        link.href = url;
        link.download = `${button.dataset.download}.csv`;
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    });

    let selectedHotspots = [];
    function hotspotTrend(rows) {
        const cell = selectedHotspots[Number(element('hotspot').value || 0)];
        const months = gridMonthlyCounts(rows, cell, element('start').value, element('end').value);
        lineChart('hotspot-trend', months.map(row => row[0]), [['Collisions', months.map(row => row[1]), '#0068c9']],
            'Month', 'Reported collisions');
        const change = data.changes.find(row => cell && row.scope === authority.value && row.grid_lat === cell.grid_lat &&
            row.grid_lon === cell.grid_lon);
        const target = element('hotspot-change');
        const text = cell ? hotspotComparison(change) : '';
        const parts = text.match(/^Full-year collision counts · (\d+) in 2024 and (\d+) in 2025\. (.*)$/);
        if (parts) {
            const strong = value => Object.assign(document.createElement('strong'), {textContent:value});
            target.replaceChildren('Full-year collision counts · ', strong(`${comma(parts[1])} in 2024`), ' and ',
                strong(`${comma(parts[2])} in 2025`), `. ${parts[3]}`);
        } else target.textContent = text;
    }

    function renderHotspotMaps(rows) {
        const density = new Map();
        for (const row of rows) if (row[2] !== null) {
            const key = `${row[2]},${row[3]}`;
            const cell = density.get(key) || {latitude:(row[2] + .5) * .01, longitude:(row[3] + .5) * .015, count:0};
            cell.count++;
            density.set(key, cell);
        }
        const cells = [...density.values()];
        const national = authority.value === 'Great Britain';
        const top = selectedHotspots.map(row => ({...row, latitude:(row.grid_lat + .5) * .01, longitude:(row.grid_lon + .5) * .015}));
        const largest = Math.max(1, ...top.map(row => row.collisions));
        const marker = {size:top.map(row => row.collisions), sizemode:'area', sizeref:2 * largest / 400, sizemin:2,
            color:top.map(row => row.collisions), colorscale:'Viridis', showscale:true, colorbar:{title:{text:'Collisions'}}};
        const hover = 'Rank %{customdata[0]}<br>Collisions %{customdata[1]:,}<br>Latitude %{customdata[2]:.3f}<br>' +
            'Longitude %{customdata[3]:.3f}<extra></extra>';
        const custom = top.map(row => [row.rank, row.collisions, row.latitude, row.longitude]);
        element('offline-map-note').hidden = streets.checked;
        mapPlot('density-chart',
            [[{type:'densitymap', lat:cells.map(cell => cell.latitude), lon:cells.map(cell => cell.longitude),
                z:cells.map(cell => cell.count), radius:12, colorscale:'Viridis', colorbar:{title:{text:'Collisions'}},
                hovertemplate:'Latitude %{lat:.3f}<br>Longitude %{lon:.3f}<br>Collisions %{z:,}<extra></extra>'}],
                mapLayout(cells.map(cell => cell.latitude), cells.map(cell => cell.longitude), national ? 5 : 9, 400)],
            [[{type:'histogram2d', x:cells.map(cell => cell.longitude), y:cells.map(cell => cell.latitude),
                z:cells.map(cell => cell.count), histfunc:'sum', nbinsx:60, nbinsy:60, colorscale:'Viridis',
                colorbar:{title:{text:'Collisions'}},
                hovertemplate:'Longitude %{x}<br>Latitude %{y}<br>Collisions %{z:,}<extra></extra>'}],
                {xaxis:{title:{text:'Longitude'}}, yaxis:{title:{text:'Latitude'}}}]);
        mapPlot('map-chart',
            [[{type:'scattermap', mode:'markers', lat:top.map(row => row.latitude), lon:top.map(row => row.longitude),
                customdata:custom, hovertemplate:hover, marker}],
                mapLayout(top.map(row => row.latitude), top.map(row => row.longitude), national ? 5 : 9, 475)],
            [[{type:'scatter', mode:'markers', x:top.map(row => row.longitude), y:top.map(row => row.latitude),
                customdata:custom, hovertemplate:hover, marker}],
                {height:475, xaxis:{title:{text:'Longitude'}}, yaxis:{title:{text:'Latitude'}}}]);
    }

    function renderRegional() {
        const national = authority.value === 'Great Britain';
        const scope = national ? element('regional-scope').value : 'authority';
        const matches = row => row.scope === scope && (national || row.region === authority.value);
        element('regional-options').hidden = !national;
        element('regional-note').textContent = `${areaName(authority.value)} · Compare the two lines at the same month. ` +
            'The higher line shows which year had more reported collisions. Both full years are included regardless of the selected dates.';
        const monthly = data.regional_month.filter(matches);
        const regions = [...new Set(monthly.map(row => row.region))];
        const columns = Math.min(3, regions.length || 1);
        const rowsCount = Math.ceil(regions.length / 3) || 1;
        const gapX = .03, gapY = .07;
        const width = (1 - gapX * (columns - 1)) / columns;
        const height = (1 - gapY * (rowsCount - 1)) / rowsCount;
        const layout = {height:450, legend:{title:{text:'Year'}}, annotations:[], margin:{l:60, r:30, t:40, b:50}};
        const traces = [];
        regions.forEach((region, index) => {
            const column = index % 3, row = Math.floor(index / 3);
            const suffix = index ? String(index + 1) : '';
            const x0 = column * (width + gapX), y1 = 1 - row * (height + gapY);
            layout[`xaxis${suffix}`] = {domain:[x0, x0 + width], anchor:`y${suffix}`, tickvals:[1,4,7,10],
                ticktext:['Jan','Apr','Jul','Oct'], showgrid:false, showticklabels:row === rowsCount - 1,
                title:{text:row === rowsCount - 1 && column === 0 ? 'Month' : ''},
                matches:index ? 'x' : undefined};
            layout[`yaxis${suffix}`] = {domain:[y1 - height, y1], anchor:`x${suffix}`, matches:index ? 'y' : undefined,
                showticklabels:column === 0, title:{text:column === 0 ? 'Reported collisions' : ''}, rangemode:'tozero'};
            layout.annotations.push({text:areaName(region), x:x0 + width / 2, y:y1, xref:'paper', yref:'paper',
                xanchor:'center', yanchor:'bottom', showarrow:false, font:{size:12}});
            [2024, 2025].forEach((year, order) => {
                const points = monthly.filter(item => item.region === region && item.year === year).sort((a,b) => a.month - b.month);
                traces.push({x:points.map(item => item.month), y:points.map(item => item.collision_count), type:'scatter',
                    mode:'lines+markers', name:String(year), legendgroup:String(year), showlegend:index === 0,
                    line:{color:STREAMLIT_COLORS[order]}, marker:{color:STREAMLIT_COLORS[order]}, xaxis:`x${suffix}`, yaxis:`y${suffix}`,
                    hovertemplate:`${areaName(region)} · ${year}<br>Month %{x}<br>%{y:,} collisions<extra></extra>`});
            });
        });
        plot('regional-chart', traces, layout);
        const patterns = {increase_in_at_least_three_quarters:'Up in 3 or 4 quarters',
            decrease_in_at_least_three_quarters:'Down in 3 or 4 quarters', mixed_or_unchanged:'Mixed or unchanged',
            insufficient_counts:'Under 100 collisions in a year', incomplete_authority_period:'Missing months'};
        const changes = data.regional_yoy.filter(matches);
        table('regional-table', changes.map(row => ({'Area':areaName(row.region), '2024 collisions':row.count_2024,
            '2025 collisions':row.count_2025,
            'Change (%)':row.relative_change == null ? '—' : `${row.relative_change >= 0 ? '+' : ''}${(100 * row.relative_change).toFixed(1)}%`,
            'Higher':row.quarters_higher ?? '', 'Lower':row.quarters_lower ?? '', 'Annual pattern':patterns[row.direction] || ''})),
            ['Area','2024 collisions','2025 collisions','Change (%)','Higher','Lower','Annual pattern']);
        download('regional_yoy', changes, false);
    }

    function renderHistory() {
        const area = element('history-authority').value;
        const note = authorityNotes[area];
        element('history-note').hidden = !note;
        element('history-note').textContent = note || '';
        const kind = element('history-type').value;
        const histories = data.history.filter(row => row.scope === area && row.kind === kind);
        const years = histories.map(row => row.year);
        element('history-heading').textContent = histories.length
            ? `${areaName(area)} · ${Math.min(...years)}–${Math.max(...years)}` : '';
        const names = [...new Set(histories.map(row => row.category))];
        plot('history-chart', names.map(name => {
            const series = histories.filter(row => row.category === name).sort((a,b) => a.year - b.year);
            return {x:series.map(row => row.year), y:series.map(row => row.collisions), type:'scatter', mode:'lines', name,
                hovertemplate:`${name}<br>%{x}: %{y:,} collisions<extra></extra>`};
        }), {xaxis:{title:{text:'Year'}, tickformat:'d'}, yaxis:{title:{text:'Reported collisions'}},
            legend:{title:{text:kind === 'road_type_label' ? 'Road type' : 'Urban or rural area'}}});
        download('historical_road_comparison', histories, false);
    }

    function render() {
        const note = authorityNotes[authority.value];
        element('authority-selected').textContent = `Selected: ${authorityLabel(authority.value, authorityNames)}`;
        element('authority-note').hidden = !note;
        element('authority-note').textContent = note || '';
        const start = element('start').value;
        const end = element('end').value;
        if (!start || !end || start > end || start < data.start || end > data.end) {
            element('status').textContent = 'Select both a start date and an end date.';
            return;
        }
        const rows = selectRows(data, start, end, authority.value);
        const known = rows.filter(row => row[4] !== null).length;
        const severe = rows.filter(row => row[4] !== null && row[4] <= 2).length;
        const mapped = rows.filter(row => row[2] !== null).length;
        element('selection').textContent = `Selected area and dates · ${areaName(authority.value)} · ${start} to ${end}`;
        const status = element('status');
        if (!rows.length) status.textContent = 'No records match these filters in the final release.';
        else {
            const strong = value => Object.assign(document.createElement('strong'), {textContent:value});
            status.replaceChildren(strong('Serious or fatal (%)'),
                ` · Of ${comma(known)} collisions with known severity, ${comma(severe)} involved a serious injury or death.`,
                document.createElement('br'), strong('Valid records'),
                ` · ${comma(mapped)} of ${comma(rows.length)} collisions have usable coordinates for hotspot analysis.`);
        }
        element('total').textContent = comma(rows.length);
        element('share').textContent = known ? `${(100 * severe / known).toFixed(1)}%` : 'Unavailable';
        element('mapped').textContent = comma(mapped);

        // Recent trend
        const peopleKnown = rows.filter(row => row[5] !== null);
        element('people').textContent = comma(peopleKnown.reduce((sum, row) => sum + row[5], 0));
        element('fatal').textContent = comma(rows.filter(row => row[4] === 1).length);
        const missing = rows.length - peopleKnown.length;
        element('missing-casualties').hidden = !missing;
        element('missing-casualties').textContent = `Reports for ${comma(missing)} collisions did not specify how many people were hurt or killed.`;
        const monthly = new Map(), daily = new Map();
        for (const row of rows) {
            const month = row[0].slice(0,7);
            const item = monthly.get(month) || {collisions:0, known:0, severe:0, covered:0, adjusted:0};
            item.collisions++;
            if (row[4] !== null) {
                item.known++;
                if (row[4] <= 2) item.severe++;
            }
            if (Number.isFinite(row[13])) {
                item.covered++;
                item.adjusted += row[13];
            }
            monthly.set(month, item);
            const dayKey = `${row[0]}|${row[1]}`;
            const day = daily.get(dayKey) || {collision_date:row[0], authority:row[1], collision_count:0, severity_known:0,
                recorded_ksi:0, fatal_count:0, casualties:0};
            day.collision_count++;
            if (row[4] !== null) day.severity_known++;
            if (row[4] !== null && row[4] <= 2) day.recorded_ksi++;
            if (row[4] === 1) day.fatal_count++;
            day.casualties += row[5] || 0;
            daily.set(dayKey, day);
        }
        const trend = [...monthly.entries()].sort();
        const months = trend.map(([month]) => `${month}-01`);
        lineChart('trend-chart', months, [['Collisions', trend.map(([,item]) => item.collisions), '#0068c9']], 'Month', 'Reported collisions');
        download('collision_totals', [...daily.values()].sort((a,b) => a.collision_date.localeCompare(b.collision_date) ||
            a.authority.localeCompare(b.authority)), false);
        const shares = trend.map(([month, item]) => ({month, collision_count:item.collisions, severity_known:item.known,
            recorded_ksi:item.severe, ksi_share:item.known ? item.severe / item.known : null,
            adjusted_ksi_share:item.covered ? item.adjusted / item.covered : null}));
        lineChart('ksi-chart', months, [
            ['Adjusted estimate', shares.map(item => item.adjusted_ksi_share == null ? null : 100 * item.adjusted_ksi_share), '#0068c9'],
            ['Police records', shares.map(item => item.ksi_share == null ? null : 100 * item.ksi_share), '#73b9ff'],
        ], 'Month', PERCENT);
        download('monthly_severity', shares);
        const timed = Array.from({length:7}, () => Array(24).fill(0));
        let timedCount = 0;
        for (const row of rows) if (row[6] !== null && row[7] !== null) {
            timed[row[6] - 1][row[7]]++;
            timedCount++;
        }
        element('untimed').hidden = timedCount === rows.length;
        element('untimed').textContent = `Excluded ${comma(rows.length - timedCount)} collisions with missing day or hour.`;
        plot('hour-chart', [{z:timed, x:Array.from({length:24}, (_, i) => i), y:['Mon','Tue','Wed','Thu','Fri','Sat','Sun'],
            type:'heatmap', colorscale:'Viridis', colorbar:{title:{text:'Collisions'}},
            hovertemplate:'%{y} · %{x:02d}:00–%{x:02d}:59<br>%{z:,} collisions<extra></extra>'}],
            {xaxis:{title:{text:'Hour of day (24-hour clock)'}, showgrid:false}, yaxis:{title:{text:'Day of week'}, autorange:'reversed', showgrid:false}});

        // Hotspots
        selectedHotspots = rankHotspots(rows);
        renderHotspotMaps(rows);
        table('hotspot-table', selectedHotspots, ['rank','grid_lat','grid_lon','collisions'],
            {rank:'Rank', grid_lat:'Grid row', grid_lon:'Grid column', collisions:'Collisions'});
        download('hotspots', selectedHotspots.map(row => ({...row, latitude:(row.grid_lat + .5) * .01,
            longitude:(row.grid_lon + .5) * .015})));
        element('hotspot').replaceChildren(...selectedHotspots.map((cell, index) =>
            new Option(`Rank ${cell.rank} · Row ${cell.grid_lat}, column ${cell.grid_lon} · ${comma(cell.collisions)} collisions`, index)));
        hotspotTrend(rows);

        // Road conditions and users
        const metricIndex = Number(element('condition').value);
        const conditions = summarizeRows(rows, metricIndex);
        const conditionView = conditionDisplay(conditions, metricIndex);
        plot('conditions-chart', [{x:conditions.map(row => row.group), y:conditions.map(row => row.collisions), type:'bar',
            marker:{color:'#0068c9'}, hovertemplate:`${conditionView.columns[0]}=%{x}<br>Reported collisions=%{y:,}<extra></extra>`}],
            {xaxis:{title:{text:conditionView.columns[0]}}, yaxis:{title:{text:'Reported collisions'}}});
        element('conditions-heading').textContent = `Serious or fatal collisions by ${conditionView.columns[0].toLowerCase()}`;
        table('conditions-table', conditionView.rows, conditionView.columns);
        download('road_conditions', conditions);
        const casualties = supplementRows(data, 'casualties', start, end, authority.value);
        table('casualties-table', casualties, ['category','records','fatal_casualties','distinct_collisions'],
            {category:'Road user', records:'People injured or killed', fatal_casualties:'Deaths', distinct_collisions:'Collisions'});
        download('casualty_categories', casualties);
        const vehicles = supplementRows(data, 'vehicles', start, end, authority.value);
        table('vehicles-table', vehicles.map(row => ({...row, percent:percent(row.recorded_ksi_share)})),
            ['category','records','distinct_collisions','recorded_ksi','percent'],
            {category:'Vehicle type', records:'Vehicles', distinct_collisions:'Collisions', recorded_ksi:'Serious or fatal', percent:PERCENT});
        download('vehicle_categories', vehicles);

        // Historical comparisons (the area tables follow the sidebar)
        const national = authority.value === 'Great Britain';
        element('annual-severity-note').textContent = `The tables below use the sidebar area (${areaName(authority.value)}) and both full years. ` +
            'KSI means Killed or Seriously Injured. KSI count includes each serious or fatal collision once. ' +
            'KSI (%) divides that count by collisions with known severity in the row. ' + INTERVAL_NOTE;
        const intervals = severityDisplay(data.authority_ksi.filter(row => national || row.authority === authority.value).map(row => ({
            ...row, group:row.authority, collisions:row.collision_count, severe_or_fatal:row.recorded_ksi})), 1, authorityNames);
        table('annual-severity', intervals.rows, intervals.columns, SEVERITY_HEADINGS);
        renderRegional();

        // Statistics
        const dimension = Number(element('statistic').value);
        const severity = summarizeRows(rows, dimension);
        const view = severityDisplay(severity, dimension, authorityNames);
        table('statistics-table', view.rows, view.columns, SEVERITY_HEADINGS);
        element('severity-note').textContent = 'KSI means Killed or Seriously Injured. KSI count includes each serious or fatal collision once. ' +
            `KSI (%) divides that count by collisions with known severity in the row (${comma(known)} included overall, ` +
            `${comma(rows.length - known)} excluded). ` + INTERVAL_NOTE;
        download('severity_intervals', severity);
        const adjusted = data.trends.filter(row => national ? row.scope === 'national' : row.scope === 'authority' && row.region === authority.value);
        const changes = adjustedDisplay(adjusted, authorityNames);
        table('adjusted-table', changes, ['Area','2024 collisions','2025 collisions','Daily change (%)',INTERVAL],
            {'2024 collisions':'2024 total', '2025 collisions':'2025 total', [INTERVAL]:'95% range'});
        download('regional_trend_statistics', adjusted, false);
    }

    authority.addEventListener('change', () => {
        const history = element('history-authority');
        history.value = [...history.options].some(option => option.value === authority.value) ? authority.value : 'Great Britain';
        render();
        renderHistory();
    });
    for (const id of ['start','end','condition','statistic']) element(id).addEventListener('change', render);
    for (const id of ['history-type','history-authority']) element(id).addEventListener('change', renderHistory);
    element('regional-scope').addEventListener('change', renderRegional);
    element('hotspot').addEventListener('change', () => hotspotTrend(selectRows(data, element('start').value, element('end').value, authority.value)));
    element('online-basemap').addEventListener('change', () => {
        renderHotspotMaps(selectRows(data, element('start').value, element('end').value, authority.value));
        drawProjectionMap();
    });
    for (const tab of document.querySelectorAll('[data-tab]')) tab.addEventListener('click', () => {
        for (const button of document.querySelectorAll('[data-tab]')) button.setAttribute('aria-selected', String(button === tab));
        for (const page of document.querySelectorAll('section')) page.hidden = page.id !== tab.dataset.tab;
        requestAnimationFrame(() => document.querySelectorAll('section:not([hidden]) .js-plotly-plot').forEach(chart => Plotly.Plots.resize(chart)));
    });

    // Historical national totals and statistics that do not depend on the filters
    const annual = data.national_annual;
    lineChart('national-annual-chart', annual.map(row => row.year), [['Collisions', annual.map(row => row.collision_count), '#0068c9']],
        'Year', 'Reported collisions', {xaxis:{title:{text:'Year'}, showgrid:false, tickformat:'d'}});
    download('national_annual', annual, false);
    table('association-table', data.severity_association, ['Local authorities','Collisions analyzed','Cramér’s V']);

    // Forecast evaluation
    const comparisonColumns = ['phase','model','mae','rmse','top10_overlap','top10_gb_geo_coverage','candidate_gb_geo_coverage'];
    table('forecast-table', data.forecast, comparisonColumns);
    table('forecast-errors', data.forecast_errors, ['group_type','group','grid_months','mae','zero_baseline_mae','mean_error']);
    element('forecast-note').textContent = `Projection for ${data.target} using finalized counts through ${data.cutoff}. ` +
        'The final observed outcome is unavailable in this release.';
    const projected = [...data.projection].sort((a,b) => b.predicted - a.predicted || a.grid_lat - b.grid_lat || a.grid_lon - b.grid_lon)
        .map((row, index) => ({...row, rank:index + 1, latitude:(row.grid_lat + .5) * .01, longitude:(row.grid_lon + .5) * .015}));
    table('projection-table', projected, ['rank','grid_lat','grid_lon','predicted','model']);
    download('projection_top10', projected, false);
    const chooser = element('projection-hotspot');
    for (const cell of projected) chooser.add(new Option(`#${cell.rank} · Grid ${cell.grid_lat}, ${cell.grid_lon}`, cell.rank));
    let forecastMap = null;
    function showProjectedCell() {
        const index = Number(chooser.value) - 1;
        const cell = projected[index];
        const months = gridMonthlyCounts(data.collisions, cell, data.start, data.end);
        element('projection-selection').textContent = `Rank ${cell.rank} · ${cell.predicted.toFixed(2)} projected collisions in ${data.target}`;
        element('projection-table').querySelectorAll('tr').forEach((row, rowIndex) => row.classList.toggle('is-selected', rowIndex === cell.rank));
        if (forecastMap) Plotly.restyle(forecastMap, {selectedpoints:[[index]]}, [0]);
        lineChart('projection-history', months.map(row => `${row[0]}-01`), [['Observed collisions', months.map(row => row[1]), '#0068c9']], '', '');
    }
    async function drawProjectionMap() {
        const trace = {mode:'markers', customdata:projected.map(row => [row.rank, row.grid_lat, row.grid_lon]),
            hovertemplate:'<b>%{customdata[0]}</b><br>Projected collisions=%{marker.color:.4f}<br>grid_lat=%{customdata[1]}<br>' +
                'grid_lon=%{customdata[2]}<extra></extra>',
            marker:{size:12, color:projected.map(row => row.predicted), colorscale:'Viridis', showscale:true,
                colorbar:{title:{text:'Projected collisions'}}},
            selected:{marker:{opacity:1}}, unselected:{marker:{opacity:.3}}};
        const latitudes = projected.map(row => row.latitude), longitudes = projected.map(row => row.longitude);
        forecastMap = await mapPlot('projection-map',
            [[{...trace, type:'scattermap', lat:latitudes, lon:longitudes}], mapLayout(latitudes, longitudes, 5, 450)],
            [[{...trace, type:'scatter', x:longitudes, y:latitudes}], {xaxis:{title:{text:'longitude'}}, yaxis:{title:{text:'latitude'}}}]);
        forecastMap.on('plotly_click', event => {
            chooser.value = event.points[0].customdata[0];
            showProjectedCell();
        });
        Plotly.restyle(forecastMap, {selectedpoints:[[Number(chooser.value) - 1]]}, [0]);
    }
    chooser.addEventListener('change', showProjectedCell);
    await drawProjectionMap();
    showProjectedCell();
    render();
    renderHistory();
}

if (typeof document !== 'undefined') startDashboard().catch(error => {
    document.getElementById('status').textContent = `Unable to load the dashboard: ${error.message}`;
});
