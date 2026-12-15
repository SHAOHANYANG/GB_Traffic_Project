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
        const item = groups.get(row[2]) || {category: row[2], records: 0, fatal_casualties: 0};
        item.records += 1;
        item.fatal_casualties += key==='casualties' && row[3]===1 ? 1 : 0;
        groups.set(row[2], item);
    }
    return [...groups.values()].sort((a,b) => b.records-a.records);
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

async function startDashboard() {
    const bytes = Uint8Array.from(atob(document.getElementById('payload').textContent), character => character.charCodeAt(0));
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    const data = JSON.parse(await new Response(stream).text());
    const element = id => document.getElementById(id);
    const number = value => typeof value==='number' ? value.toLocaleString(undefined,{maximumFractionDigits:3}) : String(value ?? '');
    const authority = element('authority');
    const authorityNames=data.authority_names || {};
    function authorityOption(code) {
        const option=document.createElement('option');
        option.value=code;option.textContent=authorityLabel(code,authorityNames);return option;
    }
    function refreshAuthorityOptions() {
        const query=element('authority-search').value;
        const selected=authority.value || 'Great Britain';
        const matches=matchingAuthorities(data.authorities,authorityNames,query);
        const options=['Great Britain',...matches];
        if (!options.includes(selected)) options.splice(1,0,selected);
        authority.replaceChildren(...options.map(authorityOption));
        authority.value=selected;
        element('authority-results').textContent=query.trim()
            ? `${matches.length} matching areas. Select an area below to apply. Current selection stays available.`
            : 'Search by official place name or authority code.';
    }
    refreshAuthorityOptions();
    element('authority-search').addEventListener('input',refreshAuthorityOptions);
    for (const code of matchingAuthorities(data.history.map(row=>row.scope),authorityNames))
        element('history-authority').appendChild(authorityOption(code));
    authority.addEventListener('change',()=>{element('history-authority').value=authority.value;});
    element('start').value=data.start;
    element('end').value=data.end;
    element('snapshot').textContent=`Source DfT STATS19 · Snapshot ${data.sha.slice(0,12)} · Latest collision ${data.latest}`;
    const layout = {paper_bgcolor:'#fff',plot_bgcolor:'#fff',font:{family:'Arial, sans-serif',color:'#20343b'},
                    margin:{l:58,r:25,t:35,b:65},height:360,autosize:true};
    function plot(id, traces, extra={}) {
        return Plotly.react(id,traces,{...layout,...extra},{responsive:true,displaylogo:false});
    }
    const monthAxes = {xaxis:{title:{text:'Month'}}, yaxis:{title:{text:'Reported collisions'},automargin:true}};
    function table(id, rows, columns, headings={}) {
        const target=element(id);
        target.replaceChildren();
        const table=document.createElement('table');
        const head=document.createElement('tr');
        for (const column of columns) {const cell=document.createElement('th'); cell.textContent=headings[column] || column; head.appendChild(cell);}
        table.appendChild(head);
        for (const row of rows) {
            const line=document.createElement('tr');
            for (const column of columns) {const cell=document.createElement('td');cell.textContent=number(row[column]);line.appendChild(cell);}
            table.appendChild(line);
        }
        target.appendChild(table);
    }
    const downloads = {};
    function download(id, rows, metadata=true) {
        downloads[id] = metadata ? rows.map(row => ({...row, authority_filter:authority.value,
            authority_name:authorityNames[authority.value] || authority.value,start_date:element('start').value,
            end_date:element('end').value,snapshot_sha256:data.sha})) : rows.map(row=>({...row,snapshot_sha256:data.sha}));
    }
    for (const button of document.querySelectorAll('[data-download]')) button.addEventListener('click',() => {
        const rows=downloads[button.dataset.download] || [];
        if (!rows.length) return;
        const columns=Object.keys(rows[0]);
        const quote=value=>`"${String(value??'').replaceAll('"','""')}"`;
        const csv=[columns.map(quote).join(','),...rows.map(row=>columns.map(column=>quote(row[column])).join(','))].join('\r\n');
        const url=URL.createObjectURL(new Blob(['\uFEFF',csv],{type:'text/csv;charset=utf-8'}));
        const link=document.createElement('a');link.href=url;link.download=`${button.dataset.download}.csv`;link.click();
        setTimeout(()=>URL.revokeObjectURL(url),1000);
    });
    let selectedHotspots = [];
    function hotspotTrend(rows) {
        const index=Number(element('hotspot').value || 0);
        const cell=selectedHotspots[index];
        const months=gridMonthlyCounts(rows,cell,element('start').value,element('end').value);
        plot('hotspot-trend',[{x:months.map(row=>row[0]),y:months.map(row=>row[1]),type:'scatter',mode:'lines+markers',line:{color:'#1b7074'},name:'Collisions'}],monthAxes);
        const change=data.changes.find(row=>cell && row.scope===authority.value && row.grid_lat===cell.grid_lat && row.grid_lon===cell.grid_lon);
        element('hotspot-change').textContent=cell ? hotspotComparison(change) : '';
    }
    function render() {
        const note=(data.authority_notes || {})[authority.value];
        element('authority-selected').textContent=`Selected: ${authorityLabel(authority.value,authorityNames)}${note ? '. '+note : ''}`;
        const start=element('start').value;
        const end=element('end').value;
        if (!start || !end || start>end || start<data.start || end>data.end) {
            element('status').textContent='Choose a valid date range within the reporting window.';
            return;
        }
        const rows=selectRows(data,start,end,authority.value);
        const known=rows.filter(row=>row[4]!==null).length;
        const severe=rows.filter(row=>row[4]!==null && row[4]<=2).length;
        element('status').textContent=rows.length
            ? 'Of '+number(known)+' collisions with known severity, '+number(severe)+' involved a serious injury or death. Valid records have usable coordinates for hotspot analysis. One collision can injure or kill several people.'
            : 'No records match this selection.';
        element('total').textContent=number(rows.length);
        element('share').textContent=known?`${(100*severe/known).toFixed(1)}%`:'Unavailable';
        element('mapped').textContent=number(rows.filter(row=>row[2]!==null).length);
        element('people').textContent=number(rows.reduce((sum,row)=>sum+(row[5]||0),0));
        const monthly=new Map();
        for (const row of rows) monthly.set(row[0].slice(0,7),(monthly.get(row[0].slice(0,7))||0)+1);
        const trend=[...monthly.entries()].sort();
        plot('trend-chart',[{x:trend.map(row=>row[0]),y:trend.map(row=>row[1]),type:'scatter',mode:'lines+markers',line:{color:'#1b7074'},name:'Collisions'}],monthAxes);
        download('monthly_counts',trend.map(row=>({month:row[0],collisions:row[1]})));
        const timed=Array.from({length:7},()=>Array(24).fill(0));
        for (const row of rows) if (row[6]!==null && row[7]!==null) timed[row[6]-1][row[7]]++;
        plot('hour-chart',[{z:timed,x:Array.from({length:24},(_,i)=>i),y:['Mon','Tue','Wed','Thu','Fri','Sat','Sun'],type:'heatmap',colorscale:'Viridis',
            hovertemplate:'%{y} · %{x:02d}:00–%{x:02d}:59<br>%{z:,} collisions<extra></extra>',colorbar:{title:{text:'Collisions'}}}],
            {xaxis:{title:{text:'Hour of day (24-hour clock)'}},yaxis:{title:{text:'Day of week'},automargin:true}});
        selectedHotspots=rankHotspots(rows);
        const density=new Map();
        for (const row of rows) if (row[2]!==null) {
            const key=`${row[2]},${row[3]}`;
            const cell=density.get(key)||{latitude:(row[2]+.5)*.01,longitude:(row[3]+.5)*.015,count:0};
            cell.count++;
            density.set(key,cell);
        }
        const concentrations=[...density.values()];
        plot('density-chart',[{type:'histogram2d',x:concentrations.map(cell=>cell.longitude),y:concentrations.map(cell=>cell.latitude),
            z:concentrations.map(cell=>cell.count),histfunc:'sum',nbinsx:60,nbinsy:60,colorscale:'Viridis',colorbar:{title:{text:'Collisions'}},
            hovertemplate:'Longitude %{x}<br>Latitude %{y}<br>%{z:,} collisions<extra></extra>'}],
            {xaxis:{title:{text:'Longitude'}},yaxis:{title:{text:'Latitude'}}});
        plot('map-chart',[{x:selectedHotspots.map(row=>(row.grid_lon+.5)*.015),y:selectedHotspots.map(row=>(row.grid_lat+.5)*.01),
            mode:'markers',type:'scatter',text:selectedHotspots.map(row=>`Rank ${row.rank} · ${row.collisions} collisions`),
            marker:{size:selectedHotspots.map(row=>8+Math.sqrt(row.collisions)*2),color:selectedHotspots.map(row=>row.collisions),colorscale:'Viridis',showscale:true,colorbar:{title:{text:'Collisions'}}}}],
            {xaxis:{title:{text:'Longitude'}},yaxis:{title:{text:'Latitude'}}});
        table('hotspot-table',selectedHotspots,['rank','grid_lat','grid_lon','collisions'],
            {rank:'Rank',grid_lat:'Grid row',grid_lon:'Grid column',collisions:'Collisions'});
        download('hotspots',selectedHotspots);
        element('hotspot').replaceChildren();
        selectedHotspots.forEach((cell,index)=>{const option=document.createElement('option');option.value=index;option.textContent=`Rank ${cell.rank} · Row ${cell.grid_lat}, column ${cell.grid_lon} · ${cell.collisions} collisions`;element('hotspot').appendChild(option);});
        hotspotTrend(rows);
        const metricIndex=Number(element('condition').value);
        const conditions=summarizeRows(rows,metricIndex);
        const conditionView=conditionDisplay(conditions,metricIndex);
        plot('conditions-chart',[{x:conditions.map(row=>row.group),y:conditions.map(row=>row.collisions),type:'bar',name:'Collisions',marker:{color:'#1b7074'}}],
            {xaxis:{title:{text:conditionView.columns[0]},automargin:true},yaxis:monthAxes.yaxis});
        table('conditions-table',conditionView.rows,conditionView.columns);
        download('road_conditions',conditions);
        for (const kind of ['casualties','vehicles']) {
            const summary=supplementRows(data,kind,start,end,authority.value);
            if (kind==='casualties') table('casualties-table',summary,['category','records','fatal_casualties'],
                {category:'Road user',records:'People injured or killed',fatal_casualties:'Deaths'});
            else table('vehicles-table',summary,['category','records'],{category:'Vehicle type',records:'Vehicles'});
            download(kind,summary);
        }
        const dimension=Number(element('statistic').value);
        const severity=summarizeRows(rows,dimension);
        const display=severityDisplay(severity,dimension,authorityNames);
        table('statistics-table',display.rows,display.columns);
        element('severity-note').textContent=`Each row shows all collisions and how many involved a serious injury or death. Percentages use reports with known severity (${number(known)} included, ${number(rows.length-known)} excluded).`;
        download('severity_intervals',severity);
        const adjusted=data.trends.filter(row=>authority.value==='Great Britain'?row.scope==='national':row.scope==='authority'&&row.region===authority.value);
        const changes=adjustedDisplay(adjusted,authorityNames);
        table('adjusted-table',changes,Object.keys(changes[0] || {}));
        download('adjusted_changes',adjusted,false);
        const historyType=element('history-type').value;
        const histories=data.history.filter(row=>row.scope===element('history-authority').value && row.kind===historyType);
        const names=[...new Set(histories.map(row=>row.category))];
        plot('history-chart',names.map(name=>{const series=histories.filter(row=>row.category===name).sort((a,b)=>a.year-b.year);return {x:series.map(row=>row.year),y:series.map(row=>row.collisions),type:'scatter',mode:'lines',name};}),
            {xaxis:{title:{text:'Year'},tickformat:'d'},yaxis:monthAxes.yaxis,legend:{title:{text:historyType==='road_type_label'?'Road type':'Urban or rural area'}}});
        download('historical_comparison',histories,false);
    }
    for (const id of ['authority','start','end','condition','statistic','history-type','history-authority']) element(id).addEventListener('change',render);
    element('hotspot').addEventListener('change',()=>hotspotTrend(selectRows(data,element('start').value,element('end').value,authority.value)));
    for (const tab of document.querySelectorAll('[data-tab]')) tab.addEventListener('click',()=>{
        for (const button of document.querySelectorAll('[data-tab]')) button.setAttribute('aria-selected',String(button===tab));
        for (const page of document.querySelectorAll('section')) page.hidden=page.id!==tab.dataset.tab;
        requestAnimationFrame(()=>document.querySelectorAll('section:not([hidden]) .js-plotly-plot').forEach(plot=>Plotly.Plots.resize(plot)));
    });
    table('forecast-table',data.forecast,['model','mae','rmse','top10_overlap']);
    download('forecast_evaluation',data.forecast,false);
    const projected = [...data.projection].sort((a,b) => b.predicted-a.predicted ||
        a.grid_lat-b.grid_lat || a.grid_lon-b.grid_lon).map((row,index) => ({
        ...row, rank:index+1, latitude:(row.grid_lat+.5)*.01, longitude:(row.grid_lon+.5)*.015
    }));
    table('projection-table',projected,['rank','grid_lat','grid_lon','predicted','model']);
    download('projection',projected,false);
    const chooser = element('projection-hotspot');
    for (const cell of projected) {
        const label = `#${cell.rank} · Grid ${cell.grid_lat}, ${cell.grid_lon}`;
        chooser.add(new Option(label, cell.rank));
    }
    function showProjectedCell() {
        const index = Number(chooser.value)-1;
        const cell = projected[index];
        const months = gridMonthlyCounts(data.collisions,cell,data.start,data.end);
        element('projection-selection').textContent =
            `Rank ${cell.rank} · ${number(cell.predicted)} projected collisions in ${data.target}`;
        element('projection-table').querySelectorAll('tr').forEach((row,rowIndex) =>
            row.classList.toggle('is-selected',rowIndex===cell.rank));
        Plotly.restyle(forecastMap,{selectedpoints:[[index]]},[0]);
        plot('projection-history',[
            {type:'scatter',mode:'lines+markers',name:'Observed',x:months.map(row=>row[0]),y:months.map(row=>row[1]),line:{color:'#1b7074'}},
            {type:'scatter',mode:'markers',name:'Projected',x:[data.target],y:[cell.predicted],marker:{color:'#20343b',size:11,symbol:'diamond'}}
        ],{xaxis:{title:'Month'},yaxis:{title:'Collisions'},legend:{orientation:'h'}});
    }
    const forecastMap = await plot('projection-map',[{
        x:projected.map(row=>row.longitude),y:projected.map(row=>row.latitude),type:'scatter',mode:'markers',
        customdata:projected.map(row=>row.rank),hovertemplate:'Rank %{customdata}<br>Predicted %{marker.color:.2f}<extra></extra>',
        marker:{size:13,color:projected.map(row=>row.predicted),colorscale:'Viridis',showscale:true},
        selected:{marker:{size:17,opacity:1}},unselected:{marker:{opacity:.72}}
    }],{xaxis:{title:'Longitude'},yaxis:{title:'Latitude'}});
    chooser.addEventListener('change',showProjectedCell);
    forecastMap.on('plotly_click', event => {
        chooser.value=event.points[0].customdata;
        showProjectedCell();
    });
    showProjectedCell();
    element('forecast-note').textContent=`Fixed historical backtest. Projection target ${data.target} from cutoff ${data.cutoff}. Future outcome unvalidated.`;
    render();
}

if (typeof document !== 'undefined') startDashboard().catch(error=>{
    document.getElementById('status').textContent=`Unable to load the dashboard: ${error.message}`;
});
