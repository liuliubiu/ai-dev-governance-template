// Coordinates are in canvas units. Ports sit on the borders of equal-size
// UML compartments. Long connections travel through the gutters, never a box.
const W=252, H=144, DX=W+120, DY=H+132;
const mid=(a,b)=>(a+b)/2;
const lengthOf=(a,b)=>Math.abs(a.x-b.x)+Math.abs(a.y-b.y);
const horizontal=(a,b)=>a.y===b.y;

function place(rows) {
  const width=Math.max(1,...rows.map(r=>r.length));
  const positions=new Map();
  rows.forEach((row,j)=>row.forEach((node,i)=>{
    const col=typeof node.col==='number'?node.col:i;
    positions.set(node.id,{x:col*DX+W/2,y:j*DY+H/2});
  }));
  return {positions,width:(width-1)*DX+W,height:Math.max(0,rows.length-1)*DY+H};
}

function rowsOf(items,cols=3,snake=false){
  const rows=[];
  for(let i=0;i<items.length;i+=cols){
    const row=items.slice(i,i+cols);
    if(snake&&rows.length%2)row.forEach((n,j)=>{n.col=cols-1-j});
    rows.push(row);
  }
  return rows;
}

function portRoutes(a,b){
  const sx=Math.sign(b.x-a.x),sy=Math.sign(b.y-a.y);
  const paths=[];
  const right=(p,s,dy=0)=>({x:p.x+s*W/2,y:p.y+dy});
  const bottom=(p,s,dx=0)=>({x:p.x+dx,y:p.y+s*H/2});
  const across=(u,v,y)=>[u,{x:u.x,y},{x:v.x,y},v];
  const down=(u,v,x)=>[u,{x,y:u.y},{x,y:v.y},v];
  if(!sy && Math.abs(a.x-b.x)===DX)
    for(const dy of [0,-44,44])paths.push([right(a,sx,dy),right(b,-sx,dy)]);
  if(!sx && Math.abs(a.y-b.y)===DY)
    for(const dx of [0,-84,84])paths.push([bottom(a,sy,dx),bottom(b,-sy,dx)]);
  for(const side of [1,-1]){
    for(const gap of [61,34,90]){
      if(sx){
        const u=bottom(a,side,sx*64), v=bottom(b,side,-sx*64);
        if(!sy)paths.push(across(u,v,u.y+side*gap));
        else if(side===sy)paths.push(across(u,bottom(b,-side,-sx*64),u.y+side*gap));
      }
      if(sy){
        const u=right(a,side,sy*39), v=right(b,side,-sy*39);
        if(!sx)paths.push(down(u,v,u.x+side*gap));
        else if(side===sx)paths.push(down(u,right(b,-side,-sy*39),u.x+side*gap));
      }
    }
  }
  // For links spanning several rows and columns use a second gutter.
  if(Math.abs(a.y-b.y)>DY&&sx||Math.abs(a.x-b.x)>DX&&sy){
    paths.length=0;
    for(const gap of [38,62,86]){
      const u=bottom(a,sy),v=right(b,-sx);
      const y=u.y+sy*gap,x=v.x-sx*gap;
      paths.push([u,{x:u.x,y},{x,y},{x,y:v.y},v]);
      const m=right(a,sx),n=bottom(b,-sy);
      const x2=m.x+sx*gap,y2=n.y-sy*gap;
      paths.push([m,{x:x2,y:m.y},{x:x2,y:y2},{x:n.x,y:y2},n]);
    }
  }
  return paths;
}

function segments(path){
  return path.slice(1).map((b,i)=>{
    const a=path[i];
    return {a,b,len:lengthOf(a,b),h:horizontal(a,b),
      l:Math.min(a.x,b.x),r:Math.max(a.x,b.x),t:Math.min(a.y,b.y),d:Math.max(a.y,b.y)};
  });
}

function collide(a,b,gap=0){
  return a.r+gap>=b.l&&b.r+gap>=a.l&&a.d+gap>=b.t&&b.d+gap>=a.t;
}

function wirePlan(rows,edges){
  const plan=place(rows), {positions}=plan;
  const boxes=[...positions.values()].map(p=>({l:p.x-W/2,r:p.x+W/2,t:p.y-H/2,d:p.y+H/2}));
  const used=[],labels=[];
  const distance=e=>lengthOf(positions.get(e.from),positions.get(e.to));
  const arranged=edges.filter(e=>positions.has(e.from)&&positions.has(e.to)&&e.from!==e.to)
    .sort((a,b)=>distance(a)-distance(b));
  for(const edge of arranged){
    const a=positions.get(edge.from),b=positions.get(edge.to);
    const width=Math.min(104,Math.max(48,Array.from(edge.text).length*14+16));
    let best;
    for(const path of portRoutes(a,b)){
      const lines=segments(path);
      let score=path.length*8;
      for(const piece of lines){
        score+=piece.len/24;
        for(const old of used)if(collide(old,piece,6))score+=piece.h===old.h?600:14;
        if(labels.some(t=>collide(t,piece,4)))score+=300;
      }
      for(const seg of lines){
        if(seg.len<(seg.h?width+8:29))continue;
        const x=mid(seg.a.x,seg.b.x),y=mid(seg.a.y,seg.b.y);
        const rect={l:x-width/2,r:x+width/2,t:y-12,d:y+12};
        let cost=score+(seg.h?0:3);
        if(boxes.some(q=>collide(q,rect,3)))cost+=1000;
        if(labels.some(q=>collide(q,rect,4)))cost+=800;
        if(used.some(q=>collide(q,rect,3)))cost+=300;
        if(!best||best.cost>cost)best={path,lines,rect,cost,x,y,width};
      }
    }
    edge.route=best;
    used.push(...best.lines);
    labels.push(best.rect);
  }
  const points=arranged.flatMap(e=>e.route.path);
  const left=Math.min(0,...points.map(p=>p.x),...labels.map(l=>l.l));
  const top=Math.min(0,...points.map(p=>p.y),...labels.map(l=>l.t));
  const right=Math.max(plan.width,...points.map(p=>p.x),...labels.map(l=>l.r));
  const bottom=Math.max(plan.height,...points.map(p=>p.y),...labels.map(l=>l.d));
  return {...plan,edges:arranged,left,top,right,bottom};
}

function linePath(path){
  let d='M'+path[0].x+' '+path[0].y;
  for(let i=1;i<path.length-1;i++){
    const p=path[i],a=path[i-1],b=path[i+1];
    const r=Math.min(10,lengthOf(a,p)/2,lengthOf(b,p)/2);
    d+=' L'+(p.x+r*Math.sign(a.x-p.x))+' '+(p.y+r*Math.sign(a.y-p.y));
    d+=' Q'+p.x+' '+p.y+' '+(p.x+r*Math.sign(b.x-p.x))+' '+(p.y+r*Math.sign(b.y-p.y));
  }
  const end=path[path.length-1];
  return d+' L'+end.x+' '+end.y;
}
