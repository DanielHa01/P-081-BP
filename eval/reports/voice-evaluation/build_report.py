from pathlib import Path
import os, sys, json, csv
from statistics import median
from html import escape

B=Path(os.environ["GSM08_BENCHMARK_ROOT"]).resolve()
W=Path(os.environ["GSM08_REFERENCE_REPO"]).resolve()
O=Path(os.environ["GSM08_REPORT_OUTPUT"]).resolve()
F=O/"figures"
F.mkdir(parents=True,exist_ok=True)
V=B/"rapid-product-eval/WS1/voice-input-one"
T=B/"rapid-product-eval/WS3"
S={
"real":B/"consolidated/REAL-SPEECH-PAIRED-FINAL.vi.md",
"old":B/"final-acceptance/REPORT-FINAL.vi.md",
"hw":B/"hardware-scaling/HARDWARE-SCALING-REPORT.vi.md",
"c2":B/"chirp2-production-baseline/CHIRP2-PRODUCTION-BENCHMARK.vi.md",
"c":V/"accuracy-corrected/run2/analysis.json",
"cnotes":V/"accuracy-corrected/SUMMARY.md",
"cdata":V/"accuracy-corrected/AUDIT.md",
"end":V/"endpointing-opt/corrected/SUMMARY.md",
"triples":V/"stt-three-way/SUMMARY.md",
"pad":V/"vietnote-truncation/trailing-context/PAD.json",
"livepad":V/"finalization-pad-ab/SUMMARY.md",
"tts":T/"adapter-ab-20261206-191611/metrics.json",
"e":T/"task-e/REPORT.md",
"e_v":T/"task-e/gcp/results/vieneu.json",
"e_a":T/"task-e/gcp/results/aoede.json",
"g":T/"task-g/RESUMED-REPORT.md",
"graw":T/"task-g/resumed-raw.json",
"qa":W/"eval/results/report.md",
"qraw":W/"eval/results/qa-audio-journey-2026-11-30/nominal/measurement.json",
"native":B/"product-voice-stack/integration/native_stack.py",
"host":W/"src/services/voice_booking/host.py",
"tts_impl":W/"src/services/voice_booking/tts.py",
"rtc":B/"rapid-product-eval/WS1/native_rtc_binding.py",
"audit":V/"endpointing-opt/AUDIT.md",
"cf_native":B/"rapid-product-eval/WS2/README.md",
}
assert all(p.is_file() for p in S.values())
def read(k): return json.loads(S[k].read_text(encoding="utf-8-sig"))
a=read("tts")["arms"]
c=read("c")
g=read("graw")
sys.path.insert(0,str(B/"final-acceptance"))
from unittest import mock
for _m in ("grpc","google.cloud","google.cloud.speech_v2"):  # publication helper imports cloud clients it never uses for plotting
    try: __import__(_m)
    except ImportError: sys.modules[_m]=mock.MagicMock()
from phase2_execution_figures import apply_publication_style,WORKFLOW
apply_publication_style()
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

MODELS={"c2":"Chirp 2","c3":"Chirp 3","fp":"VietNote FP32","int":"VietNote INT8","cf":"ChunkFormer","ao":"Aoede","vn":"VieNeuTTS"}
COLOR={"c2":"#8b4f97","c3":"#b64342","fp":"#0f4d92","int":"#247a69","cf":"#9b590a","ao":"#c2185b","vn":"#7a8b00"}
GREY="#627386"
INK="#182a3a"
def fmt(value,places=0):
    return f"{value:,.{places}f}".replace(",","@").replace(".",",").replace("@",".")
def export(fig,num):
    for ext in ("svg","png"):
        kwargs={"metadata":{"Date":None}} if ext=="svg" else {}
        fig.savefig(F/f"{num}.{ext}",dpi=300,bbox_inches="tight",pad_inches=.13,**kwargs)
    plt.close(fig)
def layout(cols,w=10.6,h=3.5):
    fig, axs=plt.subplots(1,cols,figsize=(w,h),layout="constrained",squeeze=False)
    return fig,axs[0]
def bars(ax,keys,vals,xlabel,places=0,limit=None,labels=None):
    ypos=np.arange(len(keys))
    ax.barh(ypos,vals,height=.55,color=[COLOR[k] for k in keys])
    ax.set_yticks(ypos,[MODELS[k] for k in keys] if labels is None else labels)
    ax.invert_yaxis()
    ax.set_xlim(0,limit or max(vals)*1.23)
    ax.set_xlabel(xlabel)
    ax.grid(axis="x",alpha=.18)
    ax.set_axisbelow(True)
    for y,x in zip(ypos,vals):
        ax.annotate(fmt(x,places),(x,y),xytext=(4,0),textcoords="offset points",va="center",color=INK,fontsize=10)
    for spine in ("left","bottom"):ax.spines[spine].set_color("#b9c4cf")
def title(ax,s):ax.set_title(s,loc="left",fontsize=12,fontweight="semibold",color=INK,pad=9)

import textwrap
UN_ST=a["unary"],a["streaming"]
qa_values=[18.997,4.062,8.852,5.473,7.503]
def foot(ax,s):
    ax.text(0,-.30,s,transform=ax.transAxes,fontsize=8.6,color=GREY,va="top")
def gbars(ax,groups,series,ymax,ylabel,places=2):
    """groups: list of model keys; series: [(label,values,alpha,hatch)]"""
    n=len(series); w=.74/n; xs=np.arange(len(groups))
    for j,(lab,vals,alpha,hatch) in enumerate(series):
        off=(j-(n-1)/2)*w
        for i,(k,v) in enumerate(zip(groups,vals)):
            ax.bar(xs[i]+off,v,w*.92,color=COLOR[k],alpha=alpha,hatch=hatch,edgecolor=COLOR[k],linewidth=.6)
            ax.annotate(fmt(v,places),(xs[i]+off,v),xytext=(0,3),textcoords="offset points",ha="center",fontsize=9,color=INK)
    ax.set_xticks(xs,[MODELS[k] for k in groups]);ax.set_ylim(0,ymax);ax.set_ylabel(ylabel)
    ax.grid(axis="y",alpha=.18);ax.set_axisbelow(True)
    for s in ("left","bottom"):ax.spines[s].set_color("#b9c4cf")

# 01. Simple flow plus explicit baseline / separately evaluated / proposed rows.
fig,ax=plt.subplots(figsize=(10.6,5.3))
ax.set(xlim=(0,10.6),ylim=(.5,6.4));ax.axis("off")
cols=["User Speech","STT","AI Agent","TTS","Voice Response"]
x0,cw=1.75,1.77
for i,t in enumerate(cols):
    x=x0+i*cw
    ax.add_patch(FancyBboxPatch((x+.04,5.45),cw-.34,.7,boxstyle="round,pad=.03,rounding_size=.08",facecolor="#e8eff7",edgecolor=COLOR["fp"],linewidth=1))
    ax.text(x+.04+(cw-.34)/2,5.8,t,ha="center",va="center",fontsize=8.6,fontweight="semibold",color=INK)
    if i<4:ax.annotate("",(x+cw-.02,5.8),(x+cw-.29,5.8),arrowprops=dict(arrowstyle="-|>",color=GREY,lw=1))
rowsdef=[
 ("Baseline","QA tích hợp","#536579",["WebSocket PCM\nTách lượt nói (VAD)","Chirp 3\nstreaming","AI Agent hiện hành\n(Not Evaluated)","Aoede unary\n(đợi đủ WAV)","Các khung âm thanh\nqua WebSocket"]),
 ("Đánh giá riêng","Mỗi thành phần một lượt đo",COLOR["fp"],["WebRTC LiveKit\nlọc ồn + VAD","Chirp 2/3, VietNote\nFP32/INT8,\nChunkFormer","Not Evaluated","Aoede streaming\nVieNeuTTS","Aoede → LiveKit\n(1 lượt)"]),
 ("Đề xuất","Chưa đo liền mạch",COLOR["int"],["Tách lượt nhạy hơn\n+ giữ âm cuối","Chirp 3 (chính xác)\nVietNote FP32\n(thử nghiệm)","Giữ nguyên","Aoede streaming\ntrên WebSocket","Audio gửi theo\nmảnh nhỏ"])]
for r,(name,sub,color,cells) in enumerate(rowsdef):
    y=4.15-r*1.5
    ax.text(.05,y+.5,name,fontsize=10.5,fontweight="bold",color=color,va="center")
    ax.text(.05,y+.18,"\n".join(textwrap.wrap(sub,19)),fontsize=8.6,color=GREY,va="top")
    for i,t in enumerate(cells):
        x=x0+i*cw
        ax.add_patch(FancyBboxPatch((x+.04,y-.05),cw-.34,1.0,boxstyle="round,pad=.03,rounding_size=.07",
            facecolor="#fbfcfd" if t!="Not Evaluated" else "#f3f3f3",edgecolor=color,linewidth=.9,linestyle="-" if r<2 else "--"))
        ax.text(x+.04+(cw-.34)/2,y+.45,t,ha="center",va="center",fontsize=8,color=INK if t!="Not Evaluated" else GREY,linespacing=1.3)
export(fig,"01-pipeline")

# 02. SyER and CER on the two matched-source slices.
fig,(x,y)=layout(2,h=3.55)
keys=["c3","fp","cf"]
title(x,"400 clip tiếng nói thật")
gbars(x,keys,[("SyER",[7.41,9.70,11.61],1,None),("CER",[5.36,6.29,7.97],.42,None)],15.2,"Tỉ lệ lỗi (%) ↓")
title(y,"85 clip đặt xe tổng hợp")
gbars(y,keys,[("SyER",[6.48,13.37,9.48],1,None),("CER",[3.08,6.56,5.83],.42,None)],17.2,"Tỉ lệ lỗi (%) ↓")
for z in (x,y):z.text(.02,.97,"Cột đậm: SyER · cột nhạt: CER",transform=z.transAxes,fontsize=8.6,color=GREY,va="top")
export(fig,"02-stt-accuracy")

# 03. Address EM and paired clean/noisy SyER.
fig,(x,y)=layout(2,h=3.45)
title(x,"Address Exact Match · 34 clip có nhãn")
ks=["c2","c3","fp","cf"];hits=[23,28,17,20]
ypos=np.arange(4)
x.barh(ypos,[100*h/34 for h in hits],height=.55,color=[COLOR[k] for k in ks])
x.set_yticks(ypos,["Chirp 2\n(lượt mới)","Chirp 3\n(lịch sử)","VietNote FP32\n(lịch sử)","ChunkFormer\n(offline)"]);x.patches[0].set_hatch("///");x.patches[0].set_alpha(.6);x.invert_yaxis();x.set_xlim(0,112);x.set_xlabel("Tỉ lệ địa chỉ đúng hoàn toàn (%) ↑")
for yy,h in zip(ypos,hits):x.annotate(f"{h}/34 · {fmt(100*h/34,1)}%",(100*h/34,yy),xytext=(4,0),textcoords="offset points",va="center",fontsize=9.5,color=INK)
x.grid(axis="x",alpha=.18);x.set_axisbelow(True)
title(y,"SyER sạch → nhiễu · 35 cặp cùng lời gốc")
for i,(k,cl,no) in enumerate([("c3",7.57,6.57),("fp",11.55,16.53)]):
    y.annotate("",(no,i),(cl,i),arrowprops=dict(arrowstyle="-|>",color=COLOR[k],lw=1.8))
    y.scatter([cl],[i],s=70,facecolor="white",edgecolor=COLOR[k],linewidth=1.8,zorder=4)
    y.scatter([no],[i],s=70,color=COLOR[k],zorder=4)
    y.annotate(f"sạch {fmt(cl,2)}",(cl,i),xytext=(0,-17),textcoords="offset points",ha="center",fontsize=9)
    y.annotate(f"nhiễu {fmt(no,2)}",(no,i),xytext=(0,10),textcoords="offset points",ha="center",fontsize=9)
