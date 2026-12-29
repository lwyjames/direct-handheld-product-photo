#!/usr/bin/env node
// Deterministic, single-plane, static renderer. Use the separate audit on final PNGs.
'use strict'
const fs=require('node:fs'), path=require('node:path'), crypto=require('node:crypto')
const sharp=require('sharp')
const [action,job,dir]=process.argv.slice(2)
const check=(v,msg)=>{if(!v)throw Error(msg)}
const clamp=(v,end=1)=>Math.min(end,Math.max(0,v))
const byte=v=>Math.round(clamp(v,255))
const smooth=v=>{v=clamp(v);return v*v*(3-2*v)}
const file=k=>path.resolve(path.dirname(job),k)
const dest=k=>path.join(dir,k)
const save=(name,v)=>fs.writeFileSync(dest(name),JSON.stringify(v,null,2)+'\n',{flag:'wx'})
const point=p=>Array.isArray(p)&&p.length===2&&p.every(Number.isFinite)
const numeric=(a,n)=>Array.isArray(a)&&a.length===n&&a.every(Number.isFinite)
const digest=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex')
function solve(from,to){
  const a=[]
  for(let i=0;i<4;i++){
    const [x,y]=from[i],[u,v]=to[i]
    a.push([x,y,1,0,0,0,-x*u,-y*u,u],[0,0,0,x,y,1,-x*v,-y*v,v])
  }
  for(let c=0;c<8;c++){
    let p=c
    for(let i=c+1;i<8;i++)if(Math.abs(a[i][c])>Math.abs(a[p][c]))p=i
    const d=a[p][c]
    check(Math.abs(d)>1e-10,'单应矩阵退化')
    ;[a[c],a[p]]=[a[p],a[c]]
    a[c]=a[c].map(x=>x/d)
    for(let i=0;i<8;i++)if(i!==c){
      const f=a[i][c]
      for(let j=c;j<9;j++)a[i][j]-=f*a[c][j]
    }
  }
  const t=a.map(r=>r[8]).concat(1)
  return [t.slice(0,3),t.slice(3,6),t.slice(6)]
}
function polygon(data,w,h,name){
  check(Array.isArray(data)&&data.length>=3&&data.every(p=>point(p)&&p[0]>=0&&p[0]<=w&&p[1]>=0&&p[1]<=h),name+' 坐标非法')
}
function projection(c){
  const {canvas:[w,h],native:[W,H],imageCorners:q}=c
  polygon(q,w,h,'亮屏')
  check(q.length===4,'需要四个角')
  for(let i=0;i<4;i++){
    let [x,y]=q[i],[r,s]=q[(i+1)%4],[u,v]=q[(i+2)%4]
    check((r-x)*(v-y)-(s-y)*(u-x)>1,'四角须按显示方向顺时针排列，检查交叉或退化')
  }
  const b=[[0,0],[W,0],[W,H],[0,H]]
  return {canvas:[w,h],native:[W,H],sourceCorners:b,imageCorners:q,screenToImage:solve(b,q),
          imageToScreen:solve(q,b),units:'px，左上为原点，像素中心偏移 0.5，按显示方向左上顺时针'}
}
async function read(p,[width,height],mono=false){
  const s=sharp(p),m=await s.metadata()
  check(m.format==='png'&&m.depth==='uchar'&&m.width===width&&m.height===height&&
    (!m.orientation||m.orientation===1)&&(!m.hasAlpha||(await s.stats()).isOpaque)&&
    (mono?m.space==='b-w':m.space==='srgb')&&(!m.pages||m.pages===1),'需同尺寸正向 8 位不透明 PNG，蒙版单通道，图像 sRGB '+p)
  return (mono?s.greyscale():s.removeAlpha().toColourspace('srgb')).raw().toBuffer()
}
async function write(name,buf,[width,height],channels=3){
  let img=sharp(buf,{raw:{width,height,channels}})
  if(channels===1)img=img.toColourspace('b-w')
  await img.png({compressionLevel:7}).toFile(dest(name))
}
function raster([w,h],list){
  check(Array.isArray(list),'需要轮廓列表')
  const a=Buffer.alloc(w*h)
  for(const {points:q,soft=1} of list){
    polygon(q,w,h,'轮廓')
    check(Number.isFinite(soft)&&soft>0,'软边宽度须大于 0')
    const x=q.map(p=>p[0]),y=q.map(p=>p[1])
    for(let i=Math.floor(Math.min(...y));i<Math.max(...y);i++)
    for(let j=Math.floor(Math.min(...x));j<Math.max(...x);j++){
      const X=j+.5,Y=i+.5
      let inside=false,dist=Infinity
      for(let m=0;m<q.length;m++){
        const [l,t]=q[m],[r,b]=q[(m+1)%q.length],dx=r-l,dy=b-t
        if((t>Y)!==(b>Y)&&X<l+dx*(Y-t)/dy)inside=!inside
        const s=clamp(((X-l)*dx+(Y-t)*dy)/(dx*dx+dy*dy||1))
        dist=Math.min(dist,Math.hypot(X-l-s*dx,Y-t-s*dy))
      }
      if(inside)a[i*w+j]=Math.max(a[i*w+j],byte(255*smooth(dist/soft)))
    }
  }
  return a
}
async function matte(c,key){
  const v=c[key]
  if(typeof v==='string')return read(file(v),c.canvas,true)
  return raster(c.canvas,v)
}
function masks(c,t,base){
  const {canvas:[w,h],native:[W,H],aperture:g}=c
  const {radii:R,inset,soft,holes,lightGate}=g
  check(numeric(R,4)&&R.every(x=>x>=0&&x<=Math.min(W,H)/2)&&
    numeric([inset,soft],2)&&inset>=0&&soft>0,'需指定圆角、内缩和羽化宽度')
  check(Array.isArray(holes)&&holes.every(p=>numeric(p,3)&&p[2]>0&&p[0]>=0&&p[0]<W&&p[1]>=0&&p[1]<H),'核对硬件开口')
  if(lightGate)check(numeric(lightGate,3)&&lightGate[1]>lightGate[0]&&lightGate[2]>0,'亮边限制参数错误')
  const a=Buffer.alloc(w*h),camera=Buffer.alloc(w*h)
  for(let j=0;j<w*h;j++){
    const X=j%w+.5,Y=Math.floor(j/w)+.5,z=t[6]*X+t[7]*Y+t[8]
    if(Math.abs(z)<1e-10)continue
    let u=(t[0]*X+t[1]*Y+t[2])/z,v=(t[3]*X+t[4]*Y+t[5])/z
    let U=Math.min(u,W-u),V=Math.min(v,H-v)
    if(U<0||V<0)continue
    const r=R[v<H/2?(u<W/2?0:1):(u<W/2?3:2)]
    const edge=Math.min(U,V,r? r-Math.hypot(Math.max(0,r-U),Math.max(0,r-V)):Infinity)
    let alpha=smooth((edge-inset)/soft)
    for(let [cx,cy,rad] of holes){
      const d=Math.hypot(u-cx,v-cy)-rad
      if(d<=0)camera[j]=255
      alpha*=smooth(d/(g.holeSoft||soft))
    }
    if(lightGate&&edge<lightGate[2])alpha*=smooth((base[3*j+1]-lightGate[0])/(lightGate[1]-lightGate[0]))
    a[j]=byte(255*alpha)
  }
  return [a,camera]
}
function paint(c,opt,t,base,U,A,C,F){
  const {canvas:[w],native:[W,H]}=c,n=opt.sampling
  check(Number.isInteger(n)&&n>=2&&n<=12,'采样数须为 2–12 的整数')
  for(let k of ['paper','black','whiteTop','whiteBottom'])
    check(numeric(opt[k],3)&&opt[k].every(x=>x>=0&&x<=255),'缺少合规光色参数 '+k)
  check(opt.paper.every((v,k)=>v>0&&Math.min(opt.whiteTop[k],opt.whiteBottom[k])>opt.black[k]),'白点或黑位错误')
  check(['clean','blank','flat'].includes(opt.mode),'明确指定光学模式')
  if(opt.mode==='flat')check(numeric(opt.oldRGB,3)&&opt.oldRGB.every(v=>v>=0&&v<=255),'需估算旧屏边缘颜色')
  const out=Buffer.from(base)
  let writes=0
  for(let j=0;j<A.length;j++){
    if(!A[j])continue
    check(!C[j],'开口侵入硬件')
    if(F[j]===255)continue
    const x=j%w,y=(j-x)/w,k=3*j,a=A[j]/255,f=F[j]/255,acc=[0,0,0]
    const z0=t[6]*(x+.5)+t[7]*(y+.5)+t[8]
    let meanV=0
    for(let dy=0;dy<n;dy++)for(let dx=0;dx<n;dx++){
      const X=x+(dx+.5)/n,Y=y+(dy+.5)/n,z=t[6]*X+t[7]*Y+t[8]
      let u=(t[0]*X+t[1]*Y+t[2])/z-.5,v=(t[3]*X+t[4]*Y+t[5])/z-.5
      check(z*z0>0&&u>=-.5&&v>=-.5&&u<=W-.5&&v<=H-.5,'投影越界，核对开口与内缩量')
      u=clamp(u,W-1); v=clamp(v,H-1)
      const l=Math.min(W-2,Math.floor(u)),m=Math.min(H-2,Math.floor(v)),r=u-l,b=v-m
      meanV+=(v+.5)/H
      for(let ch=0,i=(m*W+l)*3;ch<3;ch++,i++)
        acc[ch]+=(1-b)*((1-r)*U[i]+r*U[i+3])+b*((1-r)*U[i+3*W]+r*U[i+3*W+3])
    }
    const d=meanV/(n*n)
    for(let ch=0;ch<3;ch++){
      const white=(1-d)*opt.whiteTop[ch]+d*opt.whiteBottom[ch],dark=opt.black[ch]
      let value=dark+acc[ch]*(white-dark)/opt.paper[ch]/(n*n)
      let old=base[k+ch]
      if(opt.mode==='blank'){
        // Only for blank plates. Preserve measured attenuation from contact shadows.
        const green=(1-d)*opt.whiteTop[1]+d*opt.whiteBottom[1]
        const gain=clamp(base[k+1]*(1-f)/green+f,1.04)
        value=dark+(value-dark)*gain
        if(f>0)old=(1-f)*old+f*white
      }
      if(opt.mode==='flat'&&f>0)old=opt.oldRGB[ch]
      out[k+ch]=byte(base[k+ch]+a*(1-f)*(value-old))
    }
    writes++
  }
  check(writes>0&&writes< A.length,'没有有效开口或保护区')
  return out
}
function size(s){return point(s)&&s.every(x=>Number.isInteger(x)&&x>=2)}
async function main(){
  check(['build','patch'].includes(action)&&dir,'用法 node still.cjs build|patch 任务.json 新目录')
  const c=JSON.parse(fs.readFileSync(job,'utf8'))
  check(size(c.canvas)&&c.id&&c.scope&&c.source&&c.risks,'核对画幅、版本、授权、来源与风险')
  check(!fs.existsSync(dir),'目录已存在，换新版本')
  if(c.layerSource){
    const pin=c.layerSource
    check(action==='build'&&digest(file(c.base))===pin.baseSHA256&&digest(file(c.ux))===pin.uxSHA256,
      '派生复算须锁定原始底图与同版页面，换页请回到原始摄影母版')
    check(c.occlusion==='none'&&c.optics.mode==='clean'&&!c.aperture&&
      JSON.stringify(c.imageCorners)===JSON.stringify(pin.imageCorners)&&
      JSON.stringify(c.optics)===JSON.stringify(pin.optics),'派生几何、保护层或光色参数有变，请重新从母版标定')
  }
  let base=await read(file(c.base),c.canvas)
  fs.mkdirSync(dir)
  if(action==='patch'){
    const donor=await read(file(c.candidate),c.canvas),a=await matte(c,'region')
    check(a.includes(255)&&a.includes(0),'局修需目标和保护区')
    const out=Buffer.from(base)
    for(let j=0;j<a.length;j++)if(a[j])for(let k=3*j;k<3*j+3;k++)
      out[k]=byte(base[k]+(donor[k]-base[k])*a[j]/255)
    check(!out.equals(base),'局修无变化')
    await write('region.png',a,c.canvas,1)
    await write('corrected.png',out,c.canvas)
    save('patch.json',{...c,original:digest(file(c.base)),donor:digest(file(c.candidate)),
      maskHash:digest(dest('region.png')),outputHash:digest(dest('corrected.png'))})
    return
  }
  check(size(c.native)&&c.state&&c.device&&c.basis,'登记页面、机型与测量依据')
  const g=projection(c),t=g.imageToScreen.flat()
  const ux=await read(file(c.ux),c.native), F=await matte(c,'foreground')
  check(['none','present'].includes(c.occlusion)&&F.some(Boolean)===(c.occlusion==='present'),'遮挡声明与蒙版不一致')
  const [A,C]=c.aperture?masks(c,t,base):
    await Promise.all(['alpha','camera'].map(k=>read(file(c[k]),c.canvas,true)))
  if(c.layerSource){
    const hash=b=>crypto.createHash('sha256').update(b).digest('hex')
    check(hash(A)===c.layerSource.alphaPixelsSHA256&&hash(C)===c.layerSource.cameraPixelsSHA256,
      '派生开口或硬件保护像素有变，请回到母版')
  }
  check(['none','present'].includes(c.hardware)&&C.some(Boolean)===(c.hardware==='present'),'硬件声明与保护层不一致')
  check(c.optics.mode!=='clean'||!F.some((v,i)=>v>0&&v<255&&A[i]),'软遮挡应处理旧屏混色')
  const out=paint(c,c.optics,t,base,ux,A,C,F)
  for(let i=1;i<=6;i++)fs.mkdirSync(dest('M'+i))
  fs.copyFileSync(file(c.base),dest('M1/base.png'))
  fs.copyFileSync(file(c.ux),dest('M2/screen.png'))
  save('M2/projection.json',g)
  for(let [k,b] of [['M3/alpha.png',A],['M3/camera.png',C],['M4/foreground.png',F]])await write(k,b,c.canvas,1)
  save('M5/optics.json',c.optics)
  const {base:_,ux:__,alpha:aa,camera:cc,foreground:ff,aperture:ap,...rest}=c
  save('replay.json',{...rest,base:'M1/base.png',ux:'M2/screen.png',alpha:'M3/alpha.png',camera:'M3/camera.png',foreground:'M4/foreground.png'})
  save('M6/record.json',{id:c.id,source:c.source,scope:c.scope,risks:c.risks,basis:c.basis,
    photo:c.device,screen:c.state,occlusion:c.occlusion,hardware:c.hardware,
    layers:{schema:'still-layers/2',plate:c.layerSource?'frozen-same-page':'composite',
      sceneAndBody:'M1/base.png',nativeUX:'M2/screen.png',geometry:'M2/projection.json',
      aperture:'M3/alpha.png',hardware:'M3/camera.png',foreground:'M4/foreground.png',
      optics:'M5/optics.json',source:c.layerSource||null,dependencies:c.dependencies||[]},
    aperture:ap||'外部标定',contours:Array.isArray(ff)?ff:'外部蒙版',approval:'待独立验收，未授权发布或外送'})
  await write('still.png',out,c.canvas)
  const message=[
    '# '+c.id+' · H1 静态复用',
    '画布 '+c.canvas.join(' × ')+' px。原生页面 '+c.native.join(' × ')+' px。'+c.device+'。'+c.state+'。',
    'M1 为合并摄影母版。M2 保留原稿与投影，单位见 projection.json。M3 记录可写开口及硬件，M4 为遮挡，M5 记录光色。M6 列明依据和限制。',
    c.layerSource?'本次 M1 含同版旧屏，仅供冻结区保护与同页复算。换页、换机位或改尺寸应回到原始摄影母版与未投影原稿，重新标定。':'同机位换屏从 M1 重做，另存同尺寸无框页面，在任务副本中只改 ux、版本与页面来源。不要覆盖原始资产。若姿势、分辨率或相机变化则重新标定。',
    'M3/alpha 已排除 camera。将灰度除以 255，实际写入权重为 alpha × (1 − foreground)。硬件禁止写入。M4 只保证本次开口内的遮挡，不可直接用于移动整手。',
    '光色按 sRGB 编码值计算。按 sampling × sampling 个子像素中心逆投影并双线性取样，先求平均，再把源黑到 paper 映到 black 至按归一化纵坐标插值的白点。',
    'clean 用新旧像素按权重插值。flat 在软遮挡处扣除估算的 oldRGB 贡献。blank 仅用于空白屏，按母版绿通道与目标绿白点之比估算明暗，向遮挡内部渐退，保留原指影。合并母版的旧屏与前景无法精确分离。',
    '当前使用 '+c.optics.mode+' 模式。精确复算使用本版的 still.cjs，以 build replay.json 和一个全新目录为参数。校验以重开成图和独立记录为准。',
    '授权范围为'+c.scope+'。'+c.risks+'。仅供内部复核。'
  ]
  fs.writeFileSync(dest('M6/复用说明.md'),message.join('\n\n')+'\n',{flag:'wx'})
  const hashes={}
  for(let k of fs.readdirSync(dir,{recursive:true}).sort())if(fs.statSync(dest(k)).isFile())hashes[k]=digest(dest(k))
  save('manifest.json',{contract:'H1',version:'1.1',id:c.id,canvas:c.canvas,native:c.native,source:c.source,
    files:hashes,scope:c.scope,externalUse:false})
}
main().catch(e=>{console.error(e.message);process.exitCode=1})
