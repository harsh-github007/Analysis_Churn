import {byId, grid, num, signed, stats, download} from './study.js';

const count = n => n.toLocaleString('en-US');
const rate = n => num(n)+'%';
const interval = d => signed(d.low)+' to '+signed(d.high)+' pp';
const x = value => 50+value*2.5; // Common −20 to +20 point axis
function band(kind,d) {
  return `<i class="${kind}" style="left:${x(d.low)}%;width:${x(d.high)-x(d.low)}%"></i>`;
}

function render(data) {
  const {scenarios,missing,recorded} = data;
  const select = byId('days');
  const forest = byId('forest');
  for (const s of scenarios) {
    select.add(new Option(s.days+' days',s.days));
    const row = document.createElement('button');
    row.className = 'cut';
    row.dataset.days = s.days;
    row.setAttribute('aria-label',`${s.days} days, gap ${signed(s.crude.estimate)} pp, 95% interval ${interval(s.crude)}, missing-date range ${interval(s.bounds)}`);
    row.innerHTML = `<span>${s.days}</span><span class="plot">${band('band',s.bounds)}${band('ci',s.crude)}
        <i class="point" style="left:${x(s.crude.estimate)}%"></i></span><span>${signed(s.crude.estimate)}</span>`;
    row.addEventListener('click',()=>update(s));
    forest.append(row);
  }
  function update(s) {
    select.value = s.days;
    for (const row of forest.children) row.setAttribute('aria-pressed',row.dataset.days===select.value);
    const {recent,older,crude,adjusted,bounds} = s;
    byId('results').innerHTML = stats([
      ['Recorded gap · '+s.days+' days',signed(crude.estimate)+' pp','95% interval '+interval(crude)],
      ['Recent transactions',rate(recent.rate),count(recent.events)+' flags in '+count(recent.n)+' records'],
      ['Older transactions',rate(older.rate),count(older.events)+' flags in '+count(older.n)+' records']
    ]);
    byId('interpretation').innerHTML = `<h3>With missing dates</h3>
      <strong>${interval(bounds)}</strong>
      <p>${count(missing.n)} customers have no transaction date. Assigning them to the two groups can reverse the sign of the gap at ${s.days} days.</p>
      <p>The band shows the full range of possible gaps. It assigns no probability to any value.</p>
      <hr><h3>After vintage adjustment</h3>
      <p>The gap for dated records becomes <b>${signed(adjusted.estimate)} pp</b> when both groups have the same mix of customer vintage values.</p>
      <p>95% interval &nbsp; ${interval(adjusted)}</p>`;
    const asRow = (label,d) => [label,count(d.n),count(d.events),rate(d.rate),rate(d.low)+' to '+rate(d.high)];
    byId('rates').innerHTML = grid(['Last transaction','Customers','Churn flags','Rate','95% interval'],[
      asRow('Within '+s.days+' days',recent),asRow('Over '+s.days+' days ago',older),
      asRow('Missing date',missing),asRow('All customers',data.total)
    ],'Customer groups',2);
    byId('selection').textContent = `${count(recorded.n)} customers have a transaction date. Their churn rate is ${rate(recorded.rate)}, compared with ${rate(missing.rate)} for customers without a date. The difference is ${signed(data.selection.estimate)} pp.`;
    const rows = s.strata.map(g=>[g.label,rate(g.weight),count(g.recent.n),rate(g.recent.rate),count(g.older.n),rate(g.older.rate),signed(g.gap.estimate)]);
    rows.push(['Adjusted rates','100%','—',rate(s.standardRecent),'—',rate(s.standardOlder),signed(adjusted.estimate)]);
    byId('strata').innerHTML = grid(['Vintage','Weight','Recent count','Recent rate','Older count','Older rate','Gap (pp)'],rows,'Churn by vintage',rows.length-1);
  }
  select.addEventListener('change',()=>update(scenarios[select.selectedIndex]));
  download(byId('export'),'churn-cutoffs',[
    ['reference_date','days','recent_n','recent_flags','older_n','older_flags','missing_n','missing_flags','crude_pp','crude_low95_pp','crude_high95_pp','adjusted_pp','adjusted_low95_pp','adjusted_high95_pp','full_crude_min_pp','full_crude_max_pp'],
    ...scenarios.map(s=>[data.reference,s.days,s.recent.n,s.recent.events,s.older.n,s.older.events,missing.n,missing.events,s.crude.estimate,s.crude.low,s.crude.high,s.adjusted.estimate,s.adjusted.low,s.adjusted.high,s.bounds.low,s.bounds.high])
  ]);
  update(scenarios.find(s=>s.days===data.defaultDays));
  byId('interactive').hidden = false;
}

fetch('reports/snapshot.json').then(response=>{
  if (!response.ok) throw new Error('Missing snapshot');
  return response.json();
}).then(render).catch(()=>{
  byId('results').textContent = 'The aggregate results could not load. Start the local server from the project directory and reload the page.';
});