y.set_yticks([0,1],[MODELS["c3"],MODELS["fp"]]);y.set_ylim(1.6,-.6);y.set_xlim(4,19.5)
y.set_xlabel("SyER (%) ↓ · ○ sạch, ● nhiễu");y.grid(axis="x",alpha=.18)
export(fig,"03-address-noise")

# 04. Fair trade-off: each panel holds one comparable population only.
fig,(x,y)=layout(2,h=3.7)
for key,lat,sy,offset in [("fp",1250,13.37,(-40,-34)),("c3",1728,6.48,(-83,9))]:
    x.scatter(lat,sy,s=105,c=COLOR[key],zorder=4)
    x.annotate(f"{MODELS[key]}\n{fmt(lat)} ms · {fmt(sy,2)}%",(lat,sy),xytext=offset,textcoords="offset points",fontsize=9.5)
x.set(xlim=(1050,1950),ylim=(3,17),xlabel="p95 finalization (ms) ↓",ylabel="SyER (%) ↓")
x.grid(alpha=.18);title(x,"85 clip tổng hợp · 81 cặp đủ timing")
foot(x,"Chirp 2, VietNote INT8, ChunkFormer: Not Evaluated trên cùng quần thể này")
for i,(label,key,point,lo,hi,rss) in enumerate([("VietNote FP32","fp",.40,-1.12,1.94,"RSS 789 MB"),("VietNote INT8","int",1.44,-.36,3.32,"RSS 611 MB")]):
    y.errorbar(point,i,xerr=[[point-lo],[hi-point]],fmt="o",color=COLOR[key],capsize=4,ms=7)
    y.annotate(f"{fmt(point,2)} [{fmt(lo,2)}; {fmt(hi,2)}] · {rss}",(point,i),xytext=(0,12),textcoords="offset points",ha="center",fontsize=9)
y.axvline(0,color=GREY,linewidth=1)
y.set_yticks([0,1],["VietNote FP32","VietNote INT8"]);y.set_ylim(1.6,-.6);y.set_xlim(-2,5.4)
y.set_xlabel("SyER − Chirp 2 (đpt) ↓ · CI 95%");y.grid(axis="x",alpha=.18)
title(y,"50 clip LiveKit · cùng input")
export(fig,"04-stt-tradeoff")

# 05. Latency before / after, three separate populations.
fig,(x,y,z)=layout(3,w=11.2,h=3.4)
title(x,"Chirp 2 · hai lượt khác nhau")
bars(x,["c2","c2"],[2176,1648],"Speech-to-Commit (ms) ↓",0,2700,["Ngưỡng 1.000 ms","Ngưỡng 200/200 ms"])
x.patches[0].set_alpha(.4);x.patches[0].set_hatch("///")
title(y,"Speech-to-Commit p50 · Đà Nẵng")
bars(y,["c2","fp","int"],[1503,493,514],"Cuối lời → commit (ms) ↓",0,1900)
title(z,"Finalization p95 · 85 clip")
bars(z,["c3","fp"],[1728,1250],"Cuối lời → transcript cuối (ms) ↓",0,2200)
export(fig,"05-latency-optimization")

# 06. TTS: synthesis mode and provider comparison.
fig,(x,y)=layout(2,w=10.6,h=3.5)
title(x,"Aoede · unary → streaming")
xs=np.arange(2);w=.34
for j,(lab,d,hatch,al) in enumerate([("Unary",a["unary"],"///",.4),("Streaming",a["streaming"],None,1)]):
    vals=[d["first_playable_ms"],d["total_ms"]]
    x.bar(xs+(j-.5)*w,vals,w*.92,color=COLOR["ao"],alpha=al,hatch=hatch,edgecolor=COLOR["ao"],label=lab)
    for xx,v in zip(xs+(j-.5)*w,vals):x.annotate(fmt(v),(xx,v),xytext=(0,3),textcoords="offset points",ha="center",fontsize=9.5)
x.set_xticks(xs,["Âm thanh đầu tiên","Tổng do adapter báo"]);x.set_ylim(0,2200);x.set_ylabel("ms ↓");x.legend(fontsize=9,loc="upper right");x.grid(axis="y",alpha=.18)
title(y,"TTS streaming · cùng câu, cùng VM, chạy lần lượt")
bars(y,["vn","ao"],[710,291],"Đến âm thanh đầu tiên (ms) ↓",0,920)
export(fig,"06-tts-synthesis")

# 07. Interaction timelines; each panel keeps its own origin and run.
fig,(p,q,r)=layout(3,w=11.4,h=3.9)
title(p,"Đầu vào · Đà Nẵng, 3 lượt")
ks=["c2","fp","int"];commit=[1503,493,514];vad=[418,406,454]
yy=np.arange(3)
p.barh(yy,commit,height=.5,color=[COLOR[k] for k in ks],alpha=.85)
p.scatter(vad,yy,marker="D",s=42,color="white",edgecolor=INK,zorder=4,label="Máy báo hết lời")
for i,(cm,vd) in enumerate(zip(commit,vad)):p.annotate(f"commit {fmt(cm)}",(cm,i),xytext=(4,0),textcoords="offset points",va="center",fontsize=9)
p.set_yticks(yy,[MODELS[k] for k in ks]);p.invert_yaxis();p.set_xlim(0,2000);p.set_xlabel("Từ cuối lời (ms) ↓");p.legend(loc="lower right",fontsize=8.6);p.grid(axis="x",alpha=.18)
title(q,"Chỉ đoạn TTS · LiveKit, 1 lượt")
xs=[0,179.3,369,554.9];ys=[0,1,2,3]
q.plot(xs,ys,"-o",color=COLOR["ao"],lw=1.6)
for xx,yv in zip(xs,ys):q.annotate(fmt(xx,1),(xx,yv),xytext=(7,-3),textcoords="offset points",fontsize=9)
q.set_yticks(ys,["Yêu cầu TTS","PCM đầu","Bắt đầu phát lên LiveKit","Client nhận tiếng"]);q.invert_yaxis();q.set_xlim(-30,720);q.set_xlabel("Từ lúc gửi yêu cầu TTS (ms) ↓");q.grid(axis="x",alpha=.18)
title(r,"QA toàn đường · 5 lượt, Aoede unary")
bars(r,["ao"]*5,qa_values,"Cuối lời khách → client nhận tiếng agent (s) ↓",3,24,[f"Lượt {i}" for i in range(1,6)])
export(fig,"07-interaction-timeline")
# Traceability table. Preserve separate measurement populations and boundaries.
rows=[]
def rec(metric,value,unit,model,data,n,boundary,key,notes=""):
    rows.append([metric,value,unit,model,data,n,boundary,(("benchmark/" + S[key].relative_to(B).as_posix()) if S[key].is_relative_to(B) else ("repo/" + S[key].relative_to(W).as_posix())),notes])
for dataset,n,values,src in [
 ("400 tiếng nói thật",400,{"c3":(7.41,5.36),"fp":(9.70,6.29),"cf":(11.61,7.97)},"real"),
 ("85 tổng hợp có cặp",85,{"c3":(6.48,3.08),"fp":(13.37,6.56),"cf":(9.48,5.83)},"hw"),
 ("585 mở rộng",585,{"c2":(9.12,6.35),"c3":(7.72,5.57),"fp":(10.07,6.33)},"c2"),
 ("100 GigaSpeech2 lịch sử",100,{"c3":(9.68,7.50),"fp":(10.71,6.42),"int":(11.77,7.47)},"old"),
 ("50 LiveKit đã chỉnh finalization",50,{"c2":(9.30,round(454/7507*100,2)),"fp":(9.70,round(464/7507*100,2)),"int":(10.73,round(541/7507*100,2))},"c")]:
    for key,(sy,ce) in values.items():
        use_src="hw" if dataset.startswith("400") and key=="cf" else "c2" if dataset.startswith("50") and key=="c2" else src
        for name,v in (("SyER",sy),("CER",ce)):
            rec(name,v,"%",MODELS[key],dataset,n,"Transcript → tham chiếu chuẩn hóa",use_src,
                "Chirp 2 là baseline lịch sử, cùng input, pipeline khác" if dataset.startswith("50") and key=="c2" else "")
for model,ds,n,v,lo,hi,k in [
 ("VietNote FP32 − Chirp 3","400 tiếng nói thật",400,2.29,1.47,3.09,"real"),
 ("VietNote FP32 − Chirp 3","85 tổng hợp",85,6.89,4.54,9.44,"old"),
 ("VietNote FP32 − Chirp 2","50 panel",50,.40,-1.12,1.94,"c"),
 ("VietNote INT8 − Chirp 2","50 panel",50,1.44,-.36,3.32,"c")]:
    rec("Chênh SyER",v,"đpt",model,ds,n,"Ghép cặp; bootstrap theo cụm",k,f"CI95% [{lo};{hi}]")
for model,score,key in [("Chirp 2",23,"c2"),("Chirp 3",28,"hw"),("VietNote FP32",17,"hw"),("ChunkFormer",20,"hw")]:
    rec("Address Exact Match",score,"đúng",model,"85 tổng hợp","34 clip có nhãn","Thực thể địa chỉ trong transcript",key,"Chirp 2 là lượt MỚI; Chirp 3 28/34, FP32 17/34 là lượt lịch sử khác pacing/finalization" if model in ("Chirp 2","Chirp 3","VietNote FP32") else "Decode offline")
for model,value,k in [("Chirp 2",4,"c2"),("VietNote FP32",3,"c"),("VietNote INT8",3,"c")]:
    rec("Address Exact Match",value,"đúng",model,"50 panel","7 clip có nhãn","Thực thể địa chỉ trong transcript",k)
for model,cle,noisy in [("Chirp 3",6.42,6.57),("VietNote FP32",11.20,16.53)]:
    for cond,val,n in [("sạch",cle,50),("nhiễu",noisy,35)]:
        rec("SyER",val,"%",model,f"85 tổng hợp · {cond}",n,"Theo điều kiện input","old")
for label,key,p50,p95 in [("VietNote FP32","fp",168,331),("VietNote INT8","int",156,306)]:
    for metric,value in [("Finalization p50",p50),("Finalization p95",p95)]:
        rec(metric,value,"ms",label,"50 LiveKit","51 finals","Flush → decode final","c")
