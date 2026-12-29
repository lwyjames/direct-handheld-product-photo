// Assemble only the two verified public-facing PNGs. Never embed the source package or masks.
'use strict'
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict')
const [config,output]=process.argv.slice(2)
assert(config&&output,'node compare_views.cjs 目验任务.json 新文件.html')
const job=JSON.parse(fs.readFileSync(config,'utf8'))
assert(job.title&&job.baseline&&job.candidate&&job.views?.length&&job.checks?.length,'缺少标题、版本、定位或目验项')
const data=[]
for(const prop of ['baseline','candidate']){
  const item=job[prop],bytes=fs.readFileSync(path.resolve(path.dirname(config),item.path))
  const sha=crypto.createHash('sha256').update(bytes).digest('hex')
  assert(sha===item.sha256&&item.label,'核对版本与签名 '+prop)
  assert(bytes.subarray(0,8).toString('hex')==='89504e470d0a1a0a'&&bytes[24]===8&&[2,6].includes(bytes[25]),'需正向 sRGB 8 位 PNG')
  job[prop]={label:item.label,sha256:sha,w:bytes.readUInt32BE(16),h:bytes.readUInt32BE(20)}
  data.push(bytes.toString('base64'))
}
const {baseline:a,candidate:b}=job
assert(a.w*b.h===b.w*a.h,'仅用于同构图同宽高比的画面')
for(const v of job.views){
  assert(v.name&&v.note&&Number.isFinite(v.x)&&v.x>=0&&v.x<b.w&&Number.isFinite(v.y)&&v.y>=0&&v.y<b.h&&Number.isFinite(v.zoom)&&v.zoom>=0&&v.zoom<=8,'请核实原像素坐标、倍率与提示')
}
for(const c of job.checks)assert(c.name&&Array.isArray(c.views)&&c.views.length&&c.views.every(i=>Number.isInteger(i)&&job.views[i]),'每个目验项都需对应查看位置')
const tpl=fs.readFileSync(path.resolve(__dirname,'../assets/compare.html'),'utf8')
// Embed only display fields. Keep local paths and unrelated job notes out.
const {title,series,subtitle,baseline,candidate,views,checks,summary,facts,metric}=job
const show={title,series,subtitle,summary,facts,metric,baseline,candidate,views:views.map(({name,x,y,zoom,note,split})=>({name,x,y,zoom,note,split})),checks:checks.map(({name,views})=>({name,views}))}
const safe=JSON.stringify(show).replace(/</g,'\\u003c').replace(/>/g,'\\u003e')
const html=tpl.replace('@@CONFIG@@',()=>safe).replace('@@LEFT@@',()=>data[0]).replace('@@RIGHT@@',()=>data[1])
fs.writeFileSync(output,html,{flag:'wx'})
console.log(b.w,b.h,job.views.length,fs.statSync(output).size)
