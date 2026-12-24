const $=id=>document.getElementById(id);
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const unique=values=>[...new Set(values)];
const iconPaths={
  logo:'M12 2 22 7 12 12 2 7 Z M2 12 12 17 22 12 M2 17 12 22 22 17',
  tree:'M8 3h8v5H8z M12 8v4 M5 16v-4h14v4 M2 16h6v5H2z M16 16h6v5h-6z',
  layers:'M3 5h7v5H3z M14 14h7v5h-7z M10 7h8v4 M14 17H6v-4',
  panel:'M3 4h18v16H3z M9 4v16', search:'M16 16l5 5 M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0',
  help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M9 9a3 3 0 1 1 4 3q-1 .4-1 2 M12 17h.1',
  full:'M3 9V3h6 M15 3h6v6 M3 15v6h6 M15 21h6v-6', fit:'M3 8V3h5 M16 3h5v5 M3 16v5h5 M16 21h5v-5 M8 8h8v8H8z',
  folder:'M3 6V4h7l2 3h9v13H3z M3 10h18', file:'M5 3h10l4 4v14H5z M14 3v5h5 M9 12h6 M9 16h5',
  back:'M21 12H4l7-7 M4 12l7 7', close:'M5 5l14 14 M5 19 19 5', minus:'M5 12h14',plus:'M5 12h14 M12 5v14',
  ui:'M3 4h18v13H3z M12 17v4 M8 21h8 M3 8h18',
  dev:'M7 7l-5 5 5 5 M17 7l5 5-5 5 M14 4l-4 16',
  data:'M3 6a9 3.5 0 1 0 18 0 9 3.5 0 1 0-18 0 M3 6v12a9 3.5 0 0 0 18 0V6 M3 12a9 3.5 0 0 0 18 0',
  test:'M12 2 21 6v6c0 5-6 9-9 10-3-1-9-5-9-10V6z M8 12l3 3 5-6',
  deploy:'M12 2l10 5v10l-10 5-10-5V7z M2 7l10 5 10-5 M12 12v10 M7 5l10 5',
  maint:'M3 12h5l3-8 4 16 2-8h4',
  module:'M5 4h15v16H5V4 M3 8h5v3H3z M3 14h5v3H3z M12 9h4 M12 15h4',
  user:'M16 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M4 21a8 7 0 1 1 16 0',
  flow:'M4 5h16v14H4z M8 12h8 M13 9l3 3-3 3'
};
const icon=name=>'<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+(iconPaths[name]||iconPaths.module)+'"/></svg>';
for(const el of document.querySelectorAll('[data-icon]'))el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon));

