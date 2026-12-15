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

function severityDisplay(summary, key, names) {
    const heading = {1:'Local authority', 6:'Weekday', 7:'Hour', 11:'Road type'}[key];
    const columns = [heading, 'Total collisions', 'Serious or fatal', 'Serious or fatal share', '95% confidence interval'];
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
            'Serious or fatal share':percent(item.ksi_share),
            '95% confidence interval':item.ci_low == null ? '—' : percent(item.ci_low)+'–'+percent(item.ci_high)};
    });
    return {columns, rows};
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

function historicalSeries(data, area, start, end, kind) {
    const link=data.historical_links[area];
    const codes=new Set(link ? [area,link.legacy] : [area]);
    const groups=data.history.filter(row=>codes.has(row.scope) && row.kind===kind &&
        row.year>=start && row.year<=end).sort((a,b)=>a.year-b.year);
    const totals=new Map();
    for (const row of groups) totals.set(row.year,(totals.get(row.year)||0)+row.collisions);
    const annual=Array.from(totals,([year,collisions])=>({year,collisions}));
    const peak=annual.reduce((best,row)=>!best || row.collisions>best.collisions ? row : best,null);
    return {groups,annual,peak,total:annual.reduce((sum,row)=>sum+row.collisions,0)};
}

if (typeof module !== 'undefined') module.exports = {
    selectRows, summarizeRows, severityDisplay, rankHotspots, supplementRows, authorityLabel, matchingAuthorities, gridMonthlyCounts, historicalSeries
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
    const allCodes=[...new Set(data.history.map(row=>row.scope))];
    const years=[...new Set(data.history.map(row=>row.year))].sort((a,b)=>a-b);
    for (const year of years) {
        for (const id of ['first-year','last-year']) element(id).add(new Option(year,year));
    }
    element('last-year').value=years[years.length-1];
    function refreshAuthorityOptions() {
        const query=element('authority-search').value;
        const codes=element('former').checked ? allCodes : data.authorities;
        const selected=codes.includes(authority.value) ? authority.value : 'Great Britain';
        const matches=matchingAuthorities(codes,authorityNames,query);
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
    element('former').addEventListener('change',()=>{refreshAuthorityOptions();render();});
    element('start').value=data.start;
    element('end').value=data.end;
    element('snapshot').textContent=`Source DfT STATS19 · Snapshot ${data.sha.slice(0,12)} · Latest collision ${data.latest}`;
    const layout = {paper_bgcolor:'#fff',plot_bgcolor:'#fff',font:{family:'Arial, sans-serif',color:'#20343b'},
                    margin:{l:58,r:25,t:35,b:65},height:360,autosize:true};
    function plot(id, traces, extra={}) {
        return Plotly.react(id,traces,{...layout,...extra},{responsive:true,displaylogo:false});
    }
    function table(id, rows, columns) {
        const target=element(id);
        target.replaceChildren();
        const table=document.createElement('table');
        const head=document.createElement('tr');
        for (const column of columns) {const cell=document.createElement('th'); cell.textContent=column; head.appendChild(cell);}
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
        plot('hotspot-trend',[{x:months.map(row=>row[0]),y:months.map(row=>row[1]),type:'scatter',mode:'lines+markers',line:{color:'#1b7074'}}]);
        const change=data.changes.find(row=>cell && row.scope===authority.value && row.grid_lat===cell.grid_lat && row.grid_lon===cell.grid_lon);
        table('hotspot-change',change?[change]:[],['count_2024','count_2025','direction','months_higher','months_lower','persistent_top10_both_years','coverage_status']);
    }
    function renderHistory() {
        if (element('history').hidden) return;
        const area=authority.value;
        const name=authorityNames[area] || area;
        const start=Number(element('first-year').value);
        const end=Number(element('last-year').value);
        const kind=element('history-type').value;
        const {groups,annual,peak,total}=historicalSeries(data,area,start,end,kind);
        const link=data.historical_links[area];
        element('history-scope').textContent=name+' · '+start+'–'+end;
        element('history-total').textContent=annual.length ? number(total) : '—';
        element('history-years').textContent=annual.length;
        element('history-peak').textContent=peak ? peak.year : '—';
        const notes=[];
        if (link && start<link.from_year) notes.push('Same-name series · '+link.legacy+' through '+
            (link.from_year-1)+', '+area+' from '+link.from_year+'. Historical boundaries may differ.');
        if (!annual.length) notes.push('No historical records for this selection. Try different years or an earlier code.');
        else if (annual.length<end-start+1) notes.push('Only years with observations count toward the total.');
        element('history-note').textContent=notes.join(' ');
        element('compare-label').hidden=area==='Great Britain' || !annual.length;
        const compare=!element('compare-label').hidden && element('compare-gb').checked;
        const yearsShown=years.filter(year=>year>=start && year<=end);
        function trace(name,rows,field) {
            const values=new Map(rows.map(row=>[row.year,row[field]]));
            return {name,x:yearsShown,y:yearsShown.map(year=>values.get(year) ?? null),type:'scatter',mode:'lines+markers'};
        }
        const traces=[];
        if (compare) {
            const gb=historicalSeries(data,'Great Britain',start,end,kind).annual;
            const values=new Map(gb.map(row=>[row.year,row.collisions]));
            for (const row of annual) {
                row.area_index=100*row.collisions/annual[0].collisions;
                row.national_index=100*values.get(row.year)/values.get(annual[0].year);
            }
            traces.push(trace(name,annual,'area_index'),trace('Great Britain',annual,'national_index'));
        } else if (annual.length) traces.push(trace(name,annual,'collisions'));
        const axis={tickformat:'d',dtick:end-start<12 ? 1 : undefined,title:'Year'};
        plot('annual-chart',traces,{xaxis:axis,yaxis:{title:compare?'Index':'Collisions'}});
        const names=[...new Set(groups.map(row=>row.category))];
        plot('history-chart',names.map(label=>trace(label,groups.filter(row=>row.category===label),'collisions')),
             {xaxis:axis,yaxis:{title:'Collisions'}});
        for (const [id,rows] of [['annual_totals',annual],['historical_comparison',groups]]) {
            const records=rows.map(row=>({...row,authority_filter:area,area:name,start_year:start,end_year:end}));
            download(id,records,false);
            document.querySelector('[data-download="'+id+'"]').disabled=!records.length;
        }
    }
    for (const id of ['first-year','last-year','history-type','compare-gb']) {
        element(id).addEventListener('change',()=>{
            if (Number(element('first-year').value)>Number(element('last-year').value))
                element(id==='first-year'?'last-year':'first-year').value=element(id).value;
            renderHistory();
        });
    }
    function render() {
        const note=(data.authority_notes || {})[authority.value];
        element('authority-selected').textContent=`Selected: ${authorityLabel(authority.value,authorityNames)}${note ? '. '+note : ''}`;
        renderHistory();
        const start=element('start').value;
        const end=element('end').value;
        if (!start || !end || start>end || start<data.start || end>data.end) {
            element('status').textContent='Choose a valid date range within the reporting window.';
            return;
        }
        const rows=selectRows(data,start,end,authority.value);
        element('status').textContent=rows.length?'First and last months may contain partial selected periods.':'No records match this selection.';
        const known=rows.filter(row=>row[4]!==null).length;
        const severe=rows.filter(row=>row[4]!==null && row[4]<=2).length;
        element('total').textContent=number(rows.length);
        element('share').textContent=known?`${(100*severe/known).toFixed(1)}%`:'Unavailable';
        element('mapped').textContent=number(rows.filter(row=>row[2]!==null).length);
        element('people').textContent=number(rows.reduce((sum,row)=>sum+(row[5]||0),0));
        const monthly=new Map();
        for (const row of rows) monthly.set(row[0].slice(0,7),(monthly.get(row[0].slice(0,7))||0)+1);
        const trend=[...monthly.entries()].sort();
        plot('trend-chart',[{x:trend.map(row=>row[0]),y:trend.map(row=>row[1]),type:'scatter',mode:'lines+markers',line:{color:'#1b7074'}}]);
        download('monthly_counts',trend.map(row=>({month:row[0],collisions:row[1]})));
        const timed=Array.from({length:7},()=>Array(24).fill(0));
        for (const row of rows) if (row[6]!==null && row[7]!==null) timed[row[6]-1][row[7]]++;
        plot('hour-chart',[{z:timed,x:Array.from({length:24},(_,i)=>i),y:['Mon','Tue','Wed','Thu','Fri','Sat','Sun'],type:'heatmap',colorscale:'Viridis'}]);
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
            z:concentrations.map(cell=>cell.count),histfunc:'sum',nbinsx:60,nbinsy:60,colorscale:'Viridis'}],
            {xaxis:{title:'Longitude'},yaxis:{title:'Latitude'}});
        plot('map-chart',[{x:selectedHotspots.map(row=>(row.grid_lon+.5)*.015),y:selectedHotspots.map(row=>(row.grid_lat+.5)*.01),
            mode:'markers',type:'scatter',text:selectedHotspots.map(row=>`Rank ${row.rank} · ${row.collisions} collisions`),
            marker:{size:selectedHotspots.map(row=>8+Math.sqrt(row.collisions)*2),color:selectedHotspots.map(row=>row.collisions),colorscale:'Viridis',showscale:true}}],
            {xaxis:{title:'Longitude'},yaxis:{title:'Latitude'}});
        table('hotspot-table',selectedHotspots,['rank','grid_lat','grid_lon','collisions']);
        download('hotspots',selectedHotspots);
        element('hotspot').replaceChildren();
        selectedHotspots.forEach((cell,index)=>{const option=document.createElement('option');option.value=index;option.textContent=`${cell.rank} · ${cell.grid_lat}, ${cell.grid_lon}`;element('hotspot').appendChild(option);});
        hotspotTrend(rows);
        const metricIndex=Number(element('condition').value);
        const conditions=summarizeRows(rows,metricIndex);
        plot('conditions-chart',[{x:conditions.map(row=>row.group),y:conditions.map(row=>row.collisions),type:'bar',marker:{color:'#1b7074'}}]);
        table('conditions-table',conditions,['group','collisions','severity_known','severe_or_fatal','ksi_share','ci_low','ci_high']);
        download('road_conditions',conditions);
        for (const kind of ['casualties','vehicles']) {
            const summary=supplementRows(data,kind,start,end,authority.value);
            table(`${kind}-table`,summary,kind==='casualties'?['category','records','fatal_casualties']:['category','records']);
            download(kind,summary);
        }
        const dimension=Number(element('statistic').value);
        const severity=summarizeRows(rows,dimension);
        const display=severityDisplay(severity,dimension,authorityNames);
        table('statistics-table',display.rows,display.columns);
        element('severity-note').textContent=`Shares and Wilson intervals use ${number(known)} collisions with known severity · ${number(rows.length-known)} excluded`;
        download('severity_intervals',severity);
        const adjusted=data.trends.filter(row=>authority.value==='Great Britain'?row.scope==='national':row.scope==='authority'&&row.region===authority.value);
        table('adjusted-table',adjusted,['region','status','rate_ratio','ci_low','ci_high','q_value','q_value_by','pearson_dispersion']);
        download('adjusted_changes',adjusted,false);
    }
    for (const id of ['authority','start','end','condition','statistic']) element(id).addEventListener('change',render);
    element('hotspot').addEventListener('change',()=>hotspotTrend(selectRows(data,element('start').value,element('end').value,authority.value)));
    for (const tab of document.querySelectorAll('[data-tab]')) tab.addEventListener('click',()=>{
        for (const button of document.querySelectorAll('[data-tab]')) button.setAttribute('aria-selected',String(button===tab));
        for (const page of document.querySelectorAll('section')) page.hidden=page.id!==tab.dataset.tab;
        element('recent-summary').hidden=tab.dataset.tab==='history';
        element('history-summary').hidden=tab.dataset.tab!=='history';
        renderHistory();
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
