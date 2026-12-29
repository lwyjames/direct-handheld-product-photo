"""Create a portable offline, read-only visual inspection page after auditing."""
import argparse
import base64
import html
import json
from pathlib import Path
from audit_still import digest, ensure, load

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("package", type=Path)
p.add_argument("audit", type=Path)
p.add_argument("html", type=Path)
p.add_argument("--original", type=Path, help="局修前的同位原始底图")
p.add_argument("--notes", type=Path, help="附加纯文本验收记录")
a = p.parse_args()
d = a.package
c, z = load(d/"manifest.json"), load(a.audit)
ensure(z["manifest_sha256"] == digest(d/"manifest.json") and
       z["output_sha256"] == digest(d/"still.png"), "验收记录与成图不匹配")
for f, sha in c["files"].items():
    ensure((d/f).resolve().is_relative_to(d.resolve()) and digest(d/f) == sha,
           "记录与包不符")
data = [d/k for k in ["M1/base.png", "still.png", "M2/screen.png", "M3/alpha.png",
                      "M3/camera.png", "M4/foreground.png"]]
if a.original:
    from PIL import Image
    with Image.open(a.original) as im:
        ensure(im.format == "PNG" and list(im.size) == c["canvas"], "原图尺寸或格式不符")
    data.append(a.original)
images = ["data:image/png;base64,"+base64.b64encode(f.read_bytes()).decode() for f in data]
m = z["metrics"]
summary = " · ".join([c["id"], " × ".join(map(str, c["canvas"]))+" px",
                      "保护区变化 "+str(m["strict"]["changed"])+" px",
                      "检出异常" if z["errors"] else ("有待核项" if z["pending"] else "已核技术项")])