const features=data.features, parts=features.flatMap(f=>f.parts);
const byID=list=>new Map(list.map(item=>[item.id,item]));
const part=byID(parts),feature=byID(features),owner=new Map();
for(const f of features)for(const p of f.parts)owner.set(p.id,f);
const isForward=l=>data.views.forward.includes(l.kind);
const isFlow=l=>isForward(l)||l.kind==='退回';
const isSupport=l=>data.views.support.includes(l.kind)||[l.from,l.to].some(id=>['部署','测试','维护'].includes(part.get(id).role));
const impact=data.impact;
const colors={预计修改:'#8cc5ff',如期修改:'#7cdfbf',实际修改:'#7cdfbf',计划外:'#ff949c',预计未动:'#b3bfcd',可能波及:'#ffc181',待核实:'#d4afff'};
let phase=impact?.preview?'planned':['actual','planned'].includes(location.hash.slice(1))?location.hash.slice(1):'diff';
function changed(f){
  if(!impact)return '';
  const id=f.id;
  if(phase==='planned')return impact.planned.includes(id)?'预计修改':'';
  if(impact.actual.includes(id)){
    if(phase==='actual'||!impact.compared)return '实际修改';
    return impact.matched.includes(id)?'如期修改':'计划外';
  }
  if(phase==='actual')return '';
  if(impact.uncertain.includes(id))return '待核实';
  if(impact.indirect.includes(id))return '可能波及';
  if(impact.untouched.includes(id))return '预计未动';
  return '';
}
function taskBar(){
  const visible=impact&&!technical();
  $('impact').hidden=!visible;
  $('canvas').classList.toggle('task',!!visible);
  if(!visible)return;
  $('task').textContent=impact.task;
  const tabs=[['planned','计划影响'],['actual','实际影响'],['diff','差异对照']];
  $('phases').innerHTML=tabs.slice(0,impact.preview?1:3).map(([id,label])=>
    '<button data-phase="'+id+'" aria-pressed="'+(phase===id)+'">'+label+'</button>').join('');
  const counts=features.map(changed);
  $('key').innerHTML=Object.entries(colors).filter(([k])=>counts.includes(k)).map(([k,c])=>
    '<span style="color:'+c+'">● '+k+' '+counts.filter(v=>v===k).length+'</span>').join('');
  if(phase==='diff'&&impact.issues.length)$('key').innerHTML+='<span style="color:#ff949c">范围或审批异常</span>';
  $('changed').textContent=phase==='planned'?'仅预计':'仅实改';
}
function evidence(f){
  if(!impact||phase==='planned')return '';
  const items=Object.hasOwn(impact.evidence,f.id)?impact.evidence[f.id]:[];
  const lines=items.map(v=>'<code>'+esc(v)+'</code>').join('');
  const hints=[impact.uncertain.includes(f.id)?'只有文件关联，需核对具体改动。':'',
    impact.indirect.includes(f.id)?'与直接改动的功能有技术关联，请复查。':'',
    impact.untouched.includes(f.id)?'计划涉及，未发现直接修改。':''].join('');
  return (phase==='diff'&&hints?'<p>'+hints+'</p>':'')+(lines?'<h3>本次命中位置</h3>'+lines:'');
}
const palette=['#8ad6f8','#a8bbfa','#bfa8fa','#85d8c5','#e9c58f','#a2c9dd'];
const categories=['flow','retry','use','support'];
const describe={flow:'执行顺序',retry:'退回重做',use:'调用或读写',support:'安装与验证'};
const category=l=>isForward(l)?'flow':l.kind==='退回'?'retry':isSupport(l)?'support':'use';
const uniqueGroups=unique(features.map(f=>f.group));
const stack=data.views.architecture;
const state={tab:'features',focus:null,mode:'all',only:false,query:'',role:''};
const viewport={x:0,y:0,z:1};
let graph,layout,current,drag,selected=null;
const mobile=matchMedia('(max-width:780px)');
const canvas=$('canvas');
const technical=()=>state.tab==='architecture';

function matches(f){
  return (!state.only||(phase==='planned'?impact.planned:impact.actual).includes(f.id))&&(!state.role||f.parts.some(p=>p.role===state.role))&&
   [f.name,f.group,f.id,f.purpose,...f.parts.flatMap(p=>[p.label,p.symbol,p.file,p.module])].join(' ').toLowerCase().includes(state.query);
}
function groupEdges(raw){
  const grouped=new Map();
  for(const e of raw){
    if(e.from===e.to)continue;
    const key=JSON.stringify([e.from,e.to,e.type]);
    if(!grouped.has(key))grouped.set(key,{from:e.from,to:e.to,type:e.type,links:[]});
    grouped.get(key).links.push(e.link);
  }
  return Array.from(grouped.values(),e=>{
    const kinds=unique(e.links.map(l=>l.kind));
    const first=e.links[0];
    const condition=e.links.length===1&&isFlow(first)&&Array.from(first.evidence).length<=6&&
      (first.kind==='退回'||first.kind==='通过'||(first.kind==='下一步'&&owner.get(first.from)!==owner.get(first.to)));
    const label=condition?first.evidence:kinds.join(' / ');
    e.text=Array.from(label).length>6?kinds.length>1?'多项关联':Array.from(label).slice(0,5).join('')+'…':label;
    return e;
  });
}
function segment(l,from=l.from,to=l.to,type=category(l)){return {from,to,type,link:l}}

function systemGraph(){
  const nodes=stack.nodes.map((s,i)=>{
    const items=s.parts.map(id=>part.get(id)), labels=unique(items.map(p=>p.label));
    const gap=s.id==='data'&&!items.some(p=>p.role==='数据库')&&!labels.some(t=>t.includes('无数据库'));
    return {id:s.id,title:s.title,tag:labels.length?items.length+' 处依据':'待盘点',
      copy:labels.slice(0,2).join('  /  ')||'尚无已登记的技术依据',items,
      note:gap?'未登记数据库，不能据此推断是否使用数据库。':'',
      glyph:s.id,accent:items.length?palette[i]:'#7e8996',kind:'tech'};
  });
  const edges=stack.edges.map(e=>segment(data.links[e.index],e.from,e.to,'use'));
  return {nodes,rows:rowsOf(nodes),edges:groupEdges(edges)};
}