for label,value in [("VietNote FP32",1250),("Chirp 3",1728)]:
    rec("Finalization p95",value,"ms",label,"85 tổng hợp","81 cặp đủ timing","Mốc cuối lời theo VAD → stream drain","old")
for label,value in [("VietNote FP32",789),("VietNote INT8",611)]:
    rec("Peak RSS",value,"MB",label,"50 LiveKit",50,"Toàn tiến trình Python","cnotes")
for label,eos,fin,commit in [(200,570,1640,1648),(300,785,1946,1972),(500,932,1752,1783)]:
    for name,value,bound in [("VAD EOS",eos,"END_OF_SPEECH"),("STT final",fin,"Google final"),("Turn commit",commit,"AgentSession commit")]:
        rec(name,value,"ms","Chirp 2 · "+str(label)+"/"+str(label),"Đà Nẵng",1,"Cuối lời RMS → "+bound,"end")
rec("Turn commit baseline",2176,"ms","Chirp 2 · 1000 ms","Đà Nẵng",1,"Cuối lời RMS → AgentSession commit","end","Lượt trước, đối chiếu quan sát")
rec("Turn commit delta",528,"ms","Chirp 2 · 1000→200 ms","Đà Nẵng","1 lượt/cấu hình","Cuối lời RMS → AgentSession commit","end","24,3% giảm quan sát, khác lượt")
for key,commit,im,vad,final in [
 ("c2",1503,6229,418,1081),("fp",493,894,406,75),("int",514,873,454,57)]:
    for metric,value,bound in [("Turn commit p50",commit,"Cuối lời RMS → commit"),("Interim đầu p50",im,"Frame có lời đầu → interim"),("VAD EOS p50",vad,"Cuối lời RMS → VAD EOS"),("VAD đến STT final p50",final,"VAD EOS → STT final")]:
        rec(metric,value,"ms",MODELS[key],"Đà Nẵng · 200/200/1000","3 lần lặp cùng 1 WAV",bound,"triples")
for label,val in [("VietNote FP32",1010),("VietNote INT8",989)]:
    rec("Turn commit giảm so với Chirp 2",val,"ms",label,"Đà Nẵng · 200/200/1000","3 lần lặp cùng 1 WAV mỗi arm","Cuối lời RMS → commit","triples")
rec("Tăng thời gian khi thêm padding",42.4,"ms","VietNote FP32","Đà Nẵng",1,"Chèn PCM → transcript final; chênh 640 so với 0 ms","pad")
for k in ("unary","streaming"):
    for name,f,unit in [("First playable PCM","first_playable_ms","ms"),("Tổng tổng hợp do adapter báo","total_ms","ms"),("CER qua ASR","cer","%"),("SyER qua ASR","syer","%")]:
        rec(name,round(a[k][f],2),unit,"Aoede "+k,"Một câu báo giá",1,"Adapter; "+("khung PCM 20 ms đầu" if f=="first_playable_ms" else "metric nguồn"),"tts")
for key,values in [("vn",(710,15492,24.92,.622,1493,116.6,35)),("ao",(291,3710,30.72,.121,117,.31,131))]:
    for (metric,unit),v in zip([("First playable PCM","ms"),("Synthesis Latency (tổng do adapter/runner báo)","ms"),("Thời lượng audio","s"),("RTF","x"),("RAM đỉnh tiến trình","MiB"),("CPU time tiến trình","s"),("Số chunk","chunk")],values):
        rec(metric,v,unit,MODELS[key],"Một câu 447 ký tự",1,"Synthesis trên cùng VM; PCM 16 kHz; chạy lần lượt","e","Aoede CPU/RAM chỉ là tiến trình client (dịch vụ cloud không đo); không so trực tiếp với VieNeu" if key=="ao" else "Tổng do runner báo, khác mốc PCM đầu")
for m,val,bound in [("First playable PCM",179.3,"TTS request → PCM đầu"),("Publish onset",369.0,"TTS request → frame send có tín hiệu"),("First signal at receiver",554.9,"TTS request → PCM client RMS ≥104"),("Publish-to-receive",186,"Audio publish → audio receive vượt ngưỡng")]:
    rec(m,val,"ms","Aoede + LiveKit","Một câu 447 ký tự",1,bound,"graw","Cùng đồng hồ perf_counter_ns; không có DAC"+("; Audio Delivery Latency; đường vận chuyển/jitter, chưa tách riêng hàng đợi" if m=="Publish-to-receive" else ""))
for i,z in enumerate(qa_values,1):
    rec("Client first signal lượt "+str(i),z,"s","QA WebSocket","Một fixture tích hợp",1,"PCM cuối có lời gửi → PCM phản hồi có tín hiệu nhận","qraw","Lịch sử QA 30/11: đường đầy đủ gồm STT + xử lý agent + TTS + truyền về client; không tách riêng agent; không đo DAC")
for label,ds,key in [("Aoede + LiveKit","Replay TTS đầu ra","g"),("QA WebSocket","Một fixture tích hợp","qa")]:
    rec("Thiết bị bắt đầu phát","N/A","ms",label,ds,0,"Đầu ra thiết bị phát",""+key,"Không có timestamp thiết bị")
for model,clean,noisy in [("VietNote FP32",11.55,16.53),("Chirp 3",7.57,6.57)]:
    for cond,value in [("sạch",clean),("nhiễu",noisy)]:
        rec("SyER trên lát sạch/nhiễu ghép",value,"%",model,"35 cặp tổng hợp cùng lời gốc · "+cond,35,"Transcript → tham chiếu chuẩn hóa","old")
for field,name in [("first_playable_ms","Giảm đến PCM đầu"),("total_ms","Giảm tổng thời gian tổng hợp")]:
    ratio=100*(1-a["streaming"][field]/a["unary"][field])
    rec(name,round(ratio,2),"%","Aoede streaming so với unary","Một câu báo giá",1,"Cùng chỉ số gốc giữa hai arm","tts")
for label,ms in [("VietNote FP32",493),("VietNote INT8",514)]:
    rec("Giảm turn commit so với Chirp 2",round(100*(1-ms/1503),2),"%",label,"Đà Nẵng, cùng WebRTC và endpointing","3 lần lặp mỗi arm","Cuối lời RMS → commit","triples")
rec("Giảm p95 finalization",27.69,"%","VietNote FP32 so với Chirp 3","85 tổng hợp","81 cặp đủ timing","Cuối lời VAD → drain","old")
rec("Queue publish",100,"ms","LiveKit","Replay Aoede",1,"Capacity cấu hình","g")
rec("Khoảng hở frame nhận >40 ms",0,"lần","LiveKit","Replay Aoede",1,"AudioStream phía nhận","g")

# Rows added for the restructured report: derived deltas, percentages and explicit Not Evaluated / Not Verified cells.
for model,hits in [("Chirp 2",23),("Chirp 3",28),("VietNote FP32",17),("ChunkFormer",20)]:
    rec("Address Exact Match",round(100*hits/34,1),"%",model,"85 tổng hợp","34 clip có nhãn","Thực thể địa chỉ trong transcript","c2" if model=="Chirp 2" else "hw","Tỉ lệ = số đúng / 34")
rec("Chênh Address EM",round(100*17/34-100*28/34,1),"đpt","VietNote FP32 − Chirp 3","85 tổng hợp","34 clip có nhãn","Thực thể địa chỉ trong transcript","hw","17/34 − 28/34")
for name,delta,model in [("Chênh CER",round(6.29-5.36,2),"VietNote FP32 − Chirp 3 · 400 thật"),("Chênh CER",round(6.56-3.08,2),"VietNote FP32 − Chirp 3 · 85 tổng hợp")]:
    rec(name,delta,"đpt",model,"theo mô hình","400/85","Hiệu hai giá trị đã công bố","real" if "400" in model else "hw","Tính từ CER hiển thị")
rec("Chênh SyER nhiễu",round(16.53-6.57,2),"đpt","VietNote FP32 − Chirp 3","85 tổng hợp · 35 cặp nhiễu",35,"Transcript → tham chiếu chuẩn hóa","old","16,53 − 6,57")
for model,cl,no in [("VietNote FP32",11.55,16.53),("Chirp 3",7.57,6.57)]:
    rec("Độ nhạy nhiễu (nhiễu − sạch)",round(no-cl,2),"đpt",model,"35 cặp tổng hợp cùng lời gốc",35,"Transcript → tham chiếu chuẩn hóa","old","Một lát tổng hợp; không có CI")
rec("Giảm Peak RSS INT8 so với FP32",round(100*(1-611/789),2),"%","VietNote INT8","50 LiveKit",50,"Toàn tiến trình Python","cnotes","789 → 611 MB")
rec("Giảm Peak RSS INT8 so với FP32",789-611,"MB","VietNote INT8","50 LiveKit",50,"Toàn tiến trình Python","cnotes")
rec("Giảm finalization p95",1728-1250,"ms","VietNote FP32 so với Chirp 3","85 tổng hợp","81 cặp đủ timing","Cuối lời VAD → drain","old")
rec("Giảm turn commit endpointing 1000→200 ms",round(100*(1-1648/2176),2),"%","Chirp 2","Đà Nẵng","1 lượt/cấu hình","Cuối lời RMS → AgentSession commit","end","Khác lượt; không phải A/B lặp")
rec("Chênh finalization p50 INT8 − FP32",156-168,"ms","VietNote INT8","50 LiveKit","51 finals","Flush → decode final","c")
rec("Chênh finalization p95 INT8 − FP32",306-331,"ms","VietNote INT8","50 LiveKit","51 finals","Flush → decode final","c")
for field,name in [("first_playable_ms","Giảm đến PCM đầu (ms)"),("total_ms","Giảm tổng thời gian tổng hợp (ms)")]:
    rec(name,round(a["unary"][field]-a["streaming"][field],1),"ms","Aoede streaming so với unary","Một câu báo giá",1,"Cùng chỉ số gốc giữa hai arm","tts")
