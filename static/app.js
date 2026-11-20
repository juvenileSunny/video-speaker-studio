"use strict";
const $ = id => document.getElementById(id);
let project = null, currentId = null, statusTimer = null, saveTimer = null;
let activeSegment = null, trackUrl = null, isSaving = false, savedTimestampChoice = null;
const mergeSelection = new Set();

function escapeHtml(s) { return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
function clock(seconds) { const ms=Math.max(0,Math.round(Number(seconds||0)*1000)); let rem=ms; const h=Math.floor(rem/3600000); rem%=3600000; const m=Math.floor(rem/60000); rem%=60000; const sec=Math.floor(rem/1000); return `${String(h).padStart(2,'0')}:${String(m).padStart(2,'0')}:${String(sec).padStart(2,'0')}.${String(rem%1000).padStart(3,'0')}`; }
function parseVideoTime(text, label) {
  const value=String(text??'').trim();
  if(!value)return null;
  if(/^\d+(?:\.\d{1,3})?$/.test(value))return Number(value);
  const parts=value.split(':');
  if((parts.length!==2 && parts.length!==3)||!parts.slice(0,-1).every(p=>/^\d+$/.test(p))||!/^\d{1,2}(?:\.\d{1,3})?$/.test(parts.at(-1)))throw new Error(`${label}: enter MM:SS or HH:MM:SS.mmm.`);
  const sec=Number(parts.at(-1)), mins=Number(parts.at(-2));
  if(sec>=60||(parts.length===3&&mins>=60))throw new Error(`${label}: seconds and minutes must be less than 60.`);
  return (parts.length===3?Number(parts[0])*3600:0)+mins*60+sec;
}
function validatedRange(startId,endId){
  const start=parseVideoTime($(startId).value,'Start time')??0;
  const end=parseVideoTime($(endId).value,'End time');
  if(end!==null&&end<=start)throw new Error('End time must be after start time.');
  const duration=Number(project?.duration_seconds);
  if(duration>0&&(start>=duration||(end!==null&&end>duration+0.15)))throw new Error(`The requested range exceeds video duration ${clock(duration)}.`);
  return {start_time:$(startId).value.trim(),end_time:$(endId).value.trim()};
}
function updateTranscriptionRangeDescription(){
  try{
    const r=validatedRange('transcribeStart','transcribeEnd');
    $('transcribeRangeLabel').textContent=(!r.start_time&&!r.end_time)?'Entire video selected.':`Selected: ${r.start_time||'00:00:00'} → ${r.end_time||'video end'} (original timeline)`;
    $('transcribeRangeLabel').style.color='';
  }catch(e){$('transcribeRangeLabel').textContent=e.message;$('transcribeRangeLabel').style.color='#ffc1c1';}
}
function applyVideoPlayhead(id){$(id).value=clock($('video').currentTime||0);updateTranscriptionRangeDescription();}
function timestampMode(){
  const video=$('includeVideoTime').checked, unix=$('includeUnixTime').checked;
  if(!video&&!unix)throw new Error('Select Video time, Unix milliseconds, or both for export.');
  return video&&unix?'both':(unix?'unix':'video');
}
function updateExportControls(){
  const subtitle=['srt','vtt'].includes($('format').value);
  if(subtitle){
    if(savedTimestampChoice===null)savedTimestampChoice=[$('includeVideoTime').checked,$('includeUnixTime').checked];
    $('includeVideoTime').checked=true;$('includeUnixTime').checked=false;
    $('includeVideoTime').disabled=true;$('includeUnixTime').disabled=true;
    $('granularity').value='segments';$('granularity').disabled=true;
    $('formatHint').textContent='SRT/VTT subtitles always use video time so captions stay synchronized.';
  }else{
    if(savedTimestampChoice!==null){[$('includeVideoTime').checked,$('includeUnixTime').checked]=savedTimestampChoice;savedTimestampChoice=null;}
    $('includeVideoTime').disabled=false;$('includeUnixTime').disabled=false;
    $('granularity').disabled=false;
    $('formatHint').textContent='Export only the selected timestamp columns; check both to include both.';
  }
}
function colorSpeaker(id) { const palette=['#75a9ff','#e6a2d8','#75d3b5','#edc57a','#ba9aff','#ef9a81','#9dcae9']; if(!id) return '#72819b'; let hash=0; for(const c of id) hash=((hash*31)+c.charCodeAt(0))>>>0; return palette[hash%palette.length]; }
function status(msg, kind='') { const box=$('statusBox'); if(!msg) { box.classList.add('hidden'); return; } box.className='status-box'+(kind?' '+kind:''); box.textContent=msg; }
async function requestJson(url, options={}) { const response=await fetch(url,options); const contentType=response.headers.get('content-type')||''; const body=contentType.includes('json')?await response.json():{}; if(!response.ok) throw new Error(body.error||`Request failed: ${response.status}`); return body; }
async function loadProject(id){
  const data=await requestJson(`/api/project/${encodeURIComponent(id)}`);
  project=data;currentId=id;mergeSelection.clear();localStorage.setItem('videoSpeakerStudioLastId',id);
  $('workspace').classList.remove('hidden');$('fileName').textContent=data.original_filename;
  $('duration').textContent=data.duration_seconds?clock(data.duration_seconds):'';
  const vid=$('video');vid.src=`/api/project/${encodeURIComponent(id)}/video`;vid.load();
  $('transcribeBtn').disabled=false;$('intro').classList.add('hidden');
  $('originIso').value=data.video_start_utc||'';$('originUnix').value='';
  const savedRange=data.transcription_range||{};
  $('transcribeStart').value=savedRange.start>0?clock(savedRange.start):'';
  $('transcribeEnd').value=savedRange.end!=null?clock(savedRange.end):'';
  updateTranscriptionRangeDescription();
  renderAll(); await refreshTrack();
}
async function uploadVideo(file) {
  if(!file)return; status(`Uploading ${file.name} to local workspace…`); $('transcribeBtn').disabled=true;
  try { const body=new FormData();body.append('video',file); const data=await requestJson('/api/upload',{method:'POST',body}); await loadProject(data.project_id);status('Video uploaded. Press Start transcription to detect speakers.','good'); }
  catch(error){status(error.message,'error');}
}
function updateDiarizationSettings(){ $('diarizeSettings').classList.toggle('hidden',!$('diarize').checked);$('transcribeBtn').textContent=$('diarize').checked?'Start transcription + speaker detection':'Start transcription (no speaker detection)'; }
async function startTranscription(){
  if(!currentId)return;
  try{
    const range=validatedRange('transcribeStart','transcribeEnd');
    const options={ model:$('model').value, device:$('device').value,language:$('language').value,diarize:$('diarize').checked,
      min_speakers:$('minSpeakers').value,max_speakers:$('maxSpeakers').value,...range};
    await requestJson(`/api/project/${currentId}/transcribe`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(options)});$('transcribeBtn').disabled=true;$('renderLink').innerHTML='';status('Transcribing… You can play the video while processing.');startPolling();}
  catch(error){status(error.message,'error');}
}
async function pollStatus(){
  if(!currentId)return;
  try{
    const result=await requestJson(`/api/project/${currentId}/status`);
    if(result.state==='processing'){status(result.message);return;}
    if(statusTimer){clearInterval(statusTimer);statusTimer=null;}
    $('transcribeBtn').disabled=false;
    if(result.state==='error'){status(result.message,'error');return;}
    if(result.state==='ready'){
       status(result.message,'good');
       if(result.download){$('renderLink').innerHTML=`<a class="render-link" href="${result.download}">↓ Download subtitled MP4</a>`;}
       else { const t=$('video').currentTime;await loadProject(currentId);$('video').currentTime=t; }
    }
  }catch(error){status(error.message,'error');}
}
function startPolling(){if(statusTimer)clearInterval(statusTimer);statusTimer=setInterval(pollStatus,1400);pollStatus();}
function speakerOptions(current) {
  const entries=Object.entries(project.speakers||{});
  return `<option value="" ${!current?'selected':''}>Unassigned</option>`+entries.map(([id,name])=>`<option value="${escapeHtml(id)}" ${id===current?'selected':''}>${escapeHtml(name)} (${escapeHtml(id)})</option>`).join('');
}
function renderSpeakers(){
  const ids=Object.keys(project.speakers||{});
  $('speakerNames').innerHTML=ids.length?ids.map(id=>`<div class="speaker-card"><div class="speaker-head"><span class="speaker-dot" style="background:${colorSpeaker(id)}"></span>${escapeHtml(id)}</div><input class="speaker-name" data-id="${escapeHtml(id)}" value="${escapeHtml(project.speakers[id])}" placeholder="Assign speaker name or number" aria-label="Name for ${escapeHtml(id)}"></div>`).join(''):'<span class="muted">No speakers detected yet. You can add speakers manually after transcription.</span>';
  const filtered=$('speakerFilter').value;
  $('speakerFilter').innerHTML='<option value="">All speakers</option><option value="__unassigned">Unassigned</option>'+ids.map(id=>`<option value="${escapeHtml(id)}">${escapeHtml(project.speakers[id])}</option>`).join('');
  $('speakerFilter').value=[...ids,'__unassigned',''].includes(filtered)?filtered:'';
}
function renderTranscript(){
  const entries=project.segments||[]; const term=$('search').value.toLocaleLowerCase().trim();const speaker=$('speakerFilter').value;
  const rows=entries.map((x,i)=>({...x, index:i})).filter(x=>(!term||(x.text||'').toLocaleLowerCase().includes(term)) && (!speaker || (speaker==='__unassigned'?!x.speaker_id:x.speaker_id===speaker)));
  const area=$('transcriptRows');
  area.innerHTML=rows.length?rows.map(r=>`<div class="transcript-row ${activeSegment===r.index?'active':''} ${mergeSelection.has(r.index)?'merge-selected':''}" data-index="${r.index}" style="--speaker-color:${colorSpeaker(r.speaker_id)}">
   <div class="row-meta"><label class="merge-checkbox" title="Select this dialogue line to merge"><input type="checkbox" class="merge-check" data-index="${r.index}" ${mergeSelection.has(r.index)?'checked':''} aria-label="Select dialogue line ${r.index+1}" /> Merge</label><span class="stamp" title="Jump to timestamp">▶ ${clock(r.start)} → ${clock(r.end)}</span><select class="speaker-select" data-index="${r.index}" aria-label="Speaker for line ${r.index+1}">${speakerOptions(r.speaker_id)}</select></div>
   <textarea rows="2" class="transcript-input" data-index="${r.index}" aria-label="Transcript line ${r.index+1}">${escapeHtml(r.text)}</textarea></div>`).join(''):`<div class="empty">${entries.length?'No rows match your filters.':'No transcript yet. Start transcription to generate speaker-attributed lines.'}</div>`;
  $('segmentStats').textContent=`${entries.length} transcript lines · ${Object.keys(project.speakers||{}).length} named speaker IDs`;
  updateMergeToolbar();
}
function renderAll(){if(!project)return;renderSpeakers();renderTranscript();}
function updateMergeToolbar(){
  const count=mergeSelection.size;
  $('mergeCount').textContent=`${count} selected`;
  $('mergeBtn').disabled=count<2;
  $('clearMerge').disabled=count===0;
}
async function mergeSelected(){
  if(mergeSelection.size<2)return;
  const indices=Array.from(mergeSelection).sort((a,b)=>a-b);
  if(indices.some((n,i)=>i>0&&n!==indices[i-1]+1)){
    status('Select consecutive transcript lines with no gaps. Clear the search/filter to see all lines.','error');return;
  }
  const speakers=new Set(indices.map(i=>project.segments[i]?.speaker_id));
  if(speakers.size!==1){status('These lines belong to different speakers. Correct speaker assignments first, then merge.','error');return;}
  $('mergeBtn').disabled=true;
  try{
    // Flush pending text and speaker edits before changing the segment count.
    while(isSaving)await new Promise(resolve=>setTimeout(resolve,40));
    await persist();
    const response=await requestJson(`/api/project/${currentId}/merge-segments`,{
      method:'POST', headers:{'Content-Type':'application/json'},body:JSON.stringify({indices})
    });
    project.segments=response.segments;
    mergeSelection.clear();activeSegment=null;renderTranscript();
    await refreshTrack();
    status(`Merged ${indices.length} dialogue lines into one. Review the combined text and punctuation.`, 'good');
  }catch(error){status(error.message,'error');}
  finally{updateMergeToolbar();}
}