function featureGraph(){
  const included=features.filter(matches);
  const ids=new Set(included.map(f=>f.id));
  const links=data.links.filter(l=>owner.get(l.from)!==owner.get(l.to)&&ids.has(owner.get(l.from).id)&&ids.has(owner.get(l.to).id));
  const forward=links.filter(isForward);
  // Follow explicit hand-offs. Unconnected features never acquire an arrow from layout.
  const ordered=[],seen=new Set();
  function visit(f){
    if(seen.has(f))return;
    seen.add(f);ordered.push(f);
    for(const edge of forward)if(owner.get(edge.from)===f)visit(owner.get(edge.to));
  }
  const starts=forward.map(l=>owner.get(l.from)).filter(f=>!forward.some(l=>owner.get(l.to)===f));
  starts.forEach(visit);
  forward.forEach(l=>visit(owner.get(l.from)));
  const mainCount=ordered.length;
  included.forEach(visit);
  const nodes=ordered.map((f,i)=>({
    id:f.id,f,title:f.name,copy:f.purpose,items:f.parts,kind:'feature',tag:f.group,
    glyph:i<mainCount?'flow':'module',accent:palette[(uniqueGroups.indexOf(f.group)+1)%palette.length],
    status:changed(f)
  }));
  const raw=links.filter(l=>state.mode==='all'?l.kind!=='退回':state.mode==='flow'?isFlow(l):!isFlow(l))
    .map(l=>segment(l,owner.get(l.from).id,owner.get(l.to).id));
  const rows=[...rowsOf(nodes.slice(0,mainCount)),...rowsOf(nodes.slice(mainCount))];
  return {nodes,rows,edges:groupEdges(raw)};
}

function partNode(p,index){
  const f=owner.get(p.id);
  const user=p.role==='用户',ext=f!==state.focus;
  const copy=p.symbol||p.file.split('/').pop();
  return {id:p.id,f,items:[p],kind:'part',title:p.label,copy,
    accent:ext?palette[2]:user?palette[4]:palette[0],glyph:user?'user':p.role==='文件'?'file':'module',
    tag:ext?f.name:p.role,number:index};
}

function detailGraph(){
  const f=state.focus,flow=state.mode==='flow';
  const edges=data.links.filter(l=>(owner.get(l.from)===f||owner.get(l.to)===f)&&
    (flow?isFlow(l):state.mode==='support'?!isFlow(l)&&isSupport(l):!isFlow(l)&&!isSupport(l)));
  // Keep the local lifecycle readable. Transitions to other features live
  // on the exact step that transfers control, including conditional retries.
  const present=new Set(edges.flatMap(l=>[l.from,l.to]).filter(id=>!flow||owner.get(id)===f));
  const rows=[],used=new Set();
  const routes=data.views.steps[features.indexOf(f)];
  if(flow){
    for(const path of routes){
      const levels=path.rows;
      const grouped=levels.map((level,i)=>level.map(id=>{
        used.add(id);
        const node=partNode(part.get(id),String(i+1).padStart(2,'0'));
        const arrival=edges.filter(l=>isForward(l)&&l.to===id&&owner.get(l.from)===f);
        node.copy=arrival.length===1?arrival[0].evidence:arrival.length?'按连线标注的条件进入此步骤':'从这里开始';
        return node;
      }));
      if(grouped.every(level=>level.length===1))rows.push(...rowsOf(grouped.flat(),3,true));
      else rows.push(...grouped);
    }
  }
  const extra=[...present].filter(id=>!used.has(id)).map(id=>partNode(part.get(id)));
  const fallback=flow&&!present.size;
  if(fallback)extra.push(...f.parts.map(p=>partNode(p)));
  rows.push(...rowsOf(extra));
  if(flow)for(const n of rows.flat()){
    n.transitions=edges.filter(l=>(l.from===n.id||l.to===n.id)&&owner.get(l.from)!==owner.get(l.to));
    const prior=n.transitions.find(l=>isForward(l)&&l.to===n.id);
    if(prior&&n.number==='01')n.copy='接续「'+owner.get(prior.from).name+'」 · '+prior.evidence;
    const next=n.transitions.filter(l=>l.from===n.id);
    if(next.length>1)n.exit='查看 '+next.length+' 条去向';
    else if(next.length)n.exit=(isForward(next[0])?'转到':'退回')+'「'+owner.get(next[0].to).name+'」';
  }
  return {nodes:rows.flat(),rows,edges:groupEdges(edges.map(l=>segment(l))),
    note:fallback?'尚未登记执行顺序，以下仅展示组成部分。':flow&&routes.some(r=>!r.rows.length)?'流程存在环路，起点待核实。':''};
}