rec("Chênh PCM đầu VieNeuTTS − Aoede",710-291,"ms","Aoede streaming","Một câu 447 ký tự",1,"Synthesis trên cùng VM; PCM 16 kHz","e","Hai nhà cung cấp chạy lần lượt (VieNeu rồi Aoede), tiến trình riêng, không phải trước/sau")
rec("Giảm PCM đầu Aoede so với VieNeuTTS",round(100*(1-291/710),2),"%","Aoede streaming","Một câu 447 ký tự",1,"Synthesis trên cùng VM; PCM 16 kHz","e")
rec("Client first signal QA · trung vị 5 lượt",median(qa_values),"s","QA WebSocket","Một fixture tích hợp",5,"PCM cuối có lời gửi → PCM phản hồi có tín hiệu nhận","qraw","Đường đầy đủ lịch sử: STT + xử lý agent + TTS + truyền về; KHÁC 554,9 ms (chỉ từ yêu cầu TTS); khoảng 4,062–18,997 s")
for metric,model,ds,bound,key,why in [
 ("Address EM","VietNote INT8","85 tổng hợp","Thực thể địa chỉ trong transcript","hw","Not Evaluated: chưa chấm INT8 trên 34 clip"),
 ("SyER 400 thật","Chirp 2","400 thật","Transcript → tham chiếu chuẩn hóa","c2","Số tổng 400 clip không được công bố; báo cáo Chirp 2 tách riêng 500 tiếng thật (9,05%) và 85 tổng hợp (10,37%)"),
 ("SyER 400 thật / 85 tổng hợp","VietNote INT8","400 thật và 85 tổng hợp","Transcript → tham chiếu chuẩn hóa","hw","Not Evaluated"),
 ("SyER sạch/nhiễu ghép","Chirp 2, VietNote INT8, ChunkFormer","35 cặp tổng hợp","Transcript → tham chiếu chuẩn hóa","old","Not Evaluated"),
 ("Streaming latency","ChunkFormer","85 tổng hợp","Cuối lời → commit","hw","Not Evaluated: độ chính xác dùng decode offline; chưa có số streaming so sánh được"),
  ("Streaming trên QA WebSocket cùng mốc","Aoede streaming","Một fixture tích hợp","PCM cuối có lời → PCM phản hồi có tín hiệu","qa","Not Evaluated: chưa có lượt QA streaming cùng mốc với baseline unary"),
 ("Chất lượng nghe / phát âm TTS","Aoede, VieNeuTTS","Một câu","Đánh giá nghe độc lập","e","Not Evaluated"),
 ("Cuối lời → loa phát","Pipeline tối ưu","Một lượt","Cuối lời → thiết bị phát","g","Not Verified: không có timestamp thiết bị; PCM tại client không được dùng thay thế")]:
    rec(metric,"N/A","N/A",model,ds,0,bound,key,why)
rec("Syllable Error Rate (SyER)",10.37,"%","Chirp 2 (lượt mới)","85 tổng hợp",85,"Transcript → tham chiếu chuẩn hóa","c2","Có trong báo cáo Chirp 2 mục 4; khác pacing/finalization với Chirp 3 và FP32 lịch sử")
rec("Character Error Rate (CER)",4.52,"%","Chirp 2 (lượt mới)","85 tổng hợp",85,"Transcript → tham chiếu chuẩn hóa","c2","Cùng nguồn; so sánh với số lịch sử chỉ mang tính tham chiếu")
rec("Syllable Error Rate (SyER)",9.05,"%","Chirp 2 (lượt mới)","500 tiếng thật",500,"Transcript → tham chiếu chuẩn hóa","c2","Phạm vi riêng 500 clip thật (không phải 400); Chirp 3 lịch sử 7,80%, VietNote 9,87% cùng bảng")
rec("Character Error Rate (CER)",6.47,"%","Chirp 2 (lượt mới)","500 tiếng thật",500,"Transcript → tham chiếu chuẩn hóa","c2","Phạm vi riêng 500 clip thật")
rec("Endpointing Latency",570,"ms","Chirp 2 · 200/200 ms","Đà Nẵng",1,"Cuối lời (ước lượng RMS) → VAD báo hết lời","end","Một lượt mỗi cấu hình, cùng WAV; tách khỏi Speech-to-Commit")
rec("Endpointing Latency",932,"ms","Chirp 2 · 500/500 ms","Đà Nẵng",1,"Cuối lời (ước lượng RMS) → VAD báo hết lời","end","Một lượt mỗi cấu hình, cùng WAV; commit cùng lượt 1.783 ms")
rec("Audio Delivery Latency",186.0,"ms","Aoede + LiveKit","Một câu 447 ký tự",1,"Publish → receiver","graw","Một replay; đường vận chuyển/jitter, chưa tách riêng hàng đợi")
rec("Synthesis Latency (tổng do adapter/runner báo)",15492,"ms","VieNeuTTS","Một câu 447 ký tự",1,"Synthesis trên VM","e_v","Chạy lần lượt; khác mốc First playable audio")
rec("Synthesis Latency (tổng do adapter/runner báo)",3710,"ms","Aoede streaming","Một câu 447 ký tự",1,"Synthesis trên VM","e_a","Chạy lần lượt; client-side; khác mốc First playable audio")
rec("Agent Processing Latency","N/A","N/A","AI Agent","Pipeline voice",0,"Transcript → câu trả lời","qa","Not Evaluated: chưa đo riêng; 7,503 s của QA đã gồm cả agent nhưng không tách")
rec("Streaming latency có thể so sánh","N/A","N/A","ChunkFormer","85 tổng hợp",0,"Cuối lời → commit","hw","Not Evaluated: độ chính xác dùng decode offline")
rec("Buffered LiveKit functional smoke",5,"fixture đạt","ChunkFormer","WS2 functional smoke",5,"Một lần giải mã sau khi đủ audio của lượt","cf_native","5/5 trong lượt 05, kèm disconnect control, không phải latency streaming")
with (O/"METRICS-SOURCES.csv").open("w",newline="",encoding="utf-8-sig") as f:
    out=csv.writer(f)
    out.writerow(["metric","value","unit","model","dataset","sample_size","measurement_boundary","source_artifact","notes"])
    out.writerows(rows)

# ---- Report renderer (HTML + Markdown from one content source) ----
import re
def link(label,key):
    p=S[key]
    return escape(label), label
H=[];M=[]
def badge(s):
    s=escape(s)
    return re.sub(r"(Not Evaluated|Not Verified)",r'<span class="ne">\1</span>',s)
def title_block():
    H.append('<header><div class="product">GSM-08 · VOICE EVALUATION</div><h1>Đánh giá và tối ưu voice pipeline</h1>'
             '<p>Tiếng Việt · Streaming STT và TTS · Báo cáo cho product reviewer</p></header>')
    M.extend(["# GSM-08 · Đánh giá và tối ưu voice pipeline","","Tiếng Việt · Streaming STT và TTS · Báo cáo cho product reviewer",""])
def section(i,label):
    H.append(f'<section id="s{i}"><h2><span>{i:02}</span> {escape(label)}</h2>')
    M.extend([f"## {i:02}. {label}",""])
def sub(label):
    H.append(f"<h3>{escape(label)}</h3>");M.extend([f"### {label}",""])
def close():H.append("</section>")
def para(s,*sources):
    l=[link(*v) for v in sources]
    H.append("<p>"+badge(s)+(" <span class='refs'>"+" · ".join(v[0] for v in l)+"</span>" if l else "")+"</p>")
    M.append(s+(" "+" · ".join(v[1] for v in l) if l else ""));M.append("")
def bullets(items):
    H.append("<ul>"+"".join(f"<li>{badge(i)}</li>" for i in items)+"</ul>")
    M.extend(f"- {i}" for i in items);M.append("")
def table(headers,rows,cls=""):
    H.append(f'<div class="table-wrap"><table class="{cls}"><thead><tr>'+''.join(f'<th scope="col">{escape(x)}</th>' for x in headers)
             +'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{badge(x)}</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table></div>')
    M.extend(["| "+" | ".join(headers)+" |","| "+" | ".join("---" for _ in headers)+" |"])
    M.extend("| "+" | ".join(x.replace("|","/") for x in row)+" |" for row in rows);M.append("")
def fig(num,caption,*sources):
    l=[link(*v) for v in sources]
    A=f"figures/{num}"
    H.append(f'<figure><img src="{A}.svg" alt="{escape(caption,quote=True)}">'
             f'<figcaption>{escape(caption)} <span class="refs">Nguồn: '+" · ".join(v[0] for v in l)+"</span></figcaption></figure>")
    M.extend([f"![{caption}]({A}.svg)","",caption+" Nguồn: "+" · ".join(v[1] for v in l),""])
def kpis(items):
    out=[]
    for it in items:
        out.append(f'<article><h3>{escape(it["metric"])}</h3><strong>{escape(it["value"])}</strong>'
                   f'<p class="delta">{escape(it["delta"])}</p><p>{escape(it["impact"])}</p><small>Phạm vi: {escape(it["scope"])}</small></article>')
        M.append(f"- **{it['metric']}** · **{it['value']}** · {it['delta']}  ")
        M.append(f"  Tác động người dùng: {it['impact']}  ")
        M.append(f"  Phạm vi: {it['scope']}")
    H.append('<div class="kpis">'+"".join(out)+"</div>");M.append("")

# derived numbers (single source for all text)
red=lambda b,c:100*(1-c/b)
P_commit_fp=red(1503,493);P_commit_int=red(1503,514);P_end=red(2176,1648);P_fin=red(1728,1250)
P_fp_ao=red(a["unary"]["first_playable_ms"],a["streaming"]["first_playable_ms"]);P_tot_ao=red(a["unary"]["total_ms"],a["streaming"]["total_ms"])
P_rss=red(789,611);P_tts=red(710,291)
U1=a["unary"]["first_playable_ms"];S1=a["streaming"]["first_playable_ms"];U2=a["unary"]["total_ms"];S2=a["streaming"]["total_ms"]
pc=lambda v,p=1:fmt(v,p)+"%"
print("derived:",[round(x,2) for x in (P_commit_fp,P_commit_int,P_end,P_fin,P_fp_ao,P_tot_ao,P_rss,P_tts)],round(U1,1),round(S1,1),round(U2,1),round(S2,1))

title_block()
H.append('<nav aria-label="Nội dung">'+' '.join(f'<a href="#s{i}">{i:02} {x}</a>' for i,x in enumerate(
    ["Tóm tắt","Chỉ số và kết quả","Pipeline","Nhận dạng","Độ trễ","Tổng hợp","Timeline","Khuyến nghị","Phụ lục"],1))+'</nav>')
P_ep=red(932,570)