function scheduleSave(){ $('saveStatus').textContent='Unsaved edits';clearTimeout(saveTimer);saveTimer=setTimeout(()=>persist(),850); }
function recordingStart(){
  const msText=$('originUnix').value.trim();
  if(msText){if(!/^-?\d+$/.test(msText)||!Number.isFinite(Number(msText)))throw new Error('Unix start must be an integer number of milliseconds.');
    const date=new Date(Number(msText));if(Number.isNaN(date.getTime()))throw new Error('Unix milliseconds out of range.');return date.toISOString();}
  return $('originIso').value.trim();
}
async function persist(){
  if(!project||!currentId)return;
  if(isSaving) { scheduleSave();return; }
  clearTimeout(saveTimer);isSaving=true;
  try{
    const origin=recordingStart();
    await requestJson(`/api/project/${currentId}/save`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({video_start_utc:origin,speakers:project.speakers,segments:project.segments})});
    project.video_start_utc=origin;$('saveStatus').textContent='Saved locally';if($('showCaptions').checked)refreshTrack();
  }catch(error){$('saveStatus').textContent='Save failed';status(error.message,'error');throw error;}
  finally{isSaving=false;}
}
function highlightActive(){
  if(!project||!project.segments)return;
  const t=$('video').currentTime; $('currentClock').textContent=clock(t);
  const idx=project.segments.findIndex(s=>t>=s.start&&t<s.end);
  if(idx===activeSegment)return;
  const previous=document.querySelector('.transcript-row.active');if(previous)previous.classList.remove('active');activeSegment=idx;
  const el=document.querySelector(`.transcript-row[data-index="${idx}"]`);
  if(el){el.classList.add('active');if($('follow').checked){ const view=$('transcriptRows');const position=view.scrollTop+el.getBoundingClientRect().top-view.getBoundingClientRect().top; if(position<view.scrollTop||position+el.offsetHeight>view.scrollTop+view.clientHeight){view.scrollTo({top:Math.max(0,position-view.clientHeight/3),behavior:'smooth'});} }}
}
async function refreshTrack(){
  const video=$('video');for(const child of Array.from(video.querySelectorAll('track')))child.remove();
  if(trackUrl){URL.revokeObjectURL(trackUrl);trackUrl=null;}
  if(!$('showCaptions').checked||!project?.segments?.length)return;
  const response=await fetch(`/api/project/${currentId}/export?format=vtt&timestamp=video&granularity=segments`);
  if(!response.ok)return;
  const vtt=await response.text();trackUrl=URL.createObjectURL(new Blob([vtt],{type:'text/vtt'}));
  const track=document.createElement('track');track.kind='subtitles';track.label='Speaker subtitles';track.srclang='en';track.src=trackUrl;video.appendChild(track);
  track.addEventListener('load',()=>{track.track.mode='showing';});
}
async function downloadTranscript(){
  if(!project)return;
  try{await persist();
    const format=$('format').value, timestamp=timestampMode(), granularity=$('granularity').value;
    const range=$('exportUseRange').checked?validatedRange('exportStart','exportEnd'):{};
    if(['srt','vtt'].includes(format)&&granularity==='words')throw new Error('SRT and VTT export speaker-turn captions. Select Speaker turns in Detail level.');
    const url=`/api/project/${currentId}/export?`+new URLSearchParams({format,timestamp,granularity,...range});
    const response=await fetch(url);
    if(!response.ok){const data=await response.json();throw new Error(data.error||'Export failed');}
    const blob=await response.blob();let name=`transcript_${granularity}.${format}`;
    const contentDisposition=response.headers.get('Content-Disposition')||'';
    const match=contentDisposition.match(/filename="([^"]+)"/);if(match)name=match[1];
    const href=URL.createObjectURL(blob);const link=document.createElement('a');link.href=href;link.download=name;document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(href),2500);
    status(`${name} downloaded.`, 'good');
  }catch(error){status(error.message,'error');}
}
async function renderVideo(style){
  if(!project?.segments?.length){status('Transcribe the video before making a subtitled MP4.','error');return;}
  try{await persist();await requestJson(`/api/project/${currentId}/render-video`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({style})});$('renderLink').innerHTML='';startPolling();}
  catch(error){status(error.message,'error');}
}
$('dropzone').addEventListener('click',()=> $('videoFile').click());
$('dropzone').addEventListener('keydown',e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();$('videoFile').click();}});
$('dropzone').addEventListener('dragover',e=>{e.preventDefault();$('dropzone').classList.add('drag-over');});
$('dropzone').addEventListener('dragleave',()=> $('dropzone').classList.remove('drag-over'));
$('dropzone').addEventListener('drop',e=>{e.preventDefault();$('dropzone').classList.remove('drag-over');uploadVideo(e.dataTransfer.files[0]);});
$('videoFile').addEventListener('change',e=>uploadVideo(e.target.files[0]));
$('diarize').addEventListener('change',updateDiarizationSettings); updateDiarizationSettings();
$('transcribeBtn').addEventListener('click',startTranscription);
for(const id of ['transcribeStart','transcribeEnd'])$(id).addEventListener('input',updateTranscriptionRangeDescription);
$('setTranscribeStart').addEventListener('click',()=>applyVideoPlayhead('transcribeStart'));
$('setTranscribeEnd').addEventListener('click',()=>applyVideoPlayhead('transcribeEnd'));
$('clearTranscribeRange').addEventListener('click',()=>{$('transcribeStart').value='';$('transcribeEnd').value='';updateTranscriptionRangeDescription();});
$('exportUseRange').addEventListener('change',()=>{$('exportRangeControls').classList.toggle('hidden',!$('exportUseRange').checked);});
$('copyTranscribeRange').addEventListener('click',()=>{$('exportStart').value=$('transcribeStart').value;$('exportEnd').value=$('transcribeEnd').value;});
$('setExportStart').addEventListener('click',()=>applyVideoPlayhead('exportStart'));
$('setExportEnd').addEventListener('click',()=>applyVideoPlayhead('exportEnd'));
$('saveBtn').addEventListener('click',()=>persist().then(()=>status('Edits saved locally.','good')).catch(()=>{}));
$('video').addEventListener('timeupdate',highlightActive);
$('jumpStart').addEventListener('click',()=>{$('video').currentTime=0;});
$('search').addEventListener('input',()=>{mergeSelection.clear();renderTranscript();});$('speakerFilter').addEventListener('change',()=>{mergeSelection.clear();renderTranscript();});
$('follow').addEventListener('change',highlightActive);
$('showCaptions').addEventListener('change',refreshTrack);
$('speakerNames').addEventListener('input',e=>{if(!e.target.matches('input.speaker-name'))return;const id=e.target.dataset.id;project.speakers[id]=e.target.value;scheduleSave();});
$('speakerNames').addEventListener('change',e=>{if(!e.target.matches('input.speaker-name'))return;renderSpeakers();renderTranscript();refreshTrack();});
$('addSpeaker').addEventListener('click',()=>{
  if(!project)return;const name=prompt('Name for new speaker (e.g., Speaker 3 or Alex):');if(!name?.trim())return;
  let i=1;while(Object.hasOwn(project.speakers,`MANUAL_${String(i).padStart(2,'0')}`))i++;
  project.speakers[`MANUAL_${String(i).padStart(2,'0')}`]=name.trim();renderAll();scheduleSave();
});
$('transcriptRows').addEventListener('click',e=>{
  if(e.target.closest('.speaker-select,.transcript-input,.merge-checkbox'))return;
  const row=e.target.closest('.transcript-row');if(!row)return;
  const seg=project.segments[Number(row.dataset.index)];$('video').currentTime=seg.start;$('video').play().catch(()=>{});
});
$('transcriptRows').addEventListener('change',e=>{
  if(!e.target.matches('input.merge-check'))return;
  const index=Number(e.target.dataset.index);
  if(e.target.checked)mergeSelection.add(index);else mergeSelection.delete(index);
  e.target.closest('.transcript-row').classList.toggle('merge-selected',e.target.checked);
  updateMergeToolbar();
});
$('mergeBtn').addEventListener('click',mergeSelected);
$('clearMerge').addEventListener('click',()=>{mergeSelection.clear();renderTranscript();});
$('transcriptRows').addEventListener('input',e=>{
  if(!e.target.matches('textarea.transcript-input'))return;
  const idx=Number(e.target.dataset.index);project.segments[idx].text=e.target.value;scheduleSave();
});
$('transcriptRows').addEventListener('change',e=>{
  if(!e.target.matches('select.speaker-select'))return;
  const idx=Number(e.target.dataset.index);project.segments[idx].speaker_id=e.target.value||null;scheduleSave();renderTranscript();refreshTrack();
});
$('originIso').addEventListener('input',()=>{if($('originIso').value.trim())$('originUnix').value='';scheduleSave();});
$('originUnix').addEventListener('input',()=>{if($('originUnix').value.trim())$('originIso').value='';scheduleSave();});
$('exportBtn').addEventListener('click',downloadTranscript);
$('muxBtn').addEventListener('click',()=>renderVideo('selectable'));
$('burnBtn').addEventListener('click',()=>renderVideo('burn'));
$('format').addEventListener('change',updateExportControls);
updateExportControls();
fetch('/api/version').then(r=>r.ok?r.json():null).then(d=>{if(d?.version)$('appVersion').textContent=`v${d.version}`;}).catch(()=>{});
(async()=>{const id=localStorage.getItem('videoSpeakerStudioLastId');if(!id)return;
 try{await loadProject(id);await pollStatus();}catch(e){localStorage.removeItem('videoSpeakerStudioLastId');}
})();
