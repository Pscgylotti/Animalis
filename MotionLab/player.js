/* MotionLab viewer. Dense, indexed, four-weight, skinned GLBs from export_glb.py.
   All meshes and animation samples are embedded. No external scripts or network. */
'use strict'
const $ = id => document.getElementById(id)
const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n))
const rad = Math.PI / 180

// Matrices and quaternions use glTF column-major order and XYZW.
function mul(a,b,out,at=0) {
  for (let j=0;j<16;j+=4) {
    const x=b[j],y=b[j+1],z=b[j+2],w=b[j+3]
    for (let i=0;i<4;i++) out[at+i+j]=a[i]*x+a[i+4]*y+a[i+8]*z+a[i+12]*w
  }
}
function trs(node) {
  const [x,y,z,w]=node.rotation, [a,b,c]=node.scale, m=node.local
  m[0]=(1-2*(y*y+z*z))*a; m[1]=2*(x*y+w*z)*a; m[2]=2*(x*z-w*y)*a
  m[4]=2*(x*y-w*z)*b; m[5]=(1-2*(x*x+z*z))*b; m[6]=2*(y*z+w*x)*b
  m[8]=2*(x*z+w*y)*c; m[9]=2*(y*z-w*x)*c; m[10]=(1-2*(x*x+y*y))*c
  m.set(node.translation,12);m[15]=1
}
function parseModel({doc:d,binary}) {
  const bytes=Uint8Array.from(atob(binary), x=>x.charCodeAt(0))
  const arrays={5126:Float32Array,5125:Uint32Array,5123:Uint16Array,5121:Uint8Array}
  const sizes={SCALAR:1,VEC2:2,VEC3:3,VEC4:4,MAT4:16}
  const views=d.accessors.map(a=>new arrays[a.componentType](bytes.buffer,
    (d.bufferViews[a.bufferView].byteOffset||0)+(a.byteOffset||0),a.count*sizes[a.type]))
  const nodes=d.nodes.map(n=>({
    translation:n.translation||[0,0,0], rotation:n.rotation||[0,0,0,1], scale:n.scale||[1,1,1],
    matrix:n.matrix, local:new Float32Array(16), world:new Float32Array(16)
  }))
  const animation=d.animations[0]
  const channels=animation.channels.map(c=>{
    const s=animation.samplers[c.sampler]
    const values=views[s.output], times=views[s.input], dst=nodes[c.target.node][c.target.path]
    if(!dst)throw Error('当前预览只支持骨骼变换')
    return {times,values,dst,idx:0,linear:s.interpolation!=='STEP',rotation:c.target.path==='rotation'}
  })
  const skins=d.skins.map(s=>{
    const ib=views[s.inverseBindMatrices]
    return {joints:s.joints.map((key,i)=>[nodes[key],ib.subarray(i*16,i*16+16)]),
            matrices:new Float32Array(16*s.joints.length)}
  })
  const ordered=[]
  function walk(i,parent) {
    const node=nodes[i]
    ordered.push([node,parent])
    for(const k of d.nodes[i].children||[])walk(k,node.world)
  }
  for(const root of d.scenes[d.scene||0].nodes)walk(root,null)
  function sample(f) {
    // Bake grid is 30 Hz. Scrubbing and playback both evaluate the exact frame.
    const time=f/30
    for(const ch of channels) {
      const {times,values,dst}=ch
      let i=ch.idx
      while(i>0 && times[i]>time+1e-5)i--
      while(i+1<times.length && times[i+1]<=time+1e-5)i++
      ch.idx=i
      const start=i*dst.length
      const next=start+dst.length
      if(!ch.linear||i+1===times.length||Math.abs(time-times[i])<1e-5){
        for(let j=0;j<dst.length;j++)dst[j]=values[start+j]
        continue
      }
      const u=clamp((time-times[i])/(times[i+1]-times[i]),0,1)
      let a=1-u,b=u
      if(ch.rotation){
        let dot=0
        for(let j=0;j<4;j++)dot+=values[start+j]*values[next+j]
        if(Math.abs(dot)<.9995){
          const omega=Math.acos(Math.abs(dot))
          a=Math.sin(omega*(1-u))/Math.sin(omega)
          b=Math.sin(omega*u)/Math.sin(omega)
        }
        if(dot<0)b=-b
      }
      for(let j=0;j<dst.length;j++)dst[j]=a*values[start+j]+b*values[next+j]
      if(ch.rotation){
        const length=Math.hypot(...dst)||1
        for(let j=0;j<4;j++)dst[j]/=length
      }
    }
    for(const [node,parent] of ordered) {
      if(!node.matrix)trs(node)
      const local=node.matrix||node.local
      if(parent)mul(parent,local,node.world)
      else node.world.set(local)
    }
    for(const skin of skins)skin.joints.forEach(([joint,inv],i)=>mul(joint.world,inv,skin.matrices,i*16))
  }
  return {d,views,skins,sample}
}

