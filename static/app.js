const $ = (id) => document.getElementById(id);
let devices = [];
let selectedHistory = [];
let socket;

function toast(message) {
  const el = $("toast"); el.textContent = message; el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), 2500);
}
function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}
function renderStats(list) {
  const online = list.filter(d => d.online);
  $("total").textContent = list.length;
  $("online").innerHTML = `${online.length}<small> devices</small>`;
  $("avg-temp").innerHTML = `${online.length ? (online.reduce((s,d)=>s+d.temperature,0)/online.length).toFixed(1) : "—"}<small>°C</small>`;
  const signal = online.length ? Math.round(online.reduce((s,d)=>s+d.signal,0)/online.length) : 0;
  $("avg-signal").innerHTML = `${signal}<small>%</small>`;
  $("signal-bar").style.width = signal + "%";
  $("nav-count").textContent = list.length;
  $("device-count").textContent = list.length;
  $("health-online").textContent = online.length;
  $("health-offline").textContent = list.length-online.length;
  $("health-score").textContent = list.length ? Math.round(online.length/list.length*100) : 0;
  $("health-caption").textContent = online.length === list.length ? "All devices are operating normally." : "Some devices need attention.";
}
function renderDevices() {
  const query = $("search").value.toLowerCase();
  const filter = $("filter").value;
  const filtered = devices.filter(d => (d.name.toLowerCase().includes(query) || d.id.toLowerCase().includes(query) || d.location.toLowerCase().includes(query))
    && (filter === "all" || (filter === "online" ? !!d.online : !d.online)));
  $("device-rows").innerHTML = filtered.map(d => `
    <tr><td><div class="device-name"><div class="device-icon">${d.kind.toLowerCase().includes("arduino")?"⌘":"⌁"}</div><div><b>${escapeHtml(d.name)}</b><small>${escapeHtml(d.id)} · ${escapeHtml(d.location)}</small></div></div></td>
    <td><span class="status-pill ${d.online?"online":"offline"}"><i></i>${d.online?"Online":"Offline"}</span></td>
    <td>${d.online?d.temperature.toFixed(1)+" °C":"—"}</td><td>${d.online?d.humidity.toFixed(1)+" %":"—"}</td>
    <td>${d.online?d.voltage.toFixed(2)+" V":"—"}</td><td><div class="signal-cell">${d.online?d.signal+"%":"—"}<span class="mini-track"><i style="width:${d.online?d.signal:0}%"></i></span></div></td>
    <td><button class="row-actions" title="Toggle online status" data-toggle="${d.id}">⋯</button></td></tr>`).join("") || `<tr><td colspan="7" class="loading">No matching devices found.</td></tr>`;
  $("table-summary").textContent = `Showing ${filtered.length} of ${devices.length} devices`;
  document.querySelectorAll("[data-toggle]").forEach(btn => btn.addEventListener("click", async () => {
    await fetch(`/api/devices/${btn.dataset.toggle}/toggle`, {method:"POST"}); toast("Device status updated");
  }));
}
function drawChart() {
  const canvas = $("chart"), ctx = canvas.getContext("2d");
  const width = canvas.clientWidth, height = 210, ratio = window.devicePixelRatio || 1;
  canvas.width = width*ratio; canvas.height = height*ratio; ctx.scale(ratio,ratio);
  ctx.clearRect(0,0,width,height);
  const values = selectedHistory.length ? selectedHistory.map(r=>r.temperature) : devices.filter(d=>d.online).map(d=>d.temperature);
  const data = values.length ? values : [22,23,24,23,25,24,26,25,24,26,25,27];
  const points = Array.from({length:24},(_,i)=> data[i % data.length] + (i>data.length ? Math.sin(i*.8)*.3 : 0));
  const min = Math.min(...points)-2, max = Math.max(...points)+2;
  const left=8,right=width-8,top=12,bottom=height-20;
  ctx.font="10px DM Sans";ctx.fillStyle="#a0a7b5";ctx.strokeStyle="#eef1f6";ctx.lineWidth=1;
  for(let i=0;i<4;i++){let y=top+(bottom-top)*i/3;ctx.beginPath();ctx.moveTo(left,y);ctx.lineTo(right,y);ctx.stroke();ctx.fillText((max-(max-min)*i/3).toFixed(0)+"°",left+2,y-4);}
  const xy=points.map((v,i)=>({x:left+(right-left)*i/(points.length-1),y:bottom-(v-min)/(max-min)*(bottom-top)}));
  const grad=ctx.createLinearGradient(0,top,0,bottom);grad.addColorStop(0,"rgba(111,99,237,.18)");grad.addColorStop(1,"rgba(111,99,237,0)");
  ctx.beginPath();xy.forEach((p,i)=>i?ctx.lineTo(p.x,p.y):ctx.moveTo(p.x,p.y));ctx.lineTo(right,bottom);ctx.lineTo(left,bottom);ctx.closePath();ctx.fillStyle=grad;ctx.fill();
  ctx.beginPath();xy.forEach((p,i)=>i?ctx.lineTo(p.x,p.y):ctx.moveTo(p.x,p.y));ctx.strokeStyle="#7163ed";ctx.lineWidth=2.5;ctx.lineJoin="round";ctx.stroke();
  const last=xy[xy.length-1];ctx.beginPath();ctx.arc(last.x,last.y,4,0,Math.PI*2);ctx.fillStyle="#7163ed";ctx.fill();ctx.strokeStyle="#fff";ctx.lineWidth=2;ctx.stroke();
}
async function load() {
  const res=await fetch("/api/devices"); devices=await res.json();renderStats(devices);renderDevices();drawChart();
}
function connectSocket() {
  const protocol=location.protocol==="https:"?"wss":"ws";
  socket=new WebSocket(`${protocol}://${location.host}/ws`);
  socket.onopen=()=>document.querySelector(".live-indicator").innerHTML='<i></i> Live connection';
  socket.onmessage=event=>{const data=JSON.parse(event.data);if(data.type==="devices"){devices=data.devices;renderStats(devices);renderDevices();drawChart();}};
  socket.onclose=()=>{document.querySelector(".live-indicator").textContent="Reconnecting…";setTimeout(connectSocket,2500);};
}
$("search").addEventListener("input",renderDevices);
$("filter").addEventListener("change",renderDevices);
$("add-device").addEventListener("click",()=>$("modal").classList.add("open"));
["close-modal","cancel-modal"].forEach(id=>$ (id).addEventListener("click",()=>$("modal").classList.remove("open")));
$("modal").addEventListener("click",e=>{if(e.target===$("modal"))$("modal").classList.remove("open");});
$("device-form").addEventListener("submit",async e=>{
  e.preventDefault();const form=new FormData(e.target);const payload=Object.fromEntries(form.entries());
  const res=await fetch("/api/devices",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
  if(!res.ok){toast("Could not create device");return;}
  $("modal").classList.remove("open");e.target.reset();toast("Device registered successfully");await load();
});
load().then(connectSocket).catch(()=>toast("Unable to connect to OpenDevice API"));
window.addEventListener("resize",drawChart);