# 01 ----------------------------------------------------------------
section(1,"Executive Summary")
para("Bài toán: trong ứng dụng đặt xe bằng giọng nói, khách nói điểm đón và điểm đến. Hệ thống phải nhận dạng đúng hai địa chỉ (STT, chuyển giọng nói thành chữ), rồi trả lời bằng giọng nói (TTS, chuyển chữ thành giọng nói) mà không để khách chờ lâu. Báo cáo đo hai việc: nhận dạng địa chỉ có đúng không, và khách phải chờ bao lâu trước khi hệ thống chốt lời nói và bắt đầu phát phản hồi.")
para(f"Kết quả chính: trên một file WAV, giữ nguyên cách chốt lượt nói và đổi Chirp 2 sang VietNote FP32 tương ứng với mức giảm Speech-to-Commit Latency từ 1.503 xuống 493 ms (−{pc(P_commit_fp)}). Mức giảm này độc lập với việc Aoede phát giọng theo luồng (streaming), vốn chỉ thuộc phần tạo giọng nói. Chirp 3 vẫn nhận dạng chính xác hơn VietNote FP32 trên tiếng thật và trên địa chỉ. Chưa có một phép đo liền mạch từ lúc khách dứt lời đến lúc nghe tiếng ở loa. Đây là kết quả đánh giá, không hàm ý hệ thống đã triển khai production.")
kpis([
 dict(metric="Speech-to-Commit Latency (p50)",value="1.503 → 493 ms",delta=f"−1.010 ms · −{pc(P_commit_fp)} (Chirp 2 → VietNote FP32)",impact="Từ lúc khách dứt lời đến lúc agent nhận được câu chữ cuối, ngắn hơn khoảng 1 giây.",scope="1 WAV Đà Nẵng, 3 lượt mỗi mô hình, cùng cài đặt chốt lượt. Chirp 3 không có trong lượt này."),
 dict(metric="First Playable Audio Latency (Aoede)",value=f"{fmt(U1)} → {fmt(S1)} ms",delta=f"−{fmt(round(U1)-round(S1))} ms · −{pc(P_fp_ao)} (unary → streaming)",impact="Âm thanh phản hồi đầu tiên rời khỏi bộ tạo giọng sớm hơn; chưa phải lúc khách nghe thấy.",scope="1 câu báo giá, 1 lượt mỗi chế độ, đo tại adapter."),
 dict(metric="Syllable Error Rate (SyER)",value="7,41% vs 9,70%",delta="VietNote FP32 cao hơn Chirp 3 +2,29 đpt (CI 95% +1,47 đến +3,09)",impact="Bản chạy tại chỗ còn sai nhiều âm tiết hơn khi nghe giọng thật.",scope="400 clip tiếng thật, cùng audio và tham chiếu, Chirp 3 vs VietNote FP32."),
 dict(metric="Address Exact Match",value="28/34 vs 17/34",delta="VietNote FP32 kém Chirp 3 −32,4 đpt",impact="Địa chỉ là dữ liệu cốt lõi của đặt xe; FP32 sai địa chỉ nhiều hơn rõ rệt.",scope="34 clip tổng hợp có nhãn; hai số này là lượt lịch sử. Chirp 2 (lượt mới) đạt 23/34, khác pacing."),
 dict(metric="Request-to-Client Signal Latency (TTS only)",value="554,9 ms",delta="Không có baseline cùng mốc (Not Evaluated)",impact="Chỉ tính từ lúc gửi yêu cầu TTS; không gồm nhận dạng và xử lý agent.",scope="1 lượt Aoede → LiveKit; không phải thiết bị phát (Not Verified)."),
])
para("Cần quyết định: giữ Chirp 3 cho độ chính xác, thử VietNote FP32 như đường độ trễ thấp có điều kiện, và đưa Aoede streaming vào thử nghiệm. Chi tiết ở mục 08.")
close()

# 02 ----------------------------------------------------------------
section(2,"Evaluation Metrics & Results")
para("Cột Scope của từng dòng ghi rõ quần thể và loại so sánh. Một số dòng so sánh trên cùng đầu vào; một số dòng so hai lượt chạy khác nhau hoặc một baseline lịch sử; dòng ghi Không so được thì hai số có mốc đo khác nhau. Giá trị tính từ số chưa làm tròn có thể lệch 0,01 so với hiệu số hiển thị. Not Evaluated nghĩa là chưa chạy phép đo. Not Verified nghĩa là có dữ liệu gần mốc nhưng chưa xác nhận đúng mốc, và không dùng số gần đó thay thế.")
HDR=["Category","Metric","Baseline","Candidate","Improvement","Scope","Ý nghĩa"]
T2=[
 ["Recognition","Syllable Error Rate (SyER)","7,41% (Chirp 3)","9,70% (VietNote FP32)","+2,29 đpt, kém hơn · CI +1,47…+3,09","400 clip tiếng thật · cùng input, ghép cặp","Tỉ lệ âm tiết sai so với câu chuẩn; thấp hơn là tốt."],
 ["Recognition","Character Error Rate (CER)","5,36% (Chirp 3)","6,29% (VietNote FP32)","+0,93 đpt, kém hơn","400 clip tiếng thật · cùng input, ghép cặp","Tỉ lệ ký tự sai; thấp hơn là tốt."],
 ["Recognition","Syllable Error Rate (SyER)","6,48% (Chirp 3)","13,37% (VietNote FP32)","+6,89 đpt, kém hơn · CI +4,54…+9,44","85 clip đặt xe tổng hợp · cùng input, ghép cặp","Cùng chỉ số trên câu đặt xe có chủ đích."],
 ["Recognition","Character Error Rate (CER)","3,08% (Chirp 3)","6,56% (VietNote FP32)","+3,48 đpt, kém hơn","85 clip đặt xe tổng hợp · cùng input, ghép cặp","Cùng chỉ số ở mức ký tự."],
 ["Recognition","Syllable Error Rate (SyER)","6,48% (Chirp 3, lịch sử)","10,37% (Chirp 2, lượt mới)","Không tính chênh: pacing và finalization khác","85 clip tổng hợp · lượt Chirp 2 mới vs lịch sử","Số Chirp 2 có trong báo cáo Chirp 2 (mục 4); chỉ để tham chiếu. CER Chirp 2 4,52%."],
 ["Recognition","Syllable Error Rate (SyER)","Chirp 2: 400 clip không công bố riêng","Chirp 2, 500 tiếng thật: 9,05% (Chirp 3 7,80%, VietNote 9,87%)","Không so với dòng 400 clip","500 clip tiếng thật · phạm vi riêng, lượt mới vs lịch sử","Số 500 clip thuộc quần thể khác 400 clip; không gộp."],
 ["Recognition","SyER / CER","Chirp 2 · 9,30% / 6,05%","VietNote FP32 · 9,70% / 6,18%","SyER +0,40 đpt · CI −1,12…+1,94, chứa 0","50 clip LiveKit · cùng input, Chirp 2 là baseline lịch sử","Hai pipeline khác nhau; chênh lệch chưa khác 0."],
 ["Recognition","SyER / CER","Chirp 2 · 9,30% / 6,05%","VietNote INT8 · 10,73% / 7,21%","SyER +1,44 đpt · CI −0,36…+3,32, chứa 0","50 clip LiveKit · cùng input, Chirp 2 là baseline lịch sử","INT8 là bản lượng tử hóa (nén) nhẹ hơn của FP32."],
 ["Recognition","Address Exact Match","28/34 · 82,4% (Chirp 3, lịch sử)","17/34 · 50,0% (VietNote FP32, lịch sử)","−32,4 đpt, kém hơn","34 clip tổng hợp có nhãn · cùng lượt lịch sử","Địa chỉ đúng hoàn toàn mới tính là đúng."],
 ["Recognition","Address Exact Match","28/34 và 17/34 (lịch sử)","23/34 · 67,6% (Chirp 2, lượt mới) · 20/34 · 58,8% (ChunkFormer, offline)","Không xếp hạng trực tiếp: lượt mới vs lịch sử, pacing và finalization khác","34 clip tổng hợp có nhãn","Chirp 2 chạy sau, cách cấp audio và chốt stream khác lượt lịch sử."],
 ["Noise","SyER nhiễu","6,57% (Chirp 3)","16,53% (VietNote FP32)","+9,96 đpt, kém hơn","35 cặp tổng hợp nhiễu · lượt lịch sử","Lỗi khi cùng câu gốc bị trộn nhiễu."],
 ["Noise","Độ nhạy nhiễu (nhiễu − sạch)","−1,00 đpt (Chirp 3)","+4,98 đpt (VietNote FP32)","FP32 nhạy nhiễu hơn 5,98 đpt","35 cặp cùng câu gốc · một lát, không có CI","Mức SyER tăng khi thêm nhiễu."],
 ["Noise","SyER sạch/nhiễu ghép","Chirp 2, INT8, ChunkFormer","Not Evaluated","—","35 cặp","Chưa chạy trên lát nhiễu ghép."],
 ["Latency","Speech-to-Commit Latency (p50)","1.503 ms (Chirp 2)","493 ms (FP32) · 514 ms (INT8)",f"−1.010 ms (−{pc(P_commit_fp)}) · −989 ms (−{pc(P_commit_int)})","1 WAV Đà Nẵng, 3 lượt/mô hình · cùng cài đặt chốt lượt; không có Chirp 3","Từ lúc khách dứt lời đến lúc hệ thống chốt lượt để agent nhận câu chữ."],
 ["Latency","Endpointing Latency","932 ms (500/500 ms)","570 ms (200/200 ms)",f"−362 ms (−{pc(P_ep)})","Chirp 2, Đà Nẵng · 1 lượt mỗi cấu hình, cùng WAV","Từ lúc dứt lời đến lúc máy báo hết lời; tách khỏi Speech-to-Commit."],
 ["Latency","Speech-to-Commit Latency (cùng hai lượt trên)","1.783 ms (500/500 ms)","1.648 ms (200/200 ms)","−135 ms; không đơn điệu, nhiễu do 1 lượt","Chirp 2, Đà Nẵng · 1 lượt mỗi cấu hình, cùng WAV","Phần chờ kết quả cuối của Google chiếm phần lớn và dao động giữa các lượt."],
 ["Latency","Speech-to-Commit Latency (quan sát)","2.176 ms (ngưỡng 1.000 ms)","1.648 ms (200/200 ms)",f"−528 ms (−{pc(P_end)}), khác lượt","Chirp 2 · 1 lượt/cấu hình, lượt khác nhau","Chỉ là quan sát, không phải A/B lặp."],
 ["Latency","Finalization Latency (p95)","1.728 ms (Chirp 3)","1.250 ms (VietNote FP32)",f"−478 ms (−{pc(P_fin)})","85 clip tổng hợp, 81 cặp đủ timing · cùng input, ghép cặp","Từ cuối lời đến transcript cuối của stream."],
 ["Latency","Finalization Latency (p50 / p95)","168 / 331 ms (FP32)","156 / 306 ms (INT8)","−12 / −25 ms","50 clip LiveKit, 51 final · cùng input","Từ lúc đóng luồng nhận dạng đến kết quả cuối."],
 ["Latency","Streaming latency so sánh được","ChunkFormer","Not Evaluated","—","—","Độ chính xác dùng decode offline; chưa có số streaming so sánh được."],
 ["Resource","Peak Memory (RSS)","789 MB (FP32)","611 MB (INT8)",f"−178 MB (−{pc(P_rss)})","50 clip LiveKit · cùng input","RAM đỉnh của tiến trình Python."],
 ["Synthesis","First Playable Audio Latency (Aoede)",f"{fmt(U1)} ms (unary)",f"{fmt(S1)} ms (streaming)",f"−{fmt(round(U1)-round(S1))} ms (−{pc(P_fp_ao)})","1 câu báo giá · 1 lượt mỗi chế độ","Thời điểm có 20 ms âm thanh đầu để phát."],
 ["Synthesis","Synthesis Latency (Aoede, tổng do adapter báo)",f"{fmt(U2)} ms (unary)",f"{fmt(S2)} ms (streaming)",f"−{fmt(round(U2)-round(S2))} ms (−{pc(P_tot_ao)})","1 câu báo giá · 1 lượt mỗi chế độ","Chỉ số tổng thời gian do runner ghi. Mốc này khác mốc có âm thanh đầu tiên."],
 ["Synthesis","First Playable Audio Latency (hai nhà cung cấp)","710 ms (VieNeuTTS)","291 ms (Aoede streaming)",f"−419 ms (−{pc(P_tts)})","1 câu 447 ký tự, cùng VM · chạy lần lượt, một lượt mỗi bên","Hai TTS chạy tuần tự trong tiến trình riêng, không chạy đồng thời."],
 ["Synthesis","Synthesis Latency on VM (tổng, 447 ký tự)","15.492 ms (VieNeuTTS)","3.710 ms (Aoede)","−11.782 ms (−76,1%)","1 câu 447 ký tự, cùng VM · chạy lần lượt","Tổng thời gian tổng hợp do adapter/runner báo; thời lượng WAV khác nhau (24,92 s vs 30,72 s)."],
 ["Synthesis","Real-Time Factor (RTF)","0,622 (VieNeuTTS)","0,121 (Aoede)","Aoede thấp hơn","1 câu 447 ký tự · chạy lần lượt","Thời gian tổng hợp chia thời lượng audio; dưới 1 là nhanh hơn thời gian thực."],
 ["Synthesis","Peak Memory / CPU time","1.493 MiB / 116,6 s (VieNeuTTS, cả mô hình)","117 MiB / 0,31 s (Aoede, chỉ tiến trình client)","Không so trực tiếp","1 câu 447 ký tự","Aoede chạy trên cloud; số này chỉ là phía client, không phải chi phí tổng hợp."],
 ["Synthesis","Chất lượng nghe / phát âm","Aoede, VieNeuTTS","Not Evaluated","—","—","Chưa có đánh giá nghe độc lập."],
 ["Delivery","Audio Delivery Latency (publish → receiver)","Chưa có baseline cùng mốc","186,0 ms (Aoede → LiveKit)","—","1 replay · đồng hồ chung","Từ lúc phát lên LiveKit đến lúc bên nhận có tiếng; chưa tách riêng nguyên nhân."],
 ["Delivery","Request-to-Client Signal Latency (TTS only)","Chưa có baseline cùng mốc","554,9 ms (Aoede → LiveKit)","—","1 lượt · chỉ tính từ yêu cầu TTS","Không gồm nhận dạng và xử lý agent; không phải lúc phát ra loa."],
 ["Delivery","QA Full-Path Client First-Signal Latency (lịch sử)","7,503 s trung vị (QA, Aoede unary)","Chưa đo QA streaming cùng mốc","Không so với 554,9 ms: khác mốc đầu","5 lượt QA lịch sử · đường đầy đủ","Gồm STT + xử lý agent + TTS + truyền về client, tính từ khung cuối có tiếng khách."],
 ["Delivery","Agent Processing Latency","Pipeline hiện tại","Not Evaluated","—","—","Chưa đo riêng; nằm lẫn trong 7,503 s của QA."],
 ["Delivery","Cuối lời → loa phát","Pipeline hiện tại","Not Verified","—","—","Không có timestamp thiết bị phát."],
]
table(HDR,T2,"metrics")
para("Cách đọc: đpt là điểm phần trăm. CI 95% là khoảng tin cậy; nếu khoảng chứa 0 thì chênh lệch chưa chắc khác 0. p50 và p95 là trung vị và mức mà 95% lượt đo nằm dưới. Các thuật ngữ còn lại có định nghĩa ở Phụ lục.")
close()

