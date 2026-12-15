export const byId = id => document.getElementById(id);
export const num = n => n.toLocaleString('en-US',{maximumFractionDigits:2,minimumFractionDigits:2});
export const signed = n => (n>0?'+':'')+num(n);
export const stats = rows => `<div class="readings">${rows.map(([name,value,info])=>
  `<div><span>${name}</span><b>${value}</b><small>${info}</small></div>`).join('')}</div>`;
export function grid(head,rows,label,highlight=-1) {
  return `<div class="datawrap" role="region" aria-label="${label}" tabindex="0"><table>
    <thead><tr>${head.map(h=>`<th scope="col">${h}</th>`).join('')}</tr></thead>
    <tbody>${rows.map((r,i)=>`<tr class="${i===highlight?'focus':''}">${r.map(v=>`<td>${v}</td>`).join('')}</tr>`).join('')}</tbody>
    </table></div>`;
}
export function download(button,name,rows) {
  button.disabled=false;
  button.onclick=()=>{
    const csv=rows.map(r=>r.map(v=>'"'+String(v??'').replaceAll('"','""')+'"').join(',')).join('\r\n');
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob(['\ufeff'+csv],{type:'text/csv;charset=utf-8'}));
    a.download=name+'.csv';
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  };
}
export function bar(label,n,max) {
  const start=50+50*Math.min(0,n)/max;
  return `<div class="barrow"><span>${label}</span><div class="track" style="--zero:50%"><i class="${n<0?'negative':''}" style="left:${start}%;width:${50*Math.abs(n)/max}%;background:var(--${n<0?'accent2':'green2'})"></i></div><b>${signed(n)}</b></div>`;
}