function outline(){
  const list=$('outline');
  if(technical()){
    list.innerHTML='<details open><summary>技术组成</summary>'+graph.nodes.map((n,i)=>
      '<button data-select="'+i+'" style="--accent:'+(colors[n.status]||n.accent)+'">'+icon(n.glyph)+esc(n.title)+'</button>').join('')+'</details>';
    return;
  }
  const folded=new Set(Array.from(list.querySelectorAll('details:not([open])'),d=>d.dataset.group));
  list.innerHTML=uniqueGroups.map((g,i)=>{
    const items=features.filter(f=>f.group===g&&matches(f));
    if(!items.length)return '';
    return '<details data-group="'+i+'" '+(folded.has(String(i))&&!state.query?'':'open')+'><summary>'+esc(g)+'</summary>'+
      items.map(f=>'<button data-feature="'+features.indexOf(f)+'" style="--accent:'+palette[(i+1)%palette.length]+'" aria-pressed="'+(state.focus===f)+'">'+
        icon('module')+esc(f.name)+'</button>').join('')+'</details>';
  }).join('')||'<p>没有匹配的功能</p>';
}

function toolbar(){
  taskBar();
  for(const tab of ['features','architecture'])$(tab).setAttribute('aria-pressed',String(tab===state.tab));
  $('workspace').querySelector('.filters').hidden=technical();
  $('role').value=state.role;
  $('search').value=state.query;
  $('search').placeholder=technical()?'查技术、组件或文件':'查功能、文件或函数';
  $('changed').setAttribute('aria-pressed',String(state.only));
  $('crumb').innerHTML=technical()?icon('layers')+'<b>项目架构</b>':state.focus?
    '<button data-home>'+icon('back')+'功能全景</button> / <b>'+esc(state.focus.name)+'</b>':icon('tree')+'<b>功能全景</b>';
  const choices=technical()?[]:state.focus?[['flow','流程'],['use','依赖'],['support','测试与部署'],['code','代码']]:
    [['all','综合'],['flow','流程'],['use','依赖']];
  $('modes').hidden=!choices.length;
  $('modes').innerHTML=choices.map(([k,label])=>'<button data-mode="'+k+'" aria-pressed="'+(k===state.mode)+'">'+label+'</button>').join('');
}

