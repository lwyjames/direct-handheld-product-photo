#!/usr/bin/env node
// Assemble a native viewport without rescaling. No HTML execution or external fetch.
'use strict'
const fs=require('node:fs'),path=require('node:path'),sharp=require('sharp')
async function main(){
  const [job,out]=process.argv.slice(2)
  if(!job||!out||fs.existsSync(out))throw Error('用法 node viewport.cjs 视口.json 新文件.png')
  const {native:[width,height],strips}=JSON.parse(fs.readFileSync(job,'utf8'))
  if(![width,height].every(n=>Number.isSafeInteger(n)&&n>0)||!strips.length)throw Error('视口无效')
  let top=0
  const parts=[]
  for(const [name,offset,h] of strips){
    const p=path.resolve(path.dirname(job),name),s=sharp(p),m=await s.metadata()
    if(![offset,h].every(Number.isSafeInteger)||offset<0||h<1||offset+h>m.height||
       m.width!==width||m.format!=='png'||m.space!=='srgb'||m.depth!=='uchar'||
       (m.orientation&&m.orientation!==1)||(m.pages||1)>1||(m.hasAlpha&&!(await s.stats()).isOpaque))
      throw Error('请核对图层方向、尺寸、透明度及裁切位置 '+name)
    parts.push(await s.extract({left:0,top:offset,width,height:h}).removeAlpha().raw().toBuffer())
    top+=h
  }
  if(top!==height)throw Error('逐段像素之和与原生高度不符')
  const png=await sharp(Buffer.concat(parts),{raw:{width,height,channels:3}}).png().toBuffer()
  fs.writeFileSync(out,png,{flag:'wx'})
}
main().catch(e=>{console.error(e.message);process.exitCode=1})
