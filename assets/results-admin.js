// The dashboard supplies the roster. The server recomputes each automatic grade on save.
function autoGrade(score){
 return score==null?'':(c.grading||[]).find(rule=>score>=rule.min)?.grade||''
}
function resultMaker(){
 const roster=current()
 const rules=c.grading||[]
 work.innerHTML=`<section class="resultsHead">
 <div class="sectionTitle"><h2>Trial results</h2><a href="/status/#result" target="_blank">Player lookup ↗</a></div>
 <div id="resultCities"></div>
 <div class="resultCountBar"><div class="resultCounts" aria-live="polite"></div><button id="jumpResults">View players ↓</button></div>
 <p>Enter marks for players who completed their trials. Players check published results with their registered mobile number.</p>
 <div class="toolbar"><button id="importResults">Import Excel / CSV</button><button id="generate" class="secondary">Auto-grade scores</button>
 <a href="/api/result-template.xlsx" download="TCTH-results.xlsx">All cities Excel template ↓</a></div>
 </section>
 <details id="scale"><summary>Grade boundaries · ${rules.length?rules.length+' grades':'Not configured'}</summary>
 <p>Each grade starts at its minimum score and runs up to the next boundary. Include a grade starting at 0. Save the scale, then use Auto-grade scores to review changes. Manual grades stay unchanged.</p>
 <form id="ruleForm"><div id="ruleRows"></div><div class="toolbar"><button type="button" class="secondary" id="newRule">+ Boundary</button><button>Save boundaries</button></div>
 <p role="alert"></p></form></details>
 <section><div class="cols"><input id="filter" placeholder="Search ID, name, mobile, city or role" aria-label="Search for a player">
 <select id="resultFilter" aria-label="Result filter">${select(['All players','No result','Draft','Published'])}</select></div>
 ${commonFilters(roster)}
 <div class="sectionTitle filterSummary"><p id="resultTotal"></p><div class="resultButtons"><button class="secondary" id="clearFilters">Reset filters</button><button id="resultCSV">Export results CSV</button></div></div><div id="roster"></div></section>`
 $('#resultCities').append($('.cityPicker'))
 $('#jumpResults').onclick=()=>$('.filterSummary').scrollIntoView({block:'start'})
 function rule(x={}){
  const row=document.createElement('div')
  row.className='ruleRow'
  row.innerHTML=input('min','Minimum score',x.min,'number','min="0" max="100" step="0.01" required')+input('grade','Grade',x.grade,'text','maxlength="20" required')+'<button type="button" class="danger" aria-label="Remove boundary">×</button>'
  row.querySelector('button').onclick=()=>{row.remove();dirty=true}
  $('#ruleRows').append(row)
 }
 rules.forEach(rule)
 if(!rules.length)rule({min:0})
 $('#newRule').onclick=()=>{rule();dirty=true}
 $('#ruleForm').onsubmit=async e=>{
  e.preventDefault()
  const items=[...work.querySelectorAll('.ruleRow')].map(row=>({min:+row.querySelector('[name=min]').value,grade:row.querySelector('[name=grade]').value}))
  try{
   await request('grading',{version:c.version,rules:items})
   await load();toast('Grade boundaries saved')
  }catch(err){if($('#ruleForm'))$('#ruleForm [role=alert]').textContent=err.message}
 }
 let displayed=[]
 function renderRoster(){
  const status=resultState
  const term=$('#filter').value.toLowerCase().trim()
  const matches=rosterPredicate()
  const list=roster.filter(r=>matches(r)&&(!$('#resultFilter').selectedIndex||status(r)===$('#resultFilter').value)&&[r.name,r.player,r.phone,r.role,r.trials].join(' ').toLowerCase().includes(term))
  displayed=list
  $('.resultCounts').innerHTML=['Published','Draft','No result'].map(k=>'<span><b>'+list.filter(r=>status(r)===k).length+'</b> '+k+'</span>').join('')
  $('#jumpResults').textContent='View players ('+list.length+') ↓'
  $('#resultTotal').textContent=(selectedCity||'All cities')+' · '+list.length+' players shown'
  $('#generate').textContent='Auto-grade shown scores'
  $('#resultCSV').onclick=()=>exportReport('Trial-results-'+(selectedCity||'all'),[['Player ID','Name','Mobile','Role','Cities','Result status','Score','Grade'],...list.map(r=>[r.player,r.name,r.phone,r.role,r.trials,status(r),r.trial_result?.score,r.trial_result?.grade])])
  $('#roster').innerHTML=list.map(r=>{
   const t=r.trial_result
   return '<button class="resultRow"><span><b>'+esc(r.name)+'</b><small>'+esc(r.player)+' · '+esc(r.phone)+' · '+esc(r.trials)+' · '+esc(r.role)+'</small></span><span>'+(t?esc(t.grade||'Ungraded')+(t.score==null?'':' · '+t.score+'/100'):'Add result')+'</span><span class="badge '+(t?.published?'green':'')+'">'+status(r)+'</span></button>'
  }).join('')||'<p>No matching registrations.</p>'
  work.querySelectorAll('.resultRow').forEach((b,i)=>b.onclick=()=>{if(!dirty)singleResult(list[i]);else toast('Save grade boundaries first.')})
 }
 wireFilters(renderRoster)
 $('#importResults').onclick=()=>dirty?toast('Save grade boundaries first.'):importResults(selectedCity?displayed:roster)
 $('#generate').onclick=()=>{
  if(dirty)return toast('Save grade boundaries first.')
  if(!rules.length){$('#scale').open=true;$('#scale').scrollIntoView();return}
  const rows=displayed.filter(r=>r.trial_result?.score!=null&&!r.trial_result.manual).map(r=>({player:r.player,revision:r.revision,score:r.trial_result.score,manual:''}))
  if(!rows.length)return toast('No saved scores without manual grades.')
  resultDialog('Auto-grade scores','')
  previewResults(roster,rows)
 }
}
function resultDialog(title,body){
 const dlg=$('#record')
 dlg.innerHTML='<button class="close">Close</button><small>Result Maker</small><h2>'+esc(title)+'</h2><div id="resultBody">'+body+'</div><p id="recordError" role="alert"></p>'
 dlg.querySelector('.close').onclick=()=>dlg.close()
 dlg.showModal()
 dlg.scrollTop=0
}
function resultActions(allowDraft=true){
 return '<div class="resultActions">'+(allowDraft?'<button class="secondary" value="draft">Save draft</button>':'')+'<button value="publish">Publish results</button></div>'
}
async function saveResults(rows,publish){
 const buttons=$('#record').querySelectorAll('button')
 if(publish&&!confirm('Publish '+rows.length+' result(s) for lookup by registered mobile number?'))return
 if(!publish&&rows.some(item=>item.wasPublished)&&!confirm('Saving as draft will hide the published result. Continue?'))return
 buttons.forEach(b=>b.disabled=true)
 try{
  await request('results',{rows,publish,version:c.version})
  $('#record').close()
  await load()
  toast(publish?'Results published':'Draft saved')
 }catch(err){showError(err.message)}
 finally{buttons.forEach(b=>b.disabled=false)}
}
function singleResult(r){
 const t=r.trial_result
 resultDialog(r.name,'<p>'+esc(r.player)+' · '+esc(r.phone)+' · '+esc(r.trials)+' · '+esc(r.role)+'</p><form id="oneResult">'+
 input('score','Trial score out of 100',t?.score,'number','min="0" max="100" step="0.01"')+
 input('manual','Manual grade (optional)',t?.manual?t.grade:'','text','maxlength="20" placeholder="Leave blank to auto-grade"')+
 '<div class="paymentInfo" id="gradePreview" aria-live="polite"></div>'+
 '<p>Published results show the player’s name, score and grade. Saving as a draft removes the result from public lookup.</p>'+resultActions()+'</form>')
 const f=$('#oneResult')
 const value=()=>({player:r.player,revision:r.revision,score:f.elements.score.value===''?null:+f.elements.score.value,manual:f.elements.manual.value.trim(),wasPublished:t?.published})
 f.oninput=()=>{
  const item=value()
  $('#gradePreview').textContent=item.manual?'Manual grade · '+item.manual:'Automatic grade · '+(autoGrade(item.score)||(c.grading?.length?'Enter a score':'Set grade boundaries first'))
 }
 f.oninput()
 f.onsubmit=e=>{
  e.preventDefault()
  const row=value()
  if(row.score===null&&!row.manual)return showError('Enter a score or grade.')
  saveResults([row],e.submitter?.value==='publish')
 }
}
function importResults(roster){
 resultDialog('Import trial results',`<p>Use the first worksheet of an Excel file or a UTF-8 CSV. Maximum 3 MB and 5,000 rows.</p>
 <a href="/api/result-template.xlsx" download="TCTH-results.xlsx">Download all cities template ↓</a>
 <div class="paymentInfo"><strong>Player ID · Score · Grade</strong><p>Use a TCTH ID, its six digits or an original TCT- ID. Enter marks out of 100. A filled Grade overrides automatic grading. Leave both blank to skip a player.</p></div>
 <form id="uploadResults"><label>Choose file<input type="file" accept=".csv,.xlsx" required></label><button>Preview results</button></form>`)
 $('#uploadResults').onsubmit=async e=>{
  e.preventDefault()
  const file=e.target.querySelector('input').files[0]
  if(file.size>3000000)return showError('Choose a file under 3 MB.')
  const button=e.target.querySelector('button')
  button.disabled=true
  try{
   const data=await new Promise((resolve,reject)=>{
    const reader=new FileReader()
    reader.onload=()=>resolve(reader.result.split(',')[1])
    reader.onerror=()=>reject(Error('Could not read file.'))
    reader.readAsDataURL(file)
   })
   const res=await request('result-file',{data,format:file.name.split('.').pop().toLowerCase()})
   if(!e.target.isConnected)return
   const index=new Map(roster.map(r=>[r.player,r]))
   for(const item of res.rows){
    const r=index.get(item.player)
    if(!r)return showError('Row '+item.row+' · Player unavailable in this list. Check the ID and active filters.')
    item.revision=r.revision
   }
   previewResults(roster,res.rows)
  }catch(err){showError(err.message)}finally{button.disabled=false}
 }
}
function previewResults(roster,rows){
 const index=new Map(roster.map(r=>[r.player,r]))
 let missing=0,published=0
 const body=rows.map(row=>{
  const r=index.get(row.player)
  const grade=row.manual||autoGrade(row.score)
  if(!grade)missing++
  row.wasPublished=!!r.trial_result?.published
  if(row.wasPublished)published++
  return '<div><span>'+esc(r.name)+'<small>'+esc(row.player)+(row.wasPublished?' · Published':'')+'</small></span><strong>'+esc(row.score??'—')+' / '+esc(grade||'Ungraded')+'</strong></div>'
 }).join('')
 $('#recordError').textContent=''
 $('#resultBody').innerHTML='<p>'+rows.length+' results · '+published+' already published</p><div class="resultPreview">'+body+'</div>'+
 (missing?'<p>'+missing+' missing grades. Save scores as drafts and set grade boundaries before publishing.</p>':'')+
 (published?'<p>Publishing replaces existing results. Saving this batch as drafts hides its published results.</p>':'')+resultActions()
 $('#resultBody [value=publish]').disabled=!!missing
 $('#resultBody [value=draft]').onclick=()=>saveResults(rows,false)
 $('#resultBody [value=publish]').onclick=()=>saveResults(rows,true)
}