# 03 ----------------------------------------------------------------
section(3,"Pipeline & Optimization")
para("Báo cáo gồm ba lớp: baseline đã tích hợp, các thành phần đã đo riêng, và cấu hình đề xuất. Cấu hình đề xuất chưa được đo liền mạch ở một lượt duy nhất. Hình dưới chỉ ra luồng gồm: khách nói, STT, AI Agent, TTS, trả tiếng; VAD là bộ tự phát hiện lúc người nói dừng.")
fig("01-pipeline","Hình 1. Luồng voice và ba mức bằng chứng. Hàng Đề xuất là ghép các thành phần đã đo riêng; AI Agent là Not Evaluated.",("QA tích hợp","qa"),("Native session","native"),("Aoede adapter","tts_impl"),("RTC publish/receive","rtc"))
para("Có hai baseline khác nhau. Baseline QA tích hợp dùng Chirp 3 và Aoede unary (đợi tạo xong cả câu mới gửi) trên đường đầy đủ. Baseline độ trễ đầu vào cố định dùng Chirp 2 trên một WAV Đà Nẵng. Chirp 3 không được đo trong lượt đó, nên mức giảm 1.503 → 493 ms là Chirp 2 → VietNote FP32, không phải Chirp 3 → VietNote FP32.")
bullets([
 "Baseline: nhận audio qua WebSocket, tách lượt nói tự động, Chirp 3 streaming và Aoede unary. Máy chủ chờ tổng hợp xong rồi gửi các khung âm thanh qua WebSocket.",
 "Đánh giá riêng: WebRTC qua LiveKit, bốn mô hình STT, ChunkFormer (độ chính xác dùng decode offline), Aoede và VieNeuTTS streaming.",
 "Đề xuất: cấu hình chốt lượt nhạy hơn, VietNote FP32 như thử nghiệm cạnh Chirp 3, Aoede streaming trên WebSocket hiện có. Thông số chi tiết ở Phụ lục.",
])
close()

# 04 ----------------------------------------------------------------
section(4,"Recognition Accuracy, Address, Noise và Model Trade-off")
sub("Độ chính xác nhận dạng")
fig("02-stt-accuracy","Hình 2. SyER và CER trên hai lát có cặp cùng audio và tham chiếu. Thấp hơn là tốt hơn. ChunkFormer dùng offline decoding. Chirp 2 không có số riêng cho lát 400 clip; số Chirp 2 trên 85 clip tổng hợp là 10,37% (lượt mới, báo cáo Chirp 2) và trên 500 tiếng thật là 9,05%, hai phạm vi riêng nên không vẽ chung. INT8 là Not Evaluated.",("400 clip thật","real"),("Đối chiếu ba mô hình","hw"),("Báo cáo Chirp 2","c2"))
para("Chirp 3 thấp nhất trên cả hai lát. Khoảng cách FP32 so với Chirp 3 là +2,29 đpt (CI 95% +1,47…+3,09) trên tiếng thật và +6,89 đpt (CI +4,54…+9,44) trên đặt xe tổng hợp. Cận trên tiếng thật vượt biên +3 đpt đã đặt trước.")
sub("Địa chỉ và nhiễu")
fig("03-address-noise","Hình 3. Trái: Address Exact Match trên 34 clip có nhãn. Chirp 2 (nét sọc) là lượt mới; Chirp 3 28/34 và VietNote FP32 17/34 là lượt lịch sử với cách cấp audio và chốt stream khác nên không xếp hạng trực tiếp; ChunkFormer dùng decode offline. Phải: SyER cùng câu gốc sạch (○) và nhiễu (●) trên 35 cặp, chỉ Chirp 3 và FP32 (lịch sử); Chirp 2, INT8 và ChunkFormer là Not Evaluated.",("Chấm địa chỉ","hw"),("Chirp 2 mở rộng","c2"),("Phân tích sạch/nhiễu","old"))
para("Trên 34 clip có nhãn, Chirp 3 lịch sử nhận đúng nhiều địa chỉ nhất (28/34), Chirp 2 lượt mới 23/34, ChunkFormer offline 20/34 và VietNote FP32 lịch sử thấp nhất (17/34). Chirp 2 chạy sau với cách cấp audio và chốt stream khác, nên 23/34 không được xếp hạng trực tiếp với hai số lịch sử. Khi thêm nhiễu, SyER Chirp 3 giảm 1,00 đpt còn FP32 tăng 4,98 đpt. Tập 35 cặp chưa đủ để kết luận tiếng nhiễu giúp Chirp 3 nhận dạng tốt hơn.")
sub("Trade-off giữa các mô hình")
fig("04-stt-tradeoff","Hình 4. Mỗi panel chỉ chứa một quần thể so sánh được. Trái: 85 clip, p95 trên 81 cặp đủ timing. Phải: chênh SyER so với Chirp 2 và CI 95% trên 50 clip LiveKit, kèm RAM đỉnh.",("Timing ghép cặp","old"),("Panel 50 clip","c"),("Ghi chú panel","cnotes"))
table(["Mô hình","SyER 400 thật","SyER 85 tổng hợp","Address EM /34","Speech-to-Commit p50","Peak RSS","Vai trò"],[
 ["Chirp 2","Không công bố riêng (500 thật: 9,05%)","10,37% (lượt mới)","23 (lượt mới)","1.503 ms","Cloud","Baseline lịch sử"],
 ["Chirp 3","7,41%","6,48%","28 (lịch sử)","Not Evaluated (không có trong lượt Đà Nẵng)","Cloud","Ưu tiên độ chính xác"],
 ["VietNote FP32","9,70%","13,37%","17 (lịch sử)","493 ms","789 MB","Ứng viên chạy tại chỗ, độ trễ thấp"],
 ["VietNote INT8","Not Evaluated","Not Evaluated","Not Evaluated","514 ms","611 MB","Ứng viên tiết kiệm RAM"],
 ["ChunkFormer","11,61% (offline)","9,48% (offline)","20 (offline)","Not Evaluated","—","Chưa có số streaming so sánh được"],
])
para("Mỗi số trong bảng đến từ một quần thể đo riêng, một số là lượt lịch sử và một số là lượt mới, nên không cộng được thành điểm tổng. INT8 giảm 178 MB RAM (−22,6%) nhưng CI của chênh SyER so với Chirp 2 lên tới +3,32 đpt, và một mẫu INT8 ở lượt đầu mất 67 âm tiết.")
para("ChunkFormer: độ chính xác ở trên đo bằng decode offline (đọc cả file rồi mới giải mã). Báo cáo không có số độ trễ streaming so sánh được; thử nghiệm qua LiveKit nhận dạng 5/5 fixture bằng cách đệm cả lượt nói trước khi giải mã. Thử nghiệm này xác nhận luồng hoạt động, còn độ trễ streaming chưa được đánh giá. Vì vậy chưa kết luận gì chung về ChunkFormer cho đường streaming.")
close()