function makeRenderer(canvas,model) {
  const gl=canvas.getContext('webgl2',{alpha:true,antialias:true,premultipliedAlpha:false})
  if(!gl)throw Error('此浏览器未开启 WebGL 2。请使用支持 WebGL 2 的浏览器，或观看随附的 MP4。')
  function shader(type,source) {
    const s=gl.createShader(type)
    gl.shaderSource(s,source);gl.compileShader(s)
    if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s))
    return s
  }
  const program=gl.createProgram()
  gl.attachShader(program,shader(gl.VERTEX_SHADER,`#version 300 es
    precision highp float;
    layout(location=0) in vec3 position;
    layout(location=1) in vec3 normal;
    layout(location=2) in vec4 joints;
    layout(location=3) in vec4 weights;
    uniform highp sampler2D palette;
    uniform vec4 angles;
    uniform vec3 focus;
    uniform vec2 unit;
    uniform float width;
    uniform highp int pass;
    out vec3 lightNormal;
    mat4 bone(float x){
      int j=int(x);
      return mat4(texelFetch(palette,ivec2(0,j),0),texelFetch(palette,ivec2(1,j),0),
                  texelFetch(palette,ivec2(2,j),0),texelFetch(palette,ivec2(3,j),0));
    }
    void main(){
      mat4 m=bone(joints.x)*weights.x+bone(joints.y)*weights.y+
             bone(joints.z)*weights.z+bone(joints.w)*weights.w;
      vec3 n=normalize(mat3(m)*normal);
      vec3 pos=(m*vec4(position,1.)).xyz;
      if(pass==1)pos+=n*width;
      if(pass==2){pos.xz+=pos.y*vec2(.27,-.13);pos.y=-.002;}
      vec3 p=pos-focus;
      float x=dot(p.xz,vec2(angles.x,-angles.y));
      float z=dot(p.xz,angles.yx);
      float y=angles.z*p.y-angles.w*z;
      float depth=angles.w*p.y+angles.z*z;
      gl_Position=vec4(vec2(x,y)*unit,-depth/80.,1.);
      lightNormal=n;
    }`))
  gl.attachShader(program,shader(gl.FRAGMENT_SHADER,`#version 300 es
    precision highp float;
    in vec3 lightNormal;
    uniform vec3 bright;
    uniform vec3 dark;
    uniform highp int pass;
    out vec4 colour;
    void main(){
      if(pass==2){colour=vec4(.55,.804,.757,1.);return;}
      if(pass==1){colour=vec4(.145,.095,.205,1.);return;}
      vec3 n=normalize(lightNormal);
      float l=dot(n,normalize(vec3(-.43,.76,.49)));
      vec3 ink=mix(dark,bright,smoothstep(.025,.125,l));
      colour=vec4(min(vec3(1.),ink+.038*smoothstep(.82,.96,l)),1.);
    }`))
  gl.linkProgram(program)
  if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program))
  gl.useProgram(program)
  const U=Object.fromEntries(['angles','focus','unit','width','pass','bright','dark','palette']
    .map(k=>[k,gl.getUniformLocation(program,k)]))
  gl.uniform1i(U.palette,0)
  const {d,views,skins}=model
  const buffers=new Map()
  function bind(id,type) {
    if(!buffers.has(id)) {
      buffers.set(id,gl.createBuffer())
      gl.bindBuffer(type,buffers.get(id))
      gl.bufferData(type,views[id],gl.STATIC_DRAW)
    } else gl.bindBuffer(type,buffers.get(id))
  }
  function rgb(hex) {
    return [0,2,4].map(x=>parseInt(hex.slice(x,x+2),16)/255)
  }
  const parts=skins.map((skin,i)=>{
    const texture=gl.createTexture()
    gl.bindTexture(gl.TEXTURE_2D,texture)
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST)
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST)
    gl.texStorage2D(gl.TEXTURE_2D,1,gl.RGBA32F,4,skin.joints.length)
    const draws=[]
    for(const node of d.nodes.filter(n=>n.skin===i)) {
      for(const prim of d.meshes[node.mesh].primitives) {
        const vao=gl.createVertexArray()
        gl.bindVertexArray(vao)
        ;['POSITION','NORMAL','JOINTS_0','WEIGHTS_0'].forEach((name,idx)=>{
          const id=prim.attributes[name],a=d.accessors[id]
          bind(id,gl.ARRAY_BUFFER)
          gl.enableVertexAttribArray(idx)
          gl.vertexAttribPointer(idx,idx<2?3:4,a.componentType,!!a.normalized,0,0)
        })
        bind(prim.indices,gl.ELEMENT_ARRAY_BUFFER)
        const index=d.accessors[prim.indices],m=d.materials[prim.material]||{}
        const colours=m.extras?.ml_colors?.split(',')
        const base=m.pbrMetallicRoughness?.baseColorFactor||[1,1,1]
        const bright=colours?rgb(colours[0]):base.slice(0,3).map(v=>Math.pow(v,.4545))
        const dark=colours?rgb(colours[1]||colours[0]):bright.map(v=>v*.78)
        draws.push({vao,bright,dark,part:node.extras?.attachment,width:(node.extras?.ml_ink||0)*.08,
                    count:index.count,type:index.componentType})
      }
    }
    return {draws,texture,skin}
  })
  gl.enable(gl.DEPTH_TEST)
  gl.clearColor(0,0,0,0)
  return (state,actors)=>{
    const dpi=Math.min(window.devicePixelRatio||1,2)
    const w=Math.max(1,Math.round(canvas.clientWidth*dpi))
    const h=Math.max(1,Math.round(canvas.clientHeight*dpi))
    if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
    gl.viewport(0,0,w,h)
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)
    const active=actors.filter(a=>!state.solo||a.id===state.solo)
    const xs=active.map(a=>a.x),zs=active.map(a=>-a.y)
    const span=Math.hypot(Math.max(...xs)-Math.min(...xs),Math.max(...zs)-Math.min(...zs))
    const centre=values=>(Math.max(...values)+Math.min(...values))/2
    const tilt=state.tilt*rad, angle=(state.yaw+(active.length===1?active[0].yaw:0))*rad
    const height=Math.max(2.26+span*Math.abs(Math.sin(tilt)),(2.15+span)*h/w)/state.zoom
    gl.uniform2f(U.unit,2*h/(height*w),2/height)
    gl.uniform3f(U.focus,centre(xs),.87,centre(zs))
    gl.uniform4f(U.angles,Math.cos(angle),Math.sin(angle),Math.cos(tilt),Math.sin(tilt))
    model.sample(state.frame)
    parts.forEach(({texture,skin},i)=>{
      if(!active.includes(actors[i]))return
      gl.bindTexture(gl.TEXTURE_2D,texture)
      gl.texSubImage2D(gl.TEXTURE_2D,0,0,0,4,skin.joints.length,gl.RGBA,gl.FLOAT,skin.matrices)
    })
    for(const pass of [2,1,0]){
      if(pass===2&&state.tilt<=0)continue
      gl.uniform1i(U.pass,pass)
      if(pass===1){gl.enable(gl.CULL_FACE);gl.cullFace(gl.FRONT)}
      else gl.disable(gl.CULL_FACE)
      parts.forEach(({texture,draws},i)=>{
        const actor=actors[i]
        if(!active.includes(actor))return
        gl.bindTexture(gl.TEXTURE_2D,texture)
        for(const mesh of draws){
          if((mesh.part && actor.off.has(mesh.part))||(pass===1&&!mesh.width))continue
          gl.bindVertexArray(mesh.vao)
          gl.uniform3fv(U.bright,mesh.bright)
          gl.uniform3fv(U.dark,mesh.dark)
          gl.uniform1f(U.width,mesh.width)
          gl.drawElements(gl.TRIANGLES,mesh.count,mesh.type,0)
        }
      })
      if(pass===2)gl.clear(gl.DEPTH_BUFFER_BIT)
    }
  }
}

