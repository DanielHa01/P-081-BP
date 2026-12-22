"use strict";
const { chromium } = require(require.resolve("playwright", { paths: [process.cwd() + "/frontend"] }));
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const crypto = require("node:crypto");
const sha = s => crypto.createHash("sha256").update(s).digest("hex");
const snap = "f4991b33d59e03b81ab551142c93870c19e644fc";
const source = p => execFileSync("git", ["show", snap + ":" + p], { encoding: "utf8" });
const file = "frontend/src/modules/voice/transport/WebSocketVoiceTransport.ts";
const code = source(file);
function body(start, end) {
  const section = code.slice(code.indexOf(start), code.indexOf(end, code.indexOf(start)));
  if (!section.includes("{") || !section.trim().endsWith("}")) throw Error("Source signature changed");
  return section.slice(section.indexOf("{")+1, section.lastIndexOf("}"));
}
const assertMatch = (s,re) => { if (!re.test(s)) throw Error("Baseline mismatch: " + re); };
assertMatch(source("frontend/src/pages/customer/CallPage.tsx"), /!env.demo && env.voiceWsOrigin \? makeLiveTransport/);
assertMatch(source("frontend/src/pages/customer/CallPage.tsx"), /new WebSocketVoiceTransport/);
assertMatch(source("frontend/src/modules/voice/ui/VoicePanel.tsx"), /demo && !human \? new DemoVoiceTransport\(scenario\) : makeLiveTransport/);
assertMatch(code, /payload.kind === 'AGENT_TTS' \? TTS_STARTUP_LEAD_SECONDS/);
assertMatch(code, /const TTS_STARTUP_LEAD_SECONDS = \.65;/);
assertMatch(code, /const RATE = 16000/);
assertMatch(code, /const OUTPUT_DRAIN_TIMEOUT_MS = 2000/);
const host = source("src/services/voice_booking/host.py");
assertMatch(host, /PLAYBACK_LEAD_FRAMES = 20/);
assertMatch(host, /FRAME_SECONDS = \.02/);
assertMatch(host, /kind='AGENT_TTS'/);
const play = body("private play(payload:", "private playbackError(");
assertMatch(play, /node.connect\(context.destination\)/);
const parts = {
  play: play.replace("node.connect(context.destination)", "node.connect(target)"),
  ack: body("private ackPlayback(", "private endTurn("),
  stop: body("stopPlayback(): void {", "private clearConfirmation(")
};
const processor = `
class Observe extends AudioWorkletProcessor {
  constructor() {
    super();
    this.first = null; this.last = null; this.samples = 0; this.gaps = []; this.zeros = 0;
    this.port.onmessage = () => this.port.postMessage({first:this.first,last:this.last,samples:this.samples,gaps:this.gaps});
  }
  process(inputs, outputs) {
    const samples = inputs[0][0];
    for (let i=0; i<outputs[0][0].length; i++) {
      if (!samples || Math.abs(samples[i]) < 0.1) {
        if (this.last !== null) this.zeros++;
        continue;
      }
      const t = currentFrame + i;
      if (this.first === null) this.first = t;
      if (this.last !== null && t > this.last + 1) this.gaps.push({elapsed:t-this.last-1, observedZero:this.zeros});
      this.last = t; this.samples++; this.zeros=0;
    }
    return true; // Outputs stay silent. Only the tap receives the marker.
  }
}
registerProcessor('observe', Observe);`;
// Store the measured per-gap counts once. At 16 kHz, 16 samples = 1 ms.
function compactReport(report) {
  const {rows, ...metadata} = report;
  const lines = rows.map(row => {
    const result = row.result.map(arm => {
      const {gapMs, skippedClockMs, expectedSamples, rawGaps, ...observations} = arm;
      return {...observations, gaps:rawGaps.map(g => [g.elapsed, g.observedZero])};
    });
    return JSON.stringify({...row, result});
  });
  return JSON.stringify(metadata).slice(0, -1) + ',\n"rows":[\n' + lines.join(",\n") + "\n]}\n";
}
async function main() {
  const output = process.argv[2];
  if (process.argv.length !== 3 || !output || fs.existsSync(output)) {
    throw Error("Supply one new output JSON path, in a temporary directory.");
  }
  const browser = await chromium.launch({
    ...(process.env.GSM_RESEARCH_CHROME ? {executablePath:process.env.GSM_RESEARCH_CHROME} : {channel:"chrome"}),
    headless:true, args:["--autoplay-policy=no-user-gesture-required","--disable-background-networking",
      "--disable-renderer-backgrounding","--disable-background-timer-throttling"]
  });
  const version=browser.version();
  try {
    const page=await browser.newPage();
    await page.route("**/*", route => route.request().url() === "http://localhost/harness"
      ? route.fulfill({contentType:"text/html",body:"<title>Local synthetic PCM harness</title>"})
      : route.abort());
    await page.goto("http://localhost/harness");
    await page.evaluate(async ({processor,parts})=>{
      const ctx=new AudioContext({sampleRate:16000});
      await ctx.resume();
      await ctx.audioWorklet.addModule(URL.createObjectURL(new Blob([processor],{type:"text/javascript"})));
      const playFn=new Function("RATE","target","payload",parts.play);
      const ackFn=new Function("OUTPUT_DRAIN_TIMEOUT_MS","response",parts.ack);
      const stopFn=new Function(parts.stop);
      const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
      const payloadPcm=new Uint8Array(640);
      const pcm=new DataView(payloadPcm.buffer);
      for(let i=0;i<320;i++) pcm.setInt16(i*2,(Math.floor(i/8)%2?8192:-8192),true);
      const b64=btoa(String.fromCharCode(...payloadPcm));
      function arm(lead) {
        const tap=new AudioWorkletNode(ctx,"observe",{channelCount:1});
        tap.connect(ctx.destination);
        const a={lead,tap,context:ctx,response:{id:"synth",epoch:1,next:0,nodes:new Set(),endsAt:0,interrupted:false,startupLead:lead/1000},
          hooks:{},clearConfirmation(){},emit(){},send(kind){ if(kind!=="client.playback.finished") throw Error("unexpected ack");
            this.acks.push({output:ctx.getOutputTimestamp().contextTime,clock:ctx.currentTime});return true;},
          acks:[],errors:[],interrupt(){this.errors.push("drain-timeout");},playbackError(m){this.errors.push(m);},
          ackPlayback(r){ackFn.call(this,2000,r);},
          play(index,id="synth",epoch=1){playFn.call(this,16000,tap,{response_id:id,audio_epoch:epoch,chunk_index:index,pcm_s16le_base64:b64});},
          stop(){stopFn.call(this);},
          async inspect(){return new Promise(resolve=>{tap.port.onmessage=e=>resolve(e.data);tap.port.postMessage(1);});}};
        return a;
      }
      async function paired(duration,delay,rep) {
        const arms=(rep%2?[350,650]:[650,350]).map(arm);
        const n=duration*50, stallAt=Math.floor(n/2);
        const due=i=>Math.max(0,(i-19)*20);
        const start=performance.now(),late=[],ctxStart={};
        let spanStart,spanMax=0,staleAccepted=0;
        for(let i=0;i<n;i++) {
          const at=due(i);
          const target= i>=stallAt && at<due(stallAt)+delay ? due(stallAt)+delay : at;
          const wait=start+target-performance.now();
          if(wait>0) await sleep(wait);
          late.push(performance.now()-start-target);
          spanStart=performance.now();
          for(const a of arms) {
            if(i===0) {
              a.play(0,"other"); a.play(0,"synth",0);
              staleAccepted += a.response.next;
              ctxStart[a.lead]=ctx.currentTime;
            }
            a.play(i);
          }
          spanMax=Math.max(spanMax,performance.now()-spanStart);
        }
        for(const a of arms) {
          a.response.last=n-1;
          a.ackPlayback(a.response);
        }
        const deadline=performance.now()+4500;
        while(arms.some(a=>!a.acks.length && !a.errors.length) && performance.now()<deadline) await sleep(25);
        const result=[];
        for(const a of arms) {
          const m=await a.inspect();
          const ack=a.acks[0];
          result.push({lead:a.lead,firstSignalMs:m.first===null?null:(m.first/16000-ctxStart[a.lead])*1000,
            gapMs:m.gaps.map(g=>g.observedZero/16).filter(Boolean),
            skippedClockMs:m.gaps.map(g=>(g.elapsed-g.observedZero)/16).filter(Boolean),
            rawGaps:m.gaps,samples:m.samples,expectedSamples:n*320,
            ackCount:a.acks.length,ackMinusLastMs:ack && m.last!==null?(ack.output-(m.last+1)/16000)*1000:null,errors:a.errors});
          a.tap.disconnect();a.tap.port.close();
        }
        return {duration,delay,rep,lateMaxMs:Math.max(...late),lateMinMs:Math.min(...late),pairDeliveryMaxMs:spanMax,staleAccepted,result};
      }
      async function cancelControl(){
        const out=[];
        for(const lead of [650,350]){
          const a=arm(lead);
          for(let i=0;i<20;i++) a.play(i);
          a.stop();
          a.play(20);
          await sleep(1200);
          const x=await a.inspect();
          out.push({lead,samples:x.samples,acks:a.acks.length,next:a.response.next});
          a.tap.disconnect();a.tap.port.close();
        }
        return out;
      }
      window.measure={ctx,paired,cancelControl};
      await sleep(250);
    },{processor,parts});
    const rows=[];
    const repeats=Number(process.env.GSM_RESEARCH_REPS||5);
    for(let rep=0;rep<repeats;rep++) for(const duration of [1,3,8]){
      const batch=await page.evaluate(({rep,duration})=>Promise.all([0,150,450,900].map(delay=>
        window.measure.paired(duration,delay,rep))),{rep,duration});
      rows.push(...batch);
      console.log("completed pairs",rows.length);
    }
    const extra=await page.evaluate(async()=>({cancel:await window.measure.cancelControl(),rate:window.measure.ctx.sampleRate,
      baseLatency:window.measure.ctx.baseLatency,outputLatency:window.measure.ctx.outputLatency}));
    const report={snap,transportSha256:sha(code),scriptSha256:sha(fs.readFileSync(__filename)),version,node:process.version,
      playwright:require(require.resolve("playwright/package.json",{paths:[process.cwd()+"/frontend"]})).version,
      repeats,extra,rows};
    fs.writeFileSync(output, compactReport(report), {flag:"wx"});
  } finally { await browser.close(); }
}
module.exports = { compactReport };
if (require.main === module) main().catch(e=>{console.error(e);process.exitCode=1;});
