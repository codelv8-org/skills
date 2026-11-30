// Exact-candidate GLB validator + actual software WebGL smoke. Not target-device performance.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import http from 'node:http';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import {chromium} from 'playwright-core';
const validator=createRequire(import.meta.url)('gltf-validator');
const [input,out]=process.argv.slice(2);assert(input&&out,'input and output required');
await fs.mkdir(out,{recursive:true});
const coverage=process.argv[4]==='--coverage';
const cases=[['body','body.glb',35586],['lod0','character.glb',coverage?91882:91138],['lod1','character.glb',coverage?52838:52610],['lod2-adaptive12','character.glb',coverage?40580:40514]];
const results={};let errors=0;const files=new Map();
for(const [name,file,triangles] of cases){
 const f=path.join(input,name,file),bytes=await fs.readFile(f),q=JSON.parse(await fs.readFile(path.join(input,name,'qa.json'),'utf8'));
 const sha=createHash('sha256').update(bytes).digest('hex');assert.equal(sha,q.glb_sha256||q.runtime_glb_sha256);
 const v=await validator.validateBytes(new Uint8Array(bytes),{uri:file,maxIssues:1000});errors+=v.issues.numErrors;
 await fs.writeFile(path.join(out,name+'-validator.json'),JSON.stringify(v,null,2));results[name]={sha256:sha,triangles,validatorErrors:v.issues.numErrors,validatorWarnings:v.issues.numWarnings};
 files.set('/model/'+name+'.glb',f);
}
const vendor=path.resolve('assets/examples/photoreal-head/vendor');
for(const f of ['three.module.js','three.core.js','GLTFLoader.js','BufferGeometryUtils.js'])files.set('/vendor/'+f,path.join(vendor,f));
const html=`<!doctype html><style>body{margin:0}</style><script type="importmap">{"imports":{"three":"/vendor/three.module.js"}}</script><canvas></canvas><script type="module">
import * as THREE from 'three';import {GLTFLoader} from '/vendor/GLTFLoader.js';
const renderer=new THREE.WebGLRenderer({canvas:document.querySelector('canvas'),antialias:true,preserveDrawingBuffer:true});renderer.setSize(512,512);renderer.setClearColor(0xeef0f4);
const scene=new THREE.Scene(),camera=new THREE.OrthographicCamera(-1.1,1.1,1.1,-1.1,.01,20);
camera.position.set(2,1.6,3);camera.lookAt(0,.92,0);scene.add(new THREE.HemisphereLight(0xffffff,0x667788,2));const light=new THREE.DirectionalLight(0xffffff,3);light.position.set(2,3,4);scene.add(light);
window.run=async url=>{const start=performance.now(),g=await new GLTFLoader().loadAsync(url);scene.add(g.scene);
const meshes=[];g.scene.traverse(o=>{if(o.isSkinnedMesh){meshes.push(o);o.frustumCulled=false}});
const mixer=new THREE.AnimationMixer(g.scene);const clip=g.animations.find(c=>c.name==='head_turn');if(!clip)throw Error('missing head turn');mixer.clipAction(clip).play();
const draw=t=>{mixer.setTime(t);renderer.render(scene,camera);renderer.getContext().finish()};draw(0);const rest=renderer.domElement.toDataURL();draw(.5);const posed=renderer.domElement.toDataURL();if(rest===posed)throw Error('animation did not change pixels');
const triangles=renderer.info.render.triangles,ms=[];for(let i=0;i<24;i++){const t=performance.now();draw(i/24);ms.push(performance.now()-t)}ms.sort((a,b)=>a-b);draw(.5);
const mats=meshes.flatMap(m=>Array.isArray(m.material)?m.material:[m.material]);const mask=mats.filter(m=>m.alphaTest>0);
const report={threeRevision:THREE.REVISION,triangles,meshCount:meshes.length,bones:meshes.map(m=>m.skeleton.bones.length),clipCount:g.animations.length,maskMaterials:mask.map(m=>({alphaTest:m.alphaTest,transparent:m.transparent,map:!!m.map,normalMap:!!m.normalMap,doubleSided:m.side===THREE.DoubleSide})),drawCalls:renderer.info.render.calls,loadAndFramesMs:performance.now()-start,softwareFrameMs:{p50:ms[12],p95:ms[22]},rest,posed};
mixer.stopAllAction();scene.remove(g.scene);g.scene.traverse(o=>{if(o.geometry)o.geometry.dispose();if(o.material)for(const m of Array.isArray(o.material)?o.material:[o.material]){for(const v of Object.values(m))if(v&&v.isTexture)v.dispose();m.dispose()}});return report};
</script>`;
const server=http.createServer(async(req,res)=>{try{const p=new URL(req.url,'http://localhost').pathname;if(p==='/'){res.setHeader('Content-Type','text/html');return res.end(html)}const f=files.get(p);if(!f){res.statusCode=404;return res.end('not found')}res.setHeader('Content-Type',f.endsWith('.js')?'text/javascript':'model/gltf-binary');res.end(await fs.readFile(f))}catch{res.statusCode=500;res.end('read failed')}});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));const origin='http://127.0.0.1:'+server.address().port;
let browser;try{
 browser=await chromium.launch({executablePath:process.env.CHROME_BIN||'/usr/bin/google-chrome',headless:true,args:['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 const page=await browser.newPage({viewport:{width:512,height:512}}),fail=[];page.on('pageerror',e=>fail.push(e.message));await page.route('**/*',r=>r.request().url().startsWith(origin)?r.continue():r.abort());await page.goto(origin);await page.waitForFunction(()=>typeof window.run==='function',null,{timeout:30000});
 for(const [name,,triangles] of cases){const r=await page.evaluate(url=>window.run(url),origin+'/model/'+name+'.glb');assert.equal(r.triangles,triangles);assert.equal(r.meshCount,name==='body'?1:2);assert(r.bones.every(n=>n===20));assert.equal(r.clipCount,4);if(name!=='body')assert(r.maskMaterials.length===1&&r.maskMaterials.every(m=>!m.transparent&&m.map&&m.normalMap&&m.doubleSided));for(const k of ['rest','posed']){await fs.writeFile(path.join(out,name+'-'+k+'.png'),Buffer.from(r[k].split(',')[1],'base64'));delete r[k]}results[name].browser=r}
 assert.deepEqual(fail,[]);await fs.writeFile(path.join(out,'engine-report.json'),JSON.stringify({scope:'Headless software WebGL; not independent AI Agent or target-device performance',status:errors?'VALIDATOR_ERRORS':'PASS_SOFTWARE_WEBGL',validatorErrors:errors,cases:results},null,2));assert.equal(errors,0,'Khronos validator errors');
}finally{await browser?.close();await new Promise(resolve=>server.close(resolve))}