function launch() {
  const input=JSON.parse($('payload').textContent)
  $('payload').remove()
  const {recipe,actors,frames}=input,canvas=$('scene')
  const model=parseModel(input)
  input.binary=null
  const render=makeRenderer(canvas,model)
  const initial={solo:null,frame:input.frame-1,zoom:1,yaw:0,tilt:8}
  const state={...initial}
  const make=(tag,text,parent,cls='')=>{
    const el=document.createElement(tag)
    el.textContent=text;el.className=cls;parent.append(el)
    return el
  }
  const pretty={tail:'尾巴',ears:'狐耳',rings:'环纹',fox:'赤狐',snow:'雪白',night:'夜色'}
  $('title').textContent=recipe.title
  document.title=recipe.title+' · Animalis'
  $('info').textContent='GLB　/　30 fps　/　'+(frames/30).toFixed(2)+' s'
  $('scrub').max=frames
  $('total').textContent=frames
  let refresh=0
  function paint() {
    if(refresh)return
    refresh=requestAnimationFrame(()=>{
      refresh=0
      render(state,actors)
      $('at').textContent=state.frame+1
      $('scrub').value=state.frame+1
      $('angle').textContent='Y '+Math.round(state.yaw)+'°　'+state.zoom.toFixed(1)+'×'
      canvas.dataset.frame=state.frame+1
    })
  }
  function update() {
    for(const btn of $('solo').children)btn.setAttribute('aria-pressed',String((btn.dataset.actor||null)===state.solo))
    for(const btn of $('view').children)btn.setAttribute('aria-pressed',String(state.yaw===+btn.dataset.angle))
    let people=0,parts=0
    for(const a of actors) {
      a.section.hidden=!!state.solo&&a.id!==state.solo
      if(a.section.hidden)continue
      people++
      const on=a.attachments.filter(p=>!a.off.has(p.id))
      parts+=on.length
      a.label.textContent=a.body_joints+on.reduce((c,p)=>c+p.bones.length,0)+' 根骨骼'
    }
    $('count').textContent=people+' 个角色 · '+parts+' 件附件'
    paint()
  }
  function choose(id) {
    state.solo=id;state.zoom=1;update()
  }
  if(actors.length>1)make('button','合演',$('solo')).onclick=()=>choose(null)
  else $('solo').hidden=true
  actors.forEach((actor,i)=>{
    actor.off=new Set()
    const button=make('button',actor.id,$('solo'))
    button.dataset.actor=actor.id
    button.onclick=()=>choose(actor.id)
    const block=actor.section=make('div','',$('parts'),'section')
    const header=make('div','',block,'row who')
    make('i','',header).style.setProperty('--dot',['#f66c45','#0a9b89','#7e74d9'][i%3])
    make('h3',actor.id,header)
    actor.label=make('small','',header)
    if(!actor.attachments.length)make('small','当前角色未安装附件',block)
    for(const part of actor.attachments) {
      const line=make('label','',block,'part')
      const label=make('span','',line)
      const name=part.type==='ears'?({fox:'赤狐耳',snow:'雪狐耳',night:'深色狐耳'}[part.pattern]||'狐耳'):
        (pretty[part.pattern]||'')+(pretty[part.type]||part.id)
      make('strong',name,label)
      make('small',part.parent+'　·　'+part.bones.length+' 根骨骼',label)
      const box=make('input','',line)
      box.type='checkbox';box.checked=true
      box.setAttribute('aria-label',actor.id+' '+part.id+' '+name)
      box.onchange=()=>{
        if(box.checked)actor.off.delete(part.id)
        else actor.off.add(part.id)
        update()
      }
    }
  })
  let running=false,base=0,start=0,loopId=0
  function tick(t) {
    if(!running)return
    const i=(base+Math.floor((t-start)*.03*Number($('speed').value)))%frames
    if(i!==state.frame){state.frame=i;paint()}
    loopId=requestAnimationFrame(tick)
  }
  function play(yes) {
    cancelAnimationFrame(loopId)
    running=yes
    $('icon').setAttribute('d',yes?'M6 5h3v14H6zM15 5h3v14h-3z':'M6 4l13 8-13 8Z')
    $('play').setAttribute('aria-label',yes?'暂停':'播放')
    if(yes){base=state.frame;start=performance.now();loopId=requestAnimationFrame(tick)}
  }
  function seek(f) {play(false);state.frame=clamp(f,0,frames-1);paint()}
  $('play').onclick=()=>play(!running)
  $('speed').onchange=()=>{if(running)play(true)}
  $('back').onclick=()=>seek(state.frame-1)
  $('next').onclick=()=>seek(state.frame+1)
  $('scrub').oninput=e=>seek(+e.target.value-1)
  document.addEventListener('keydown',e=>{
    if(['INPUT','SELECT'].includes(e.target.tagName)||e.ctrlKey||e.altKey||e.metaKey)return
    if(e.code==='Space'&&e.target.tagName!=='BUTTON')play(!running)
    else if(e.key==='ArrowRight')seek(state.frame+1)
    else if(e.key==='ArrowLeft')seek(state.frame-1)
    else return
    e.preventDefault()
  })
  for(const button of $('view').children)button.onclick=()=>{
    state.yaw=+button.dataset.angle;state.tilt=8;update()
  }
  let drag=null
  canvas.onpointerdown=e=>{
    canvas.setPointerCapture(e.pointerId)
    drag={x:e.clientX,y:e.clientY,yaw:state.yaw,tilt:state.tilt}
  }
  canvas.onpointermove=e=>{
    if(!drag)return
    state.yaw=(drag.yaw+(drag.x-e.clientX)*.48)%360
    state.tilt=clamp(drag.tilt+(e.clientY-drag.y)*.32,-20,68)
    update()
  }
  canvas.onlostpointercapture=canvas.onpointercancel=()=>{drag=null}
  canvas.addEventListener('wheel',e=>{
    e.preventDefault()
    state.zoom=clamp(state.zoom*Math.exp(-e.deltaY*.001),.55,3)
    paint()
  },{passive:false})
  $('reset').onclick=()=>{
    play(false)
    Object.assign(state,initial);$('speed').value='1'
    for(const actor of actors)actor.off.clear()
    for(const box of $('parts').querySelectorAll('input'))box.checked=true
    update()
  }
  $('save').onclick=()=>{
    const cfg=JSON.parse(JSON.stringify(recipe))
    if(model.d.scenes[model.d.scene||0].extras?.motion_credit?.includes('sm13147122'))cfg.example_credit=true
    const active=actors.filter(a=>!state.solo||a.id===state.solo)
    const change=(item,a)=>{
      if(item.attachments)item.attachments=item.attachments.filter((p,i)=>!a.off.has(a.attachments[i].id))
    }
    if(cfg.actors) {
      cfg.actors=cfg.actors.filter(a=>active.some(r=>r.id===a.id))
      if(active.length===1&&actors.length>1)cfg.title=active[0].id+' / '+cfg.title.split('/')[0].trim()
      for(const item of cfg.actors) {
        change(item,active.find(a=>a.id===item.id))
        if(active.length===1){item.x=0;item.y=0;item.yaw=0}
        else {
          const a=active.find(r=>r.id===item.id)
          item.x=a.x;item.y=a.y
        }
      }
    } else change(cfg,active[0])
    const link=document.createElement('a')
    link.href=URL.createObjectURL(new Blob([JSON.stringify(cfg,null,2)+'\n'],{type:'application/json'}))
    link.download='animalis-'+active.map(a=>a.id).join('-')+'.json'
    document.body.append(link);link.click();link.remove()
    setTimeout(()=>URL.revokeObjectURL(link.href),2000)
  }
  const credit=model.d.scenes[model.d.scene||0].extras?.motion_credit||recipe.credit
  if(credit?.includes('sm13147122')) {
    $('credits').append('WAVEFILE　·　非商业学习示例　/　')
    for(const [name,url] of [['舞蹈 かんな＠むーみん','sm12016176'],['动作 hino','sm13147122']]) {
      const link=make('a',name,$('credits'))
      link.href='https://www.nicovideo.jp/watch/'+url;link.target='_blank';link.rel='noopener'
      $('credits').append('　')
    }
  }else if(credit)$('credits').textContent=credit
  if(matchMedia('(pointer: coarse)').matches)$('hint').textContent='拖动旋转 · 拖动时间轴逐帧查看'
  new ResizeObserver(paint).observe(canvas)
  update()
}
try{launch()}catch(err){$('error').hidden=false;$('error').textContent=err.message;console.error(err)}