# 05 ----------------------------------------------------------------
section(5,"Latency Optimization")
fig("05-latency-optimization","Hình 5. Ba phép đo độc lập. Trái: một lượt mỗi cấu hình ngưỡng im lặng, khác lượt. Giữa: trung vị ba lượt cùng WAV. Phải: p95 trên 81 cặp đủ timing.",("Mốc endpointing","end"),("Ba bộ so sánh","triples"),("Timing ghép cặp","old"))
bullets([
 f"Endpointing Latency (từ lúc dứt lời đến lúc máy báo hết lời): 932 ms với ngưỡng im lặng 500/500 ms và 570 ms với 200/200 ms (−{pc(P_ep)}), một lượt mỗi cấu hình trên cùng WAV. Đây là một chỉ số riêng, không phải Speech-to-Commit Latency.",
 f"Speech-to-Commit Latency trong cùng hai lượt đó là 1.783 và 1.648 ms; phần lớn thời gian nằm ở chờ kết quả cuối của Google nên số này dao động giữa các lượt. So với lượt 1.000 ms trước đó (2.176 ms), mức giảm −{pc(P_end)} là khác lượt, chỉ là quan sát.",
 f"Giữ cấu hình chốt lượt cố định và đổi STT: median giảm 1.010 ms (−{pc(P_commit_fp)}) với FP32 và 989 ms (−{pc(P_commit_int)}) với INT8 so với Chirp 2. Một lượt INT8 vẫn mất 801 ms.",
 f"Finalization Latency p95 của FP32 là 1.250 ms so với 1.728 ms của Chirp 3 (−{pc(P_fin)}).",
 "Cách giữ âm cuối khi chốt lượt (kèm thông số) và mức cộng thêm thời gian được mô tả ở Phụ lục. Hiệu quả qua nhiều lượt liên tiếp chưa được kiểm chứng.",
])
para("Tác động sản phẩm: khách chờ ngắn hơn khoảng 1 giây giữa lúc dứt lời và lúc agent nhận câu chữ, trên một WAV Đà Nẵng. Con số không áp dụng cho toàn bộ hội thoại hoặc thời gian đến lúc nghe câu trả lời.")
close()

# 06 ----------------------------------------------------------------
section(6,"Speech Synthesis")
fig("06-tts-synthesis","Hình 6. Trái: Aoede unary và streaming trên cùng câu báo giá; mốc âm thanh đầu tiên và tổng do adapter báo là hai chỉ số khác nhau. Phải: hai TTS streaming trên một câu 447 ký tự khác, cùng VM, chạy lần lượt. Mỗi cấu hình một lượt.",("A/B adapter","tts"),("Hai TTS trên VM","e"))
para(f"Streaming đưa Aoede đến 20 ms âm thanh đầu tiên từ {fmt(U1)} xuống {fmt(S1)} ms (−{pc(P_fp_ao)}) và tổng do adapter báo từ {fmt(U2)} xuống {fmt(S2)} ms (−{pc(P_tot_ao)}). Ở lượt unary, mốc âm thanh đầu lớn hơn tổng vì runner dùng hai mốc đo khác nhau (tổng tính đến khi nhận đủ audio, mốc đầu là khung 20 ms đầu có thể phát); mỗi chỉ số chỉ so với chính nó và không suy ra thời điểm kết thúc nghe được.")
table(["Streaming · cùng câu 447 ký tự, chạy lần lượt","VieNeuTTS v3 Turbo (CPU)","Google Aoede"],[
 ["First Playable Audio Latency","710 ms","291 ms"],
 ["Synthesis Latency (tổng do adapter/runner báo) / thời lượng WAV","15,492 s / 24,92 s","3,710 s / 30,72 s"],
 ["Real-Time Factor (RTF)","0,622","0,121"],
 ["Peak Memory / CPU time","1.493 MiB / 116,6 s (7,5/8 lõi)","117 MiB / 0,31 s (chỉ tiến trình client; dịch vụ cloud không đo)"],
 ["Chất lượng nghe / phát âm","Not Evaluated","Not Evaluated"],
])
para("Mỗi nhà cung cấp chạy trong tiến trình riêng, lần lượt (VieNeuTTS rồi Aoede), một lượt mỗi bên. VieNeuTTS chạy được trên CPU nhưng tốn tài nguyên đáng kể. Aoede nhanh hơn trên câu này; RAM và CPU của Aoede chỉ là phía client, nên không so được với toàn bộ mô hình VieNeuTTS. Độ dài WAV khác nhau do hai mô hình tạo giọng khác nhau, không dùng để suy ra chất lượng. Hai WAV Aoede có CER và SyER 0% khi chấm lại bằng nhận dạng giọng nói trên một câu; đây không phải đánh giá nghe.")
close()

# 07 ----------------------------------------------------------------
section(7,"User Interaction Timeline")
fig("07-interaction-timeline","Hình 7. Ba timeline độc lập, mỗi timeline giữ nguyên mốc gốc và lượt đo của nó. Không nối chúng thành thời gian đầu cuối. Phải: QA lịch sử, đường đầy đủ gồm nhận dạng, xử lý agent, TTS và truyền về client.",("Mốc endpointing và triples","triples"),("Timeline WebRTC","g"),("QA tích hợp","qraw"))
table(["Timeline","Mốc đầu","Mốc cuối","Lượt đo","Kết quả"],[
 ["Đầu vào (trái)","Cuối lời","Máy báo hết lời · hệ thống chốt lượt","Cùng 1 WAV Đà Nẵng, 3 lượt/mô hình, trung vị","Speech-to-Commit 1.503 / 493 / 514 ms (Chirp 2 / FP32 / INT8)"],
 ["Chỉ đoạn TTS (giữa)","Yêu cầu TTS","Âm đầu · bắt đầu phát · client nhận tiếng","1 lượt Aoede → LiveKit, một đồng hồ","0 → 179,3 → 369,0 → 554,9 ms; Audio Delivery Latency 186,0 ms (publish → receiver)"],
 ["QA toàn đường lịch sử (phải)","Khung cuối có tiếng khách gửi đi","Khung đầu có tiếng agent nhận tại client","1 phiên, 5 lượt, Aoede unary; gồm STT + xử lý agent + TTS + truyền về","4,062–18,997 s; trung vị 7,503 s"],
 ["Cuối lời → loa phát","—","—","—","Not Verified: không có timestamp thiết bị"],
])
para("Ba timeline cho biết từng đoạn của hành trình, không cộng được. Con số 7,503 s của QA là đường đầy đủ, khác hẳn 554,9 ms vốn chỉ bắt đầu từ lúc yêu cầu TTS. Agent Processing Latency chưa được đo riêng (Not Evaluated). Điểm mù chính là thiếu một lượt đo duy nhất từ cuối lời đến loa phát trên cấu hình đề xuất. Không có khoảng hở frame nhận lớn hơn 40 ms trong lượt LiveKit này.")
close()

# 08 ----------------------------------------------------------------
section(8,"Recommendation")
table(["Component","Key Finding","Recommended Solution","Rationale","Validation Status"],[
 ["STT chính","Chirp 3 thấp nhất SyER trên 400 clip thật (7,41%) và 85 clip tổng hợp (6,48%); Address Exact Match 28/34 (lịch sử)","Giữ Chirp 3 cho đường chính xác","VietNote FP32 kém +2,29 đpt trên tiếng thật và 11 địa chỉ ít hơn (lượt lịch sử)","Validated trên hai lát; nhiễu chỉ 35 cặp"],
 ["STT độ trễ thấp","VietNote FP32 Speech-to-Commit p50 493 ms so với Chirp 2 1.503 ms (Chirp 3 không có trong lượt này); Finalization p95 1.250 vs 1.728 ms của Chirp 3","Thử nghiệm FP32 sau cổng độ chính xác và địa chỉ","Nhanh hơn nhưng địa chỉ 17/34 và nhiễu +4,98 đpt","Partially validated: 1 WAV, 3 lượt; nhiều lượt liên tiếp chưa có"],
 ["Chirp 2 (lượt mới)","SyER 85 clip 10,37%; Address Exact Match 23/34","Giữ làm baseline lịch sử; không xếp hạng trực tiếp với số lịch sử","Pacing và finalization khác lượt Chirp 3/FP32 lịch sử","Partially validated: số đo khác lượt"],
 ["VietNote INT8","RSS 611 MB (−22,6% so với FP32); SyER +1,44 đpt so với Chirp 2, CI tới +3,32","Chưa dùng làm mặc định","Tiết kiệm RAM nhưng rủi ro độ chính xác cao hơn FP32","Partially validated: 50 clip; Address Exact Match Not Evaluated"],
 ["ChunkFormer","SyER 11,61% trên tiếng thật (offline), cao nhất; chưa có số streaming so sánh được","Chưa đưa vào đường streaming","Độ chính xác thấp nhất trong ba mô hình; thử nghiệm khả thi native đệm không đủ làm bằng chứng độ trễ","Not Evaluated cho streaming latency so sánh được"],
 ["Endpointing","Endpointing Latency 932 → 570 ms (500/500 → 200/200 ms, 1 lượt mỗi cấu hình, cùng WAV)","Dùng ngưỡng ngắn (200/200 ms) kèm giữ âm cuối (Phụ lục)","Máy báo hết lời sớm hơn; Speech-to-Commit không đổi đơn điệu vì chờ kết quả Google","Partially validated: khác lượt, 1 WAV"],
 ["TTS","Aoede streaming: âm đầu 1.812 → 195 ms; tổng do adapter báo 1.742 → 829 ms; nhánh code có commit nối streaming vào WebSocket","Đưa Aoede streaming vào thử nghiệm","Giảm chờ âm thanh đầu tiên; nội dung lời đọc chưa được kiểm bằng nghe (CER/SyER 0% bằng nhận dạng trên một câu)","Validated ở adapter; QA cùng mốc, nghe và triển khai production chưa có"],
 ["TTS dự phòng","VieNeuTTS âm đầu 710 ms, Synthesis Latency 15.492 ms, RAM 1.493 MiB, 7,5/8 lõi CPU","Giữ làm phương án CPU, chưa triển khai","Khả thi nhưng tốn tài nguyên hơn; so với Aoede 3.710 ms; RAM/CPU Aoede chỉ là phía client","Partially validated: 1 câu, chạy lần lượt; phát âm Not Evaluated"],
 ["Delivery","Request-to-Client Signal Latency 554,9 ms (chỉ tính từ yêu cầu TTS) và Audio Delivery Latency 186,0 ms. QA Full-Path Client First-Signal Latency lịch sử trung vị 7,503 s (STT + xử lý agent + TTS + truyền về)","Đo thêm loa phát, nhiều lượt và Agent Processing Latency riêng trước khi cam kết SLA","Hai con số khác mốc đầu nên không so với nhau; mốc loa phát và đầu cuối chưa có","Not Verified cho thiết bị phát; Agent Processing Not Evaluated"],
])
close()