extra = a.notes.read_text(encoding="utf8") if a.notes else ""
page = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>静态母版复核</title>
<style>
*{box-sizing:border-box}body{max-width:1600px;margin:auto;color:#1c3335;background:#f3f6f5;font:15px/1.65 system-ui,sans-serif;padding:2.5vw}
header{display:flex;align-items:baseline;gap:15px;flex-wrap:wrap}h1{font-size:clamp(20px,2vw,30px);margin:0}
nav{display:flex;gap:6px;flex-wrap:wrap;margin:16px 0 10px}button{background:white;color:inherit;border:1px solid #b3c8c6;padding:7px 12px;border-radius:7px;font:inherit;cursor:pointer}
button.on{color:white;background:#135854}input{accent-color:#1b7770;width:clamp(100px,25vw,420px);vertical-align:middle}
canvas{width:100%;height:clamp(340px,61vh,850px);display:block;touch-action:none;background:#162022;cursor:move;border-radius:10px}
footer{margin:10px 0;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
pre,details{font:inherit;background:white;padding:12px 18px;white-space:pre-wrap;overflow-wrap:anywhere;border-radius:10px}
summary{cursor:pointer}code{white-space:pre-wrap}small{font-size:13px;color:#496866}
</style>
<header><h1>静态母版复核</h1><span>@@HEAD@@</span></header>
<nav id="modes"></nav>
<canvas id="view" aria-label="复核画面"></canvas>
<footer><label id="divider">左右对照 <input id="slide" type="range" value="46" min="0" max="100"></label>
<button id="fit">适应画面</button><button id="one">100%</button><button id="four">400%</button>
<small id="scale"></small><small>拖动画面平移，滚轮缩放，双击还原。放大后可检查原生像素。</small></footer>
<p id="help"></p>
<pre id="notes">@@NOTES@@</pre>
<details><summary>独立实测记录和文件指纹</summary><code>@@AUDIT@@</code></details>
<script>
const imgs=@@IMAGES@@.map(s=>{let im=new Image();im.src=s;return im})
const el=id=>document.getElementById(id),cv=el('view'),ctx=cv.getContext('2d')
let mode=0,s=1,x=0,y=0,drag=null
const labels=['贴屏前后','静态成片','原生页面','开口','硬件保护','前景遮挡','变化区域','修订前后']
const hints=['左为母版，右为成片。移动分界线比较同一位置。','原尺寸文件，不含标注。','原生页面独立查看。','白色可写，灰色仅部分覆盖。','白色为禁止写入的硬件区域。全黑时核实本机位是否无孔。','白色完全遮挡，灰色为软边。仅说明屏幕附近的遮挡。','逐通道绝对差。黑色表示相同，精确数值见独立记录。','左为修订前，右为修订后。检查原位置、接缝和保护区。']
function paint(){
  ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,cv.width,cv.height)
  ctx.imageSmoothingEnabled=s<2
  const draw=i=>ctx.drawImage(imgs[i],x,y,s*imgs[i].width,s*imgs[i].height)
  if(mode===0||mode===7){
    draw(mode===0?1:0)
    const seam=cv.width*el('slide').value/100
    ctx.save();ctx.beginPath();ctx.rect(0,0,seam,cv.height);ctx.clip();draw(mode===0?0:6);ctx.restore()
    ctx.fillStyle='#34e4cf';ctx.fillRect(seam,0,1,cv.height)
  }else if(mode===6){
    draw(0);ctx.globalCompositeOperation='difference';draw(1);ctx.globalCompositeOperation='source-over'
  }else draw(mode)
  el('scale').textContent=Math.round(s*100)+'%'
}
function fit(){
  cv.width=Math.round(cv.clientWidth*devicePixelRatio);cv.height=Math.round(cv.clientHeight*devicePixelRatio)
  const im=imgs[mode===2?2:0]
  s=Math.min(cv.width/im.width,cv.height/im.height);x=(cv.width-s*im.width)/2;y=(cv.height-s*im.height)/2;paint()
}
function zoom(v,u=cv.width/2,t=cv.height/2){v=Math.min(12,Math.max(.05,v));x=u-(u-x)*v/s;y=t-(t-y)*v/s;s=v;paint()}
function select(i){
  let reset=(mode===2)!==(i===2);mode=i
  Array.from(el('modes').children).forEach((b,j)=>b.classList.toggle('on',i===j))
  el('divider').hidden=i!==0&&i!==7;el('help').textContent=hints[i];if(reset)fit();else paint()
}
Promise.all(imgs.map(i=>i.decode())).then(()=>{
  labels.slice(0,imgs.length+1).forEach((v,i)=>{let b=document.createElement('button');b.textContent=v;b.onclick=()=>select(i);el('modes').append(b)})
  el('slide').oninput=paint;el('fit').onclick=cv.ondblclick=window.onresize=fit
  el('one').onclick=()=>zoom(1);el('four').onclick=()=>zoom(4)
  cv.onwheel=e=>{e.preventDefault();zoom(s*Math.exp(-.0015*e.deltaY),e.offsetX*devicePixelRatio,e.offsetY*devicePixelRatio)}
  cv.onpointerdown=e=>{cv.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY]}
  cv.onpointermove=e=>{if(drag){x+=(e.clientX-drag[0])*devicePixelRatio;y+=(e.clientY-drag[1])*devicePixelRatio;drag=[e.clientX,e.clientY];paint()}}
  cv.onpointerup=cv.onpointercancel=()=>drag=null
  if(!el('notes').textContent)el('notes').hidden=true
  fit();select(0)
}).catch(()=>el('help').textContent='读取失败，请用支持本地图片的浏览器打开完整文件。')
</script></html>"""
page = (page.replace("@@HEAD@@", html.escape(summary)).replace("@@NOTES@@", html.escape(extra))
        .replace("@@AUDIT@@", html.escape(json.dumps(z, ensure_ascii=False, indent=2)))
        .replace("@@IMAGES@@", json.dumps(images)))
with a.html.open("x", encoding="utf8") as handle:
    handle.write(page)