function paint(){
  const defs=categories.map(t=>'<marker id="arrow-'+t+'" markerWidth="10" markerHeight="10" refX="9" refY="5" orient="auto" markerUnits="userSpaceOnUse"><path fill="var(--'+t+')" d="M0 0L10 5L0 10L2 5Z"/></marker>').join('');
  $('wires').innerHTML='<defs>'+defs+'</defs>'+layout.edges.map((e,i)=>{
    const {x,y,width,path}=e.route,d=linePath(path);
    return '<g class="wire" data-edge="'+i+'" style="--ink:var(--'+e.type+')" tabindex="0" role="button" aria-label="'+esc(edgeText(e))+'">'+
      '<path class="'+e.type+'" d="'+d+'" marker-end="url(#arrow-'+e.type+')"/><path class="track" d="'+d+'"/>'+
      '<rect x="'+(x-width/2)+'" y="'+(y-12)+'" width="'+width+'" height="24" rx="6"/><text x="'+x+'" y="'+y+'">'+esc(e.text)+'</text></g>';
  }).join('');
  $('nodes').innerHTML=graph.nodes.map((n,i)=>{
    const {x,y}=layout.positions.get(n.id);
    return '<button class="node '+(n.kind==='part'?'sub ':'')+(n.status?'changed':'')+'" data-select="'+i+'" style="--accent:'+(colors[n.status]||n.accent)+
      ';left:'+(x-W/2)+'px;top:'+(y-H/2)+'px;width:'+W+'px;height:'+H+'px" aria-label="'+esc(n.title)+'">'+
      '<span class="node-top">'+icon(n.glyph)+'<strong>'+esc(n.title)+'</strong><small>'+esc(n.number||'')+'</small></span>'+
      '<span class="node-copy">'+esc(n.copy)+'</span><span class="node-bottom"><span>'+esc(n.status||n.tag)+'</span>'+
      '<span class="go" '+(n.kind==='feature'?'data-feature="'+features.indexOf(n.f)+'"':'')+'>'+
      (n.kind==='feature'?'展开流程 ↗':n.kind==='tech'?'技术详情 ›':n.exit?esc(n.exit)+' ›':'查看依据 ›')+'</span></span></button>';
  }).join('');
  $('legend').innerHTML=categories.filter(t=>layout.edges.some(e=>e.type===t)).map(t=>'<span><i class="'+(t==='flow'?'':'dashed')+'" style="--ink:var(--'+t+')"></i>'+esc(technical()?'技术关联':describe[t])+'</span>').join('');
  $('stats').textContent=graph.note||graph.nodes.length+' 个节点　/　'+layout.edges.length+' 组关系';
  $('empty').hidden=!!graph.nodes.length;
  $('empty').textContent=state.focus?'此功能没有登记这类关系，可切换到代码查看全部组成。':'没有匹配结果，试试其他关键词或职责。';
}
function transform(){
  const {x,y,z}=viewport;
  $('scene').style.transform='translate('+x+'px,'+y+'px) scale('+z+')';
  $('percent').textContent=Math.round(z*100)+'%';
  canvas.style.backgroundPosition=x+'px '+y+'px';
  canvas.style.backgroundSize=21*Math.max(.65,z)+'px '+21*Math.max(.65,z)+'px';
}
function fit(initial=false){
  if(!layout)return;
  const {left,top,right,bottom}=layout;
  const width=canvas.clientWidth,height=canvas.clientHeight;
  const padding=mobile.matches?16:34;
  const usable=height-(mobile.matches?90:64);
  const whole=Math.min(1.2,(width-2*padding)/Math.max(right-left,1),(usable-56)/Math.max(bottom-top,1));
  const z=initial===true?Math.max(.78,whole):Math.max(.05,whole);
  Object.assign(viewport,{z,x:Math.max(padding-left*z,width/2-mid(left,right)*z),y:Math.max(38-top*z,usable/2+6-mid(top,bottom)*z)});
  transform();
}
function zoom(value,x=canvas.clientWidth/2,y=canvas.clientHeight/2){
  const z=Math.max(.05,Math.min(value,3)),ratio=z/viewport.z;
  Object.assign(viewport,{x:x-(x-viewport.x)*ratio,y:y-(y-viewport.y)*ratio,z});
  transform();
}
function draw(){
  closePanel();
  graph=technical()?systemGraph():state.focus?detailGraph():featureGraph();
  if(technical()&&state.query){
    const matching=graph.nodes.filter(n=>[n.title,...n.items.flatMap(p=>[p.label,p.file,p.symbol])].join(' ').toLowerCase().includes(state.query));
    graph.nodes=matching;
    graph.rows=rowsOf(matching);
  }
  if(canvas.clientWidth<840&&graph.nodes.length>1){
    const sorted=graph.nodes.map(n=>{delete n.col;return n});
    graph.rows=rowsOf(sorted,canvas.clientWidth<570?1:2,state.mode==='flow'&&!!state.focus);
  }
  current=byID(graph.nodes);
  layout=wirePlan(graph.rows,graph.edges);
  toolbar();outline();paint();fit(true);
}
function transitionButton(n,link){
  const out=n.id===link.from;
  const other=part.get(out?link.to:link.from);
  const prefix=(link.kind==='退回'?(out?'退回到':'退回自'):(out?'转到':'来自'));
  return '<button data-jump="'+parts.indexOf(other)+'">'+prefix+'「'+esc(owner.get(other.id).name)+'」 · '+esc(other.label)+' ↗</button><small>'+esc(link.evidence)+'</small>';
}
function openNode(index){
  const n=graph.nodes[index];
  if(!n)return;
  const related=layout.edges.filter(e=>e.from===n.id||e.to===n.id);
  const enter=n.kind==='feature'?'<button class="primary" data-feature="'+features.indexOf(n.f)+'">展开执行流程 →</button>':'';
  const locations=n.items.map(p=>'<details '+(n.items.length===1?'open':'')+'><summary>'+esc(p.label)+'</summary>'+locationText(p)+'</details>').join('');
  const ref=n.kind==='tech'?unique(n.items.map(p=>owner.get(p.id))).map(f=>'<button data-feature="'+features.indexOf(f)+'">'+esc(f.name)+' ↗</button>').join(''):'';
  const cross=n.kind==='part'&&n.f!==state.focus?'<button class="primary" data-feature="'+features.indexOf(n.f)+'">进入「'+esc(n.f.name)+'」 →</button>':'';
  panel(n.title,'<small>'+esc(n.tag)+'</small><p>'+esc(n.copy)+'</p>'+enter+cross+
    (n.status?'<p class="hint">'+esc(n.status)+'</p>':'')+(n.kind==='feature'?evidence(n.f):'')+(n.note?'<p>'+esc(n.note)+'</p>':'')+
    (n.transitions?.length?'<h3>与其他功能的交接</h3>'+n.transitions.map(l=>transitionButton(n,l)).join(''):'')+
    (related.length?'<h3>直接关联</h3>'+related.map(e=>'<button data-edge="'+layout.edges.indexOf(e)+'">'+esc(edgeText(e))+'</button>').join(''):'')+
    (ref?'<h3>对应功能</h3>'+ref:'')+
    (locations?'<h3>文件与代码位置</h3>'+locations:''));
  selected={node:index};positionPanel(layout.positions.get(n.id));highlight(selected);
}
function locationText(p){
  const shared=features.filter(f=>f!==owner.get(p.id)&&f.parts.some(item=>item.file===p.file));
  return '<small>'+esc([owner.get(p.id).name,p.role,p.module].filter(Boolean).join(' · '))+'</small><code>'+esc(p.file)+
    (p.lines?':'+unique(p.lines).join('–'):' · 仅定位到文件')+'</code>'+
    (p.symbol?'<p>'+esc(p.symbol)+'</p>':'')+
    (shared.length?'<small>共用此文件的功能有 '+esc(shared.map(o=>o.name).join('、'))+'</small>':'');
}
function edgeText(e){return current.get(e.from).title+' — '+e.text+' → '+current.get(e.to).title}
function openEdge(index){
  const e=layout.edges[index];
  const meanings={flow:'这是执行顺序。满足标出的条件后，才能走到箭头所指的步骤。',retry:'遇到标出的情况时，返回箭头所指的步骤重新处理。',
    use:'这是使用关系。箭头从发起方指向被用到的程序或数据，不代表两项功能的执行顺序。',support:'这是安装、启动或检查关系。箭头指向被安装、启动或检查的对象。'};
  const meaning=technical()?'箭头从执行动作的组件指向作用对象。连线描述技术关联，不表示项目阶段的先后顺序。':meanings[e.type];
  panel(edgeText(e),'<p>'+meaning+'</p>'+e.links.map(l=>{
    const a=part.get(l.from),b=part.get(l.to);
    return '<div class="line"><strong>'+esc(a.label)+' — '+esc(l.kind)+' → '+esc(b.label)+'</strong><p>'+esc(l.evidence)+'</p>'+
      [a,b].map(p=>'<details><summary>'+esc(p.label)+'</summary>'+locationText(p)+'</details>').join('')+'</div>';
  }).join('')+[e.from,e.to].map(id=>'<button data-select="'+graph.nodes.indexOf(current.get(id))+'">查看「'+esc(current.get(id).title)+'」</button>').join(''));
  selected={edge:index};positionPanel(e.route);highlight(selected);
}
function highlight(target){
  const lit=new Set(),edges=new Set();
  if(target){
    const id=target.node==null?null:graph.nodes[target.node].id;
    if(id!==null)lit.add(id);
    layout.edges.forEach((e,i)=>{
      if(i===target.edge||e.from===id||e.to===id){lit.add(e.from);lit.add(e.to);edges.add(i)}
    });
  }
  for(const b of $('nodes').children){
    const i=+b.dataset.select;
    b.classList.toggle('dim',!!target&&!lit.has(graph.nodes[i].id));
    b.classList.toggle('lit',target?.node===i||target?.edge!=null&&lit.has(graph.nodes[i].id));
  }
  for(const g of $('wires').querySelectorAll('g')){
    g.classList.toggle('dim',!!target&&!edges.has(+g.dataset.edge));
    g.classList.toggle('lit',edges.has(+g.dataset.edge));
  }
}
function positionPanel(point){
  // Open on the opposite side so that the target stays clickable.
  const x=viewport.x+point.x*viewport.z;
  $('inspector').classList.toggle('left',x>canvas.clientWidth/2);
}
function panel(title,html,wide=false){
  $('inspector').classList.remove('left');
  if(mobile.matches)$('side').hidden=true;
  $('tip').hidden=true;
  $('details').innerHTML='<h2>'+esc(title)+'</h2>'+html;
  $('inspector').hidden=false;
  $('inspector').classList.toggle('wide',wide);
  $('inspector').scrollTop=0;
}
function closePanel(){
  $('inspector').hidden=$('tip').hidden=true;
  selected=null;
  if(graph)highlight(null);
}
function codeList(){
  const f=state.focus;
  panel(f.name+' · 代码位置',unique(f.parts.map(p=>p.role)).map(r=>'<h3>'+esc(r)+'</h3>'+
    f.parts.filter(p=>p.role===r).map(p=>'<div class="line"><b>'+esc(p.label)+'</b>'+locationText(p)+'</div>').join('')).join(''));
}
function home(tab=state.tab){
  if(mobile.matches)$('side').hidden=true;
  Object.assign(state,{tab,focus:null,mode:'all',query:'',role:'',only:false});
  draw();
}
function focusFeature(index){
  const f=features[index];
  if(!f)return;
  if(mobile.matches)$('side').hidden=true;
  Object.assign(state,{tab:'features',focus:f,mode:'flow',query:'',role:'',only:false});
  draw();
}
function back(){
  if(!$('inspector').hidden)return closePanel();
  if(state.focus||state.mode!=='all'||state.query||state.role||state.only)home();
}
function guide(){
  panel('读图说明',
    (impact?'<h3>任务影响</h3><p>计划按预计功能标出。实际只标出直接命中的功能。对照时，计划外表示没有预期到的功能，是否越界另看报告。待核实和可能波及不能算作已改。点功能看修改位置，原表示修改前的行号。架构视图展示项目整体。</p>':'')+
    '<h3>功能地图</h3><p>每个框代表一个功能。综合图显示前进步骤和跨功能使用关系。选择“流程”可查看退回路径，选择“依赖”只看使用关系。点框看摘要，点“展开流程”看内部步骤。点步骤查看跨功能的交接、退回条件及具体代码。</p>'+
    '<h3>项目架构</h3><p>按实际职责汇总开发、界面、存储、测试、部署和维护。点节点查技术依据与对应功能。未登记代表证据不足，不能据此断言没有使用。</p>'+
    '<h3>怎样读线</h3><p>实线按箭头推进。通过表示有前提，可选表示允许跳过，并行允许同时做，汇合需等待各分支。橙色虚线表示退回。其他虚线指向使用或检查的对象。读和写都指向数据。</p>'+
    '<p>点连线查看具体动作和依据。图上位置、并排、没有连线本身均不表示先后、并行或独立。</p>'+
    '<h3>画布操作</h3><p>拖动平移，滚轮缩放。双击功能展开，双击空白适应画布。按 / 搜索，F 适应画布，Esc 关闭详情或返回。</p>');
}

