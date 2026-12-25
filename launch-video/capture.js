// Pictures of the real app for the film. Start the app first (see the main README), and run practice.py once.
// The replies come from practice.py's recording, so every run gives the same pictures.
const {chromium}=require('playwright');const fs=require('fs');
const whole=JSON.parse(fs.readFileSync(''+__dirname+'/build/whole.json')),hard=JSON.parse(fs.readFileSync(''+__dirname+'/build/hard.json'));
const sil=(()=>{const n=2400,b=Buffer.alloc(44+n*2);b.write('RIFF');b.writeUInt32LE(36+n*2,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);b.writeUInt16LE(1,20);b.writeUInt16LE(1,22);b.writeUInt32LE(24000,24);b.writeUInt32LE(48000,28);b.writeUInt16LE(2,32);b.writeUInt16LE(16,34);b.write('data',36);b.writeUInt32LE(n*2,40);return b})();
const Q='Tell me about something you did that you are proud of.';
(async()=>{
const br=await chromium.launch({args:['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream','--autoplay-policy=no-user-gesture-required']});
async function open(setup,practice,lines,notes,wait=700){
  const p=await br.newPage({viewport:{width:1280,height:800},deviceScaleFactor:2.5});
  await p.route('**/api/interviews',r=>r.fulfill({json:{id:'x',lines}}));
  await p.route('**/api/interviews/x/**',r=>{const u=r.request().url();
    if(u.includes('/voice/'))return r.fulfill({body:sil,contentType:'audio/wav'});
    if(u.includes('/listen'))return r.fulfill({json:{text:'',done:false}});
    if(u.includes('/notes'))return r.fulfill({json:notes});return r.fulfill({json:{}})});
  await p.route('**/face.js',r=>r.abort());
  await p.goto('http://127.0.0.1:8000/');await p.waitForSelector('#languages label');
  await p.addStyleTag({content:'*{animation:none!important;transition:none!important;caret-color:transparent} .note{padding:44px 52px!important;border:0!important}'});
  await p.click('#next');await p.click('#next');
  await p.click(`input[name=setup][value=${setup}]`);
  if(setup==='deaf'&&!practice)await p.screenshot({path:__dirname+'/build/cap/setups.png'});
  await p.click('#next');
  await p.click(`input[name=practice][value=${practice||'all'}]`);await p.click('#next');
  await p.waitForSelector('#interview:not([hidden])');await p.mouse.move(2,2);await p.waitForTimeout(wait+800);
  return p;}
const shot=async(p,n)=>{const b=await p.evaluate(()=>{const e=document.querySelector('#panel').getBoundingClientRect();return{x:e.x,y:e.y,width:e.width,height:Math.min(e.height,800-e.y)}});await p.screenshot({path:`${__dirname}/build/cap/${n}.png`,clip:b});return b};
const line=(t,i=0)=>({line:i,text:t,question:null,clip:null,step:2,steps:5,finished:false,care:false});
const set=(p,v)=>p.evaluate(v=>{const a=document.querySelector('#answer');a.value=v},v);
let p=await open('speech','all',[line(Q)],whole.at(-1)[1]);
if(!await p.evaluate(()=>document.querySelector('#meter').classList.contains('on')))await p.click('#mic');await p.waitForTimeout(500);
const a=['I started a reading hour at my local library.','On the first day,','only two children came.','By March, it was forty.'];
for(let i=0;i<=4;i++){await set(p,a.slice(0,i).join(' '));console.log(JSON.stringify(await shot(p,'s3_'+i)))}
await p.click('#end');await p.waitForSelector('#notes:not([hidden])');await p.waitForTimeout(400);
const arts=await p.$$('#notes-list article');await arts[1].screenshot({path:__dirname+'/build/cap/note.png'});console.log('Q',JSON.stringify(await arts[1].evaluate(a=>{const o=a.getBoundingClientRect(),q=a.querySelector('blockquote span').getBoundingClientRect();return[(q.x-o.x)/o.width,(q.y-o.y)/o.height,q.width/o.width,q.height/o.height]})));await p.addStyleTag({content:'.note blockquote span{background:none!important}'});await arts[1].screenshot({path:__dirname+'/build/cap/note0.png'});await p.screenshot({path:__dirname+'/build/cap/notes.png',fullPage:true});await p.close();
p=await open('deaf','hard',[line('We did not arrange an interpreter today. Shall we just begin?')],hard.at(-1)[1]);
const h='Please type the questions on a laptop, and I will read and answer them.';
for(let i=0;i<=h.length;i+=1){await set(p,h.slice(0,i));if(i%3==0||i==h.length)await shot(p,'h_'+String(Math.ceil(i/3)).padStart(2,'0'))}
await p.click('#end');await p.waitForSelector('#notes:not([hidden])');await p.waitForTimeout(400);
await(await p.$('.request')).screenshot({path:__dirname+'/build/cap/request.png'});await p.close();
for(const s of ['deaf','focus','blind','physical']){p=await open(s,'',[line(s==='focus'?'Tell me about one thing you did well.':Q)],null);if(s=='deaf'){}console.log(s,JSON.stringify(await shot(p,'w_'+s)));await p.close()}
await br.close()})();
