#!/usr/bin/env node
// Single static branch from a registered H1 master. Never update the parent in place.
'use strict'
const fs=require('node:fs'), path=require('node:path'), crypto=require('node:crypto')
const {execFileSync}=require('node:child_process'),sharp=require('sharp')
const json=p=>JSON.parse(fs.readFileSync(p,'utf8'))
const sha=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex')
const check=(ok,msg)=>{if(!ok)throw Error(msg)}
const save=(p,o)=>fs.writeFileSync(p,JSON.stringify(o,null,2)+'\n',{flag:'wx'})
function footprint(g,s){
  const [a,b,c,d,e,f,k,l]=g.screenToImage.flat()
  let peak=0,low=Infinity
  for(let i=0;i<=32;i++)for(let j=0;j<=32;j++){
    const u=g.native[0]*i/32,v=g.native[1]*j/32,z=k*u+l*v+1
    check(z>1e-7,'无效投影')
    const x=(a*u+b*v+c)/z,y=(d*u+e*v+f)/z
    const A=a-x*k,B=b-x*l,C=d-y*k,D=e-y*l
    const h=Math.hypot(A+D,B-C),r=Math.hypot(A-D,B+C)
    peak=Math.max(peak,s*(h+r)/(2*z));low=Math.min(low,s*(h-r)/(2*z))
  }
  return {min:low,max:peak,units:'目标像素 / 源像素，33×33 采样估计'}
}
// Freeze original soft edges, then taper only inside full-coverage source pixels.
function protect(w,h,W,H,alpha,camera){
  const A=Buffer.alloc(W*H),C=Buffer.alloc(W*H)
  const inside=(x,y)=>x>=0&&x<w&&y>=0&&y<h&&alpha[x+w*y]===255&&!camera[x+w*y]
  for(let y=0;y<H;y++)for(let x=0;x<W;x++){
    const i=Math.floor((x+.5)*w/W),j=Math.floor((y+.5)*h/H),m=y*W+x
    C[m]=camera[i+j*w]
    if(!inside(i,j))continue
    let d=3
    for(let v=-2;v<=2;v++)for(let u=-2;u<=2;u++)
      if(!inside(i+u,j+v))d=Math.min(d,Math.max(Math.abs(u),Math.abs(v)))
    A[m]=d===3?255:d===2?128:0
  }
  check(A.includes(255)&&A.includes(0),'屏内有效区不足')
  return {A,C}
}
async function run(){
  const [task,out]=process.argv.slice(2)
  check(task&&out&&!fs.existsSync(out),'用法 node reproject.cjs 任务.json 新目录')
  const cfg=json(task),abs=p=>path.resolve(path.dirname(task),p)
  const src=p=>path.join(abs(cfg.parent),p),base=abs(cfg.base)
  const dst=p=>path.resolve(out,p)
  check(cfg.id&&cfg.source&&cfg.scope&&cfg.risks&&cfg.registration&&cfg.samePage===true,'缺少同页同位证据或任务信息')
  check(sha(src('manifest.json'))===cfg.parentSHA256&&sha(base)===cfg.baseSHA256,'指定版本与文件不符')
  const m=json(src('manifest.json'))
  check(m.contract==='H1'&&m.id!==cfg.id,'需新版本及 H1 静态源')
  for(const p of ['M1/base.png','M2/projection.json','M2/screen.png','M3/alpha.png','M3/camera.png','M4/foreground.png','M5/optics.json','M6/record.json','M6/复用说明.md','replay.json','still.png'])
    check(sha(src(p))===m.files[p],'母版文件不符 '+p)
  const g=json(src('M2/projection.json')),c=json(src('replay.json')),eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b)
  check(m.id===c.id&&eq(g.canvas,m.canvas)&&eq(g.native,m.native)&&['canvas','native','imageCorners'].every(k=>eq(c[k],g[k])),'母版标定信息冲突')
  check(c.optics.mode==='clean'&&eq(c.optics,json(src('M5/optics.json')))&&c.occlusion==='none'&&!c.layerSource,'只接受原始无遮挡 clean 单平面，不串联重投影')
  const [w,h]=m.canvas,[W,H]=cfg.canvas,s=W/w,meta=await sharp(base).metadata()
  check(meta.width===W&&meta.height===H&&W*h===w*H&&s>=1,'同构图任务须等比且对应目标底图')
  const rate=footprint(g,s)
  check(rate.max<=1||(cfg.allowUndersampling===true&&cfg.undersamplingReason?.trim()),'原生像素不足，核对更高分辨率版本或记录限制')
  const mono=async name=>{
    const a=sharp(src(name)),r=await a.metadata()
    check(r.format==='png'&&r.width===w&&r.height===h&&r.space==='b-w'&&r.channels===1&&r.depth==='uchar','蒙版需为单通道原画幅 PNG')
    return a.greyscale().raw().toBuffer()
  }
  const [alpha,camera,front]=await Promise.all(['M3/alpha.png','M3/camera.png','M4/foreground.png'].map(mono))
  check(!front.some(Boolean)&&!camera.some((v,i)=>v&&alpha[i]),'前景或摄像头需重新标定')
  const {A,C}=protect(w,h,W,H,alpha,camera)
  const qa=cfg.qa
  check(Number.isFinite(qa?.threshold)&&new Set(qa.anchors?.map(a=>JSON.stringify(a.box))).size>=3&&Object.keys(qa.text||{}).length&&qa.edgeLimit>0&&qa.limit>0,'登记目标画幅的边界、位置容差和测区')
  const layerSource={parent:m.id,parentSHA256:cfg.parentSHA256,parentStillSHA256:m.files['still.png'],
    parentPlateSHA256:m.files['M1/base.png'],
    uxSHA256:m.files['M2/screen.png'],baseSHA256:cfg.baseSHA256,registration:cfg.registration,
    scale:s,footprint:rate,undersampling:rate.max>1?cfg.undersamplingReason:null,policy:'仅同页静态派生，保护开口软边与相邻一圈，第二圈半权。禁止串联派生或作为空屏底图。'}
  const job={id:cfg.id,canvas:cfg.canvas,native:g.native,source:cfg.source,scope:cfg.scope,risks:cfg.risks,
    device:c.device,state:c.state,basis:cfg.registration,layerSource,qa,
    imageCorners:g.imageCorners.map(pt=>pt.map(a=>a*s)),hardware:c.hardware,occlusion:'none',foreground:[],
    optics:c.optics,base,ux:src('M2/screen.png'),alpha:'alpha.png',camera:'camera.png'}
  fs.mkdirSync(out)
  const gray=(n,b)=>sharp(b,{raw:{width:W,height:H,channels:1}}).toColourspace('b-w').png().toFile(dst(n))
  await Promise.all([gray(job.alpha,A),gray(job.camera,C)])
  Object.assign(layerSource,{alphaPixelsSHA256:crypto.createHash('sha256').update(A).digest('hex'),
    cameraPixelsSHA256:crypto.createHash('sha256').update(C).digest('hex'),
    imageCorners:job.imageCorners,optics:job.optics})
  save(dst('render.json'),job)
  execFileSync(process.execPath,[path.join(__dirname,'still.cjs'),'build',dst('render.json'),dst('result')],{stdio:'inherit'})
  const built=json(dst('result/manifest.json'))
  check(built.files['M1/base.png']===layerSource.baseSHA256&&built.files['M2/screen.png']===layerSource.uxSHA256,'重建期间输入发生变化')
  save(dst('layers.json'),{schema:'still-layers/2',id:cfg.id,canvas:cfg.canvas,layerSource,
    frozen:['body','camera','foreground','scene','light outside display'],
    parentInputs:['M2/projection.json','M3/alpha.png','M3/camera.png','M4/foreground.png','M5/optics.json'],
    resultManifestSHA256:sha(dst('result/manifest.json')),outputSHA256:built.files['still.png']})
  console.log(JSON.stringify({id:cfg.id,rate,output:built.files['still.png']}))
}
run().catch(e=>{console.error(e.message);process.exitCode=1})