# 09 ----------------------------------------------------------------
section(9,"Appendix")
sub("Định nghĩa")
table(["Thuật ngữ","Ý nghĩa"],[
 ["STT / TTS","Speech-to-Text: chuyển giọng nói thành chữ. Text-to-Speech: chuyển chữ thành giọng nói."],
 ["Syllable Error Rate (SyER) / Character Error Rate (CER)","Tỉ lệ âm tiết / ký tự sai (thay, thiếu, thừa) sau chuẩn hóa so với câu chuẩn. Thấp hơn là tốt."],
 ["Address Exact Match","Clip tính đúng khi mọi trường địa chỉ có nhãn khớp transcript."],
 ["VAD, end-of-speech","VAD là bộ phát hiện giọng nói; end-of-speech là lúc nó báo người nói đã dừng (Silero)."],
 ["Endpointing Latency","Từ lúc người nói dừng thật (ước lượng từ mức âm thanh RMS) đến lúc VAD báo hết lời."],
 ["Speech-to-Commit Latency","Từ lúc người nói dừng đến lúc AgentSession chốt lượt để agent nhận câu chữ."],
 ["Finalization Latency","Từ cuối lời đến transcript cuối của stream nhận dạng."],
 ["NS / AGC","Giảm nhiễu và tự điều chỉnh âm lượng của WebRTC."],
 ["PCM, First Playable Audio","PCM là audio thô; First Playable Audio là khung PCM 20 ms đầu có thể phát."],
 ["Synthesis Latency","Tổng thời gian tổng hợp do adapter hoặc runner ghi. Mốc này khác First Playable Audio."],
 ["Audio Delivery Latency","Từ lúc audio được publish lên LiveKit đến lúc bên nhận thấy tiếng (ngưỡng RMS ≥ 104)."],
 ["Real-Time Factor (RTF)","Thời gian tổng hợp chia thời lượng audio; dưới 1 là nhanh hơn thời gian thực."],
 ["p50 / p95, CI 95%","Trung vị / mức mà 95% lượt đo nằm dưới; khoảng tin cậy bootstrap theo cụm."],
 ["Peak Memory (RSS)","Bộ nhớ vật lý đỉnh của tiến trình."],
 ["Decode offline","Đọc trọn file rồi mới giải mã; không phản ánh độ trễ streaming."],
])
sub("Phương pháp và cấu hình")
table(["Tập","Thành phần và phạm vi"],[
 ["400 clip thật · 500 · 585 mở rộng","400 clip tiếng thật là lát ghép cặp của Chirp 3, FP32, ChunkFormer. Báo cáo Chirp 2 dùng 500 tiếng thật riêng; số gộp 400 không được công bố cho Chirp 2. Lượt mở rộng 585 = 100 lịch sử + 400 thật + 85 tổng hợp (SyER 9,12% / CER 6,35%)."],
 ["85 clip tổng hợp","Câu đặt xe tổng hợp; 50 sạch và 35 biến thể nhiễu; 34 clip có nhãn địa chỉ; 81 cặp có timing hợp lệ."],
 ["Phạm vi Address Exact Match","Chirp 2 23/34 là lượt mới. Chirp 3 28/34 và VietNote FP32 17/34 là lượt lịch sử với cách cấp PCM và chốt stream khác; Chirp 3 lịch sử có 6 lượt gắn cờ thiếu transcript vẫn nằm trong mẫu số. Báo cáo Chirp 2 ghi kết quả xu hướng, chưa xác lập mức tương đương. Chirp 2 SyER 85 clip là 10,37% (CER 4,52%) trong cùng báo cáo."],
 ["50 clip LiveKit","14 GigaSpeech2 mở rộng + 10 ViMD + 8 GigaSpeech2 lịch sử + 18 tổng hợp. Nhãn sạch/nhiễu chỉ có ở lát tổng hợp."],
 ["LiveKit Đà Nẵng","1 WAV, 3 lượt mỗi mô hình; ngưỡng im lặng 200 ms, chờ chốt tối thiểu 200 ms và tối đa 1.000 ms; WebRTC NS/AGC; mốc cuối lời ước lượng từ RMS."],
 ["Endpointing Latency","Ba cấu hình 200/200, 300/300, 500/500 ms; mỗi cấu hình một lượt trên cùng WAV dài 6 s, mốc cuối lời ước lượng ở 5,81 s. Dùng kết quả đã chỉnh (corrected). Endpointing 570/785/932 ms, Speech-to-Commit 1.648/1.972/1.783 ms."],
 ["Giữ âm cuối","Adapter VietNote thêm 640 ms PCM zero khi chốt lượt để giữ âm cuối; tốn thêm 42,4 ms trên một câu. Hiệu quả qua nhiều lượt chưa kiểm chứng."],
 ["Lịch sử 100 clip","SyER 9,68% Chirp 3, 10,71% FP32, 11,77% INT8 trên tập gốc."],
 ["TTS","A/B adapter và A/B VM dùng hai câu khác nhau, mỗi cấu hình một lượt; hai nhà cung cấp trên VM chạy lần lượt, tiến trình riêng; QA WebSocket 1 phiên / 5 lượt, mốc cuối: PCM nhận có RMS vượt ngưỡng 160; LiveKit output 1 replay (hàng đợi 100 ms, ngưỡng nhận RMS ≥ 104)."],
 ["ChunkFormer","Độ chính xác dùng decode offline (đọc trọn file, chunk ~5,12 s). Có một thử nghiệm khả thi native đệm (buffered) nhưng không cho độ trễ streaming so sánh được."],
])
sub("Phần cứng")
bullets([
 "STT: GCP C4 Singapore, Ubuntu 24.04 x86-64, 8 và 16 vCPU (RAM 16/32 GiB); laptop i5-13500H chỉ để đối chiếu. Chirp 3 gọi tới Speech-to-Text V2 US.",
 "TTS: e2-standard-8 (AMD EPYC 7B12, 8 vCPU, 32 GB), Debian 12, Python 3.11; Aoede voice vi-VN-Chirp3-HD-Aoede, 24 kHz PCM.",
 "Tài nguyên Aoede (117 MiB, 0,31 s CPU) là của tiến trình client gọi dịch vụ cloud; chi phí phía Google không được đo.",
])
sub("Thống kê và giới hạn")
bullets([
 "CI 95% dùng bootstrap theo cụm; không hiệu chỉnh nhiều so sánh. Phép đo độ trễ chủ yếu một WAV hoặc một câu, nên thể hiện khả năng, không phải phân phối sản xuất.",
 "Một số tham chiếu tổng hợp lấy theo lời dự kiến, mức xác minh nghe còn giới hạn. Số đo endpointing cũ gắn nhầm 200/300/500 ms đã bị loại khỏi hình.",
 "Mốc cuối lời lấy từ RMS hoặc VAD tùy phép đo. Không có đo thiết bị phát (Not Verified), Agent Processing Latency (Not Evaluated) hay chất lượng nghe TTS (Not Evaluated).",
 "Báo cáo không hàm ý bất kỳ thành phần nào đã triển khai production.",
])
sub("Liên kết dữ liệu gốc")
H.append('<p><a href="METRICS-SOURCES.csv">METRICS-SOURCES.csv</a> · <a href="GSM08-VOICE-EVALUATION.vi.md">Bản Markdown</a></p>')
M.extend(["[METRICS-SOURCES.csv](METRICS-SOURCES.csv) · [Bản HTML](GSM08-VOICE-EVALUATION.vi.html)",""])
RAW=[("400 tiếng thật","real"),("Ba mô hình, địa chỉ, độ trễ","hw"),("Chirp 2 mở rộng","c2"),("Benchmark lịch sử","old"),("ChunkFormer LiveKit smoke","cf_native"),("Panel LiveKit 50","c"),("Ghi chú và audit panel","cnotes"),("Mốc endpointing (corrected)","end"),("Triple STT","triples"),("Phép thử padding","pad"),("A/B adapter TTS","tts"),("Hai TTS trên VM","e"),("LiveKit output","g"),("QA tích hợp","qa"),("Trace QA","qraw")]
H.append("<p class='refs'>"+" · ".join(link(*x)[0] for x in RAW)+"</p>")
M.append(" · ".join(link(*x)[1] for x in RAW));M.append("")
close()

css="""
:root{color-scheme:light;color:#182a3a;background:#f3f5f8;--blue:#0f4d92;--muted:#526579;--line:#dae2e9;--warn:#8a5a00}
*{box-sizing:border-box}body{margin:0;font:16px/1.57 "Segoe UI",Arial,sans-serif}
main{width:min(100%,1120px);margin:0 auto;background:#fff;padding:45px 56px 50px}
header{border-top:5px solid var(--blue);border-bottom:1px solid var(--line);padding:21px 0 19px}
.product{font-size:13px;letter-spacing:.11em;color:var(--blue);font-weight:700}
h1{font-size:clamp(30px,5vw,46px);line-height:1.1;letter-spacing:-.035em;margin:8px 0}
header p{color:var(--muted);margin:0}nav{display:flex;flex-wrap:wrap;gap:6px 16px;padding:15px 0 4px;font-size:13px}
a{color:var(--blue);text-decoration-thickness:1px;text-underline-offset:2px;overflow-wrap:anywhere}
section{margin:30px 0 0}h2{font-size:clamp(21px,3vw,28px);line-height:1.22;letter-spacing:-.02em;margin:0 0 10px}
h2 span{color:var(--blue);font-size:.62em;margin-right:.55em;font-variant-numeric:tabular-nums}h3{font-size:17px;margin:20px 0 4px}p{margin:.55em 0 .8em}ul{padding-left:1.2em;margin:.5em 0 1em}li{margin:.25em 0}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(172px,1fr));gap:11px;margin:16px 0}
.kpis article{border:1px solid var(--line);border-top:3px solid var(--blue);padding:10px 12px;background:#f8fafc}
.kpis h3{font-size:12.5px;margin:0;color:var(--muted);text-transform:uppercase;letter-spacing:.04em}
.kpis strong{display:block;font-size:23px;letter-spacing:-.03em;font-variant-numeric:tabular-nums;line-height:1.15;margin:3px 0}
.kpis p{font-size:13px;margin:.3em 0;color:#2d4256}.kpis .delta{font-weight:600;color:var(--blue)}.kpis small{font-size:12px;color:var(--muted)}
figure{margin:15px 0 12px;padding:10px 11px 9px;border:1px solid var(--line);border-radius:3px}
figure img{width:100%;height:auto;display:block}figcaption{padding:7px 2px 1px;border-top:1px solid #eef1f4;font-size:13px;color:#40576b}
.refs{font-size:.88em}.table-wrap{overflow:auto;margin:11px 0 15px}table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}
table.metrics{font-size:12.5px;min-width:940px}
th,td{text-align:left;vertical-align:top;padding:6px 9px;border-bottom:1px solid var(--line)}th{background:#eef3f8;color:#243b50;font-weight:650}
.ne{background:#fff3d6;color:var(--warn);padding:0 4px;border-radius:2px;font-weight:600;white-space:nowrap}
@media(max-width:650px){main{padding:23px 16px 30px}.kpis strong{font-size:20px}figure{padding:4px}th,td{padding:5px 7px}}
@media print{body{background:#fff;font-size:10.5pt}main{padding:0;margin:0;width:100%}nav{display:none}h2,h3{break-after:avoid}figure,.kpis article,tr{break-inside:avoid}a{color:#182a3a}table.metrics{min-width:0;font-size:8pt}.ne{background:none;border:1px solid #8a5a00}}
"""
html='<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>GSM-08 · Đánh giá và tối ưu voice pipeline</title><style>'+css+'</style></head><body><main>'+'\n'.join(H)+'</main></body></html>\n'
(O/"GSM08-VOICE-EVALUATION.vi.html").write_text(html,encoding="utf-8")
(O/"GSM08-VOICE-EVALUATION.vi.md").write_text("\n".join(M),encoding="utf-8")
print(WORKFLOW)
print(f"{len(rows)} traceability rows; {len(list(F.glob('*.svg')))} SVG; {len(list(F.glob('*.png')))} PNG")