let ignoreClick=false;
canvas.addEventListener('wheel',event=>{
  event.preventDefault();
  const r=canvas.getBoundingClientRect();
  zoom(viewport.z*Math.exp(-Math.sign(event.deltaY)*.13),event.clientX-r.left,event.clientY-r.top);
},{passive:false});
canvas.onpointerdown=e=>{
  if(e.button!==0)return;
  ignoreClick=false;
  drag={id:e.pointerId,x:e.clientX,y:e.clientY,left:viewport.x,top:viewport.y};
};
canvas.onpointermove=e=>{
  if(!drag||drag.id!==e.pointerId)return;
  const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
  if(!ignoreClick&&Math.hypot(dx,dy)<4)return;
  ignoreClick=true;
  canvas.setPointerCapture(e.pointerId);
  canvas.classList.add('drag');$('tip').hidden=true;
  viewport.x=drag.left+dx;viewport.y=drag.top+dy;transform();
};
function endDrag(){drag=null;canvas.classList.remove('drag')}
window.addEventListener('pointerup',endDrag);
window.addEventListener('pointercancel',endDrag);
canvas.onpointerover=e=>{
  if(drag||e.pointerType==='touch')return;
  const item=e.target.closest('[data-edge],[data-select]');
  if(!item)return;
  const i=item.dataset.edge;
  highlight(i!=null?{edge:+i}:{node:+item.dataset.select});
  if(i!=null){
    const t=$('tip'),b=canvas.getBoundingClientRect(),l=layout.edges[i];
    t.textContent=l.links.map(k=>part.get(k.from).label+' — '+k.kind+' → '+part.get(k.to).label+'\n'+k.evidence).join('\n');
    t.hidden=false;
    t.style.left=Math.max(6,Math.min(e.clientX-b.left+12,b.width-t.offsetWidth-10))+'px';
    t.style.top=Math.max(6,Math.min(e.clientY-b.top+16,b.height-t.offsetHeight-10))+'px';
  }
};
canvas.onpointerout=e=>{
  if(e.target.closest('[data-edge],[data-select]')){$('tip').hidden=true;highlight(selected)}
};
document.addEventListener('click',e=>{
  if(ignoreClick&&canvas.contains(e.target)){ignoreClick=false;return}
  const b=e.target.closest('[data-jump],[data-feature],[data-select],[data-edge],[data-mode],[data-home]');
  if(!b){if(canvas.contains(e.target))closePanel();return}
  const d=b.dataset;
  if(d.jump!=null){
    const p=parts[+d.jump];
    focusFeature(features.indexOf(owner.get(p.id)));
    const i=graph.nodes.findIndex(n=>n.id===p.id);
    if(i>=0){
      const pos=layout.positions.get(p.id);
      const x=viewport.x+pos.x*viewport.z,y=viewport.y+pos.y*viewport.z;
      const bounds=(v,span,pad)=>Math.max(pad,Math.min(v,span-pad))-v;
      viewport.x+=bounds(x,canvas.clientWidth,W/2*viewport.z+18);
      viewport.y+=bounds(y,canvas.clientHeight-78,H/2*viewport.z+24);
      transform();openNode(i);
    }
  }
  else if(d.feature!=null)focusFeature(+d.feature);
  else if(d.select!=null)openNode(+d.select);
  else if(d.edge!=null)openEdge(+d.edge);
  else if(d.home!=null)home();
  else if(d.mode==='code')codeList();
  else {state.mode=d.mode;draw()}
});
canvas.ondblclick=e=>{
  const item=e.target.closest('[data-select]');
  if(!item){if(!e.target.closest('.wire'))fit();return}
  const n=graph.nodes[+item.dataset.select];
  if(n.kind==='feature')focusFeature(features.indexOf(n.f));
};
window.addEventListener('keydown',e=>{
  if(e.key==='Escape'){if(e.target===input)input.blur();back();return}
  if(e.ctrlKey||e.metaKey||/INPUT|SELECT/.test(e.target.tagName))return;
  if(e.key==='/'){
    e.preventDefault();
    if($('side').hidden){$('side').hidden=false;draw()}
    input.focus();
  }
  if(e.key.toLowerCase()==='f')fit();
  if(e.key==='+'||e.key==='=')zoom(viewport.z*1.2);
  if(e.key==='-')zoom(viewport.z/1.2);
  if((e.key==='Enter'||e.key===' ')&&e.target.matches('.wire')){e.preventDefault();openEdge(+e.target.dataset.edge)}
});
const input=$('search');
for(const r of unique(parts.map(p=>p.role)))$('role').add(new Option(r,r));
function filter(){
  const value=input.value,role=$('role').value;
  Object.assign(state,{query:value.trim().toLowerCase(),role,mode:'all',focus:null});
  draw();input.value=value;
}
input.oninput=$('role').onchange=filter;
$('changed').onclick=()=>{state.only=!state.only;filter()};
$('features').onclick=()=>home('features');
$('architecture').onclick=()=>home('architecture');
$('menu').onclick=()=>{$('side').hidden=!$('side').hidden;requestAnimationFrame(draw)};
$('side').hidden=matchMedia('(max-width:1100px)').matches;
$('help').onclick=guide;
$('close').onclick=closePanel;
$('fit').onclick=fit;
$('plus').onclick=()=>zoom(viewport.z*1.2);
$('minus').onclick=()=>zoom(viewport.z/1.2);
$('percent').onclick=()=>zoom(1);
$('full').hidden=!document.fullscreenEnabled;
$('full').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen();
$('name').textContent=data.project;
document.title=data.project+(data.changes?' · 本次修改与验收':' · 项目地图');
$('missing').append('未归类文件 · '+(data.inventory.length?data.uncovered.length:'未盘点'));
$('missing').onclick=()=>panel('未归类文件','<p>盘点范围　'+esc(data.inventory.join('、')||'未设置')+'</p>'+data.uncovered.map(p=>'<code>'+esc(p)+'</code>').join(''));
if(data.changes){
  $('report').hidden=false;
  $('changed').hidden=!impact;
  $('phases').onclick=e=>{
    const id=e.target.closest('[data-phase]')?.dataset.phase;
    if(id){phase=id;home('features')}
  };
  if(impact?.preview)$('report').textContent='计划摘要';
  $('report').onclick=()=>panel(impact?.preview?'计划摘要':'本次修改与验收','<pre>'+esc(data.report)+'</pre>',true);
}
window.addEventListener('resize',()=>{if(mobile.matches)$('side').hidden=true;draw()});
draw();
