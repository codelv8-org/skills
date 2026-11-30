// Optional headless software Three.js: exact GLB transmission material smoke.
// No physical optics/target-device/independent Agent certification.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import http from 'node:http';
import {createHash} from 'node:crypto';
import {chromium} from 'playwright-core';
const [baseline,layered,reportFile,vendor,out]=process.argv.slice(2);
assert(baseline&&layered&&reportFile&&vendor&&out,'baseline GLB, layered GLB, report, vendor, out required');
await fs.mkdir(out,{recursive:true});const qa=JSON.parse(await fs.readFile(reportFile,'utf8'));
assert.equal(qa.status,'LAYERED_OCULAR_DIAGNOSTIC_PASS');const sha=async p=>createHash('sha256').update(await fs.readFile(p)).digest('hex');
assert.equal(await sha(baseline),qa.baseline_glb_sha256);assert.equal(await sha(layered),qa.selected_glb_sha256);
const files=new Map([['/baseline.glb',baseline],['/layered.glb',layered]]);
for(const f of ['three.module.js','three.core.js','GLTFLoader.js','BufferGeometryUtils.js'])files.set('/vendor/'+f,path.join(vendor,f));
const html=`<!doctype html><meta charset="utf-8"><link rel="icon" href="data:,"><style>body{margin:0}</style><script type="importmap">{"imports":{"three":"/vendor/three.module.js"}}</script><canvas></canvas><script type="module">
import * as THREE from 'three';import {GLTFLoader} from '/vendor/GLTFLoader.js';
const canvas=document.querySelector('canvas'),renderer=new THREE.WebGLRenderer({canvas,antialias:true,preserveDrawingBuffer:true});renderer.setSize(600,600);renderer.setClearColor(0xeef0f4);renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.05;
const scene=new THREE.Scene(),camera=new THREE.OrthographicCamera(-1/15,1/15,1/15,-1/15,.001,10),center=new THREE.Vector3(0,1.700,.082);
scene.add(new THREE.HemisphereLight(0xffffff,0x667788,2));const light=new THREE.DirectionalLight(0xffffff,3);light.position.set(.2,2,.5);scene.add(light);const light2=new THREE.DirectionalLight(0xffffff,1);light2.position.set(-.2,1.6,.4);scene.add(light2);
const loader=new GLTFLoader();const baseline=await loader.loadAsync('/baseline.glb'),layered=await loader.loadAsync('/layered.glb');
const meshes=[];layered.scene.traverse(o=>{if(o.isMesh)meshes.push(o)});const shells=meshes.filter(m=>m.name.endsWith('-cornea'));const iris=meshes.filter(m=>m.name.endsWith('-iris'));
const info=meshes.map(m=>({name:m.name,triangles:m.geometry.index.count/3}));const materials=shells.map(m=>({name:m.name,physical:m.material.isMeshPhysicalMaterial===true,transmission:m.material.transmission,ior:m.material.ior,thickness:m.material.thickness,roughness:m.material.roughness,transparent:m.material.transparent}));
function draw(model,view){scene.add(model.scene);camera.position.copy(center).add(new THREE.Vector3(...view).normalize().multiplyScalar(.6));camera.lookAt(center);renderer.render(scene,camera);renderer.getContext().finish();const result=canvas.toDataURL('image/png');scene.remove(model.scene);return result}
function diff(a,b){return new Promise(resolve=>{const x=new Image(),y=new Image();let n=0;const f=()=>{if(++n!==2)return;const c=document.createElement('canvas');c.width=c.height=600;const t=c.getContext('2d',{willReadFrequently:true});t.drawImage(x,0,0);const p=t.getImageData(0,0,600,600).data;t.drawImage(y,0,0);const q=t.getImageData(0,0,600,600).data;let count=0;for(let i=0;i<p.length;i+=4){if(Math.max(Math.abs(p[i]-q[i]),Math.abs(p[i+1]-q[i+1]),Math.abs(p[i+2]-q[i+2]))>6)count++}resolve(count)};x.onload=y.onload=f;x.src=a;y.src=b})}
window.run=async()=>{const pics={},rows=[];for(const [name,view] of [['front',[0,0,1]],['three_quarter',[1,.05,1]]]){pics['baseline-'+name]=draw(baseline,view);pics['layered-'+name]=draw(layered,view);for(const m of shells)m.visible=false;const hidden=draw(layered,view);for(const m of shells)m.visible=true;for(const m of shells){m.material.transmission=0;m.material.needsUpdate=true}const opaque=draw(layered,view);for(const m of shells){m.material.transmission=1;m.material.needsUpdate=true}pics['forced-opaque-'+name]=opaque;pics['shell-hidden-'+name]=hidden;rows.push({view:name,layeredVsOpaquePixels:await diff(pics['layered-'+name],opaque),layeredVsHiddenPixels:await diff(pics['layered-'+name],hidden)})}return {threeRevision:THREE.REVISION,meshCount:meshes.length,triangles:info.reduce((a,b)=>a+b.triangles,0),parts:info,shellMaterials:materials,irisTextureCount:iris.filter(m=>!!m.material.map).length,rows,pics}};
</script>`;
const server=http.createServer(async(req,res)=>{try{const p=new URL(req.url,'http://localhost').pathname;if(p==='/favicon.ico'){res.statusCode=204;return res.end()}if(p==='/'){res.setHeader('Content-Type','text/html');return res.end(html)}const f=files.get(p);if(!f){res.statusCode=404;return res.end('not found')}res.setHeader('Content-Type',p.endsWith('.js')?'text/javascript':'model/gltf-binary');res.end(await fs.readFile(f))}catch{res.statusCode=500;res.end('read failed')}});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));const origin='http://127.0.0.1:'+server.address().port;
let browser;try{
 browser=await chromium.launch({executablePath:process.env.CHROME_BIN||'/usr/bin/google-chrome',headless:true,args:['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 const page=await browser.newPage({viewport:{width:600,height:600}}),errors=[];page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>{if(m.type()==='error')errors.push(m.text())});await page.route('**/*',r=>r.request().url().startsWith(origin)?r.continue():r.abort());await page.goto(origin);await page.waitForFunction(()=>typeof window.run==='function',null,{timeout:30000});const result=await page.evaluate(()=>window.run());
 for(const [k,v] of Object.entries(result.pics))await fs.writeFile(path.join(out,k+'.png'),Buffer.from(v.split(',')[1],'base64'));delete result.pics;
 const pass=result.meshCount===9&&result.triangles===qa.selected_triangles&&result.irisTextureCount===2&&result.shellMaterials.length===2&&result.shellMaterials.every(m=>m.physical&&m.transmission===1&&Math.abs(m.ior-1.376)<1e-8&&Math.abs(m.thickness-.0004)<1e-8&&!m.transparent)&&result.rows.every(r=>r.layeredVsOpaquePixels>50)&&errors.length===0;
 await fs.writeFile(path.join(out,'engine-report.json'),JSON.stringify({status:pass?'PASS_SOFTWARE_WEBGL':'FAIL_SOFTWARE_WEBGL',scope:'Exact GLB loader/material and pixel-difference smoke only; no optical accuracy, target-device or visual approval',baseline_sha256:qa.baseline_glb_sha256,selected_sha256:qa.selected_glb_sha256,errors,...result},null,2)+'\n');assert(pass,'software WebGL gate failed');
}finally{await browser?.close();await new Promise(resolve=>server.close(resolve))}
