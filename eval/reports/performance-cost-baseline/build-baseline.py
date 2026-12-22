
"""Build the approved evaluation baseline from archived evidence. No network."""
import argparse
import ast
import base64
import csv
from datetime import datetime
from decimal import Decimal as D
from html import escape
import json
from pathlib import Path
import re
from statistics import quantiles

OUT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--archive-root", type=Path, required=True)
ROOT = parser.parse_args().archive_root.resolve()
WORK = ROOT.parent / "stt-feasibility"
FIG = OUT / "figures"
HELPER = WORK / "final-acceptance/phase2_execution_figures.py"
module = ast.parse(HELPER.read_text(encoding="utf-8"))
module.body = [n for n in module.body if isinstance(n, ast.FunctionDef)
               and n.name in {"apply_publication_style", "finalize_figure"}]
style = {}
exec(compile(module, str(HELPER), "exec"), style)
style["apply_publication_style"]()
import matplotlib.pyplot as plt

BASE = next((ROOT/"stage1-replay").glob("qa1-*/"))
FIVE = ROOT/"stage5/qa5b-20261207"
INFRA = WORK/"rapid-performance-cost/infrastructure/monthly-projection.csv"
PRICING = WORK/"rapid-performance-cost/actual-usage/pricing.csv"
COMP = ROOT/"stage5-spans/qa-component-percentiles.csv"
def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))
def lines(path):
    return path.read_text(encoding="utf-8-sig").splitlines()
def jsonl(path):
    return [json.loads(s) for s in lines(path) if s.strip()]
def pctl(samples, p):
    return quantiles(samples, n=100, method="inclusive")[p - 1]
def paths(path):
    if path in {COMP, INFRA, PRICING}:
        return f"evidence/{path.name}"
    return f"archive:{path.relative_to(ROOT.parent).as_posix()}"

rates = {(r["component"],r["condition"]):D(r["usd_per_unit"]) for r in read_csv(PRICING)}
def run(path, count):
    streams = [jsonl(f) for f in sorted(path.glob("s*-qa-wire.jsonl"))]
    assert len(streams) == count
    samples, duration, attempts = [], 0, 0
    for stream in streams:
        assert all(e["clock"] == "client_monotonic_ns" for e in stream)
        duration += stream[-1]["at"] - stream[0]["at"]
        end = None
        for e in stream:
            if e["event"] == "wav_end_send":
                end = e["at"]
                attempts += 1
            elif e["event"] == "audio_first_receive" and end is not None:
                samples.append((e["at"] - end) / 1e9)
                end = None
    wall = (max(s[-1]["at"] for s in streams) - min(s[0]["at"] for s in streams))/1e9
    bookings = []
    for f in path.glob("runner-*.out"):
        s = f.read_text()
        start = re.search(r"^SESSION_START (\S+)",s,re.M)
        end = re.search(r"^SESSION_END (\S+)",s,re.M)
        if end:
            assert "confirmed=1 simulated=1" in s
            bookings.append((datetime.fromisoformat(end[1])-datetime.fromisoformat(start[1])).total_seconds())
    stats = [re.match(r"gsm08-qa-load-api-1\|([\d.]+)%\|([\d.]+)MiB", s)
             for s in lines(path/"resources.txt")]
    stats = [(float(m[1]),float(m[2])) for m in stats if m]
    ds = jsonl(path/"usage/deepseek-responses.jsonl")
    assert all(r["usage_status"]=="actual" and
               r["prompt_tokens"] == r["prompt_cache_hit_tokens"] + r["prompt_cache_miss_tokens"] for r in ds)
    assert all(4 <= datetime.fromisoformat(r["started_at_utc"]).hour < 6 for r in ds)
    hit, miss, out = (sum(r[k] for r in ds) for k in
                      ("prompt_cache_hit_tokens","prompt_cache_miss_tokens","completion_tokens"))
    bill = jsonl(path/"spend.jsonl")[-1]
    assert (len(ds),hit,miss,out) == tuple(bill[k] for k in ("ds_receipts","hit","miss","out"))
    stt = D(str(bill["stt_s"]))*rates["STT","Speech-to-Text V2 Standard default first 500k min/month"]/60
    tts = D(str(bill["tts_chars"]))*rates["TTS","Chirp 3 HD marginal before account free allotment adjustment"]
    llm = sum(D(n)*rates[k,"off_peak"] for k,n in zip(("cache_hit","cache_miss","completion"),(hit,miss,out)))/10**6
    total = stt + llm + tts
    minutes = D(duration)/D(60_000_000_000)
    return dict(n=count, samples=len(samples), attempts=attempts, p50=pctl(samples,50), p95=pctl(samples,95),
                wall=wall, throughput=len(samples)*60/wall, booking=len(bookings), booking_durations=sorted(bookings),
                success=len(bookings)/count, cpu=max(x[0] for x in stats), mem=max(x[1] for x in stats),
                stt=stt, llm=llm, tts=tts, total=total, minutes=minutes, ai_min=total/minutes,
                ai_session=total/count, ai_booking=total/len(bookings), stt_s=bill["stt_s"],
                tts_chars=bill["tts_chars"], hit=hit, miss=miss, out=out, rpc=len(ds), resource_samples=len(stats))
runs = [run(BASE,1), run(FIVE,5)]
a,b = runs
assert (a["samples"],b["samples"],a["booking"],b["booking"]) == (4,15,1,2)
print("Recomputed E2E:", [(r["p50"],r["p95"]) for r in runs])
infrastructure = {r["group"]:D(r["monthly_usd"]) for r in read_csv(INFRA)}
monthly = infrastructure.pop("TOTAL quantified")
assert abs(sum(infrastructure.values())-monthly) < D("0.000001")
components = ["stt_google_rpc","deepseek_rpc","langgraph","tts_voice","vietmap_all","server_turn"]
component_names = ["Google STT RPC","DeepSeek RPC","LangGraph","TTS (voice.tts)","VietMap","Lượt xử lý server"]
spans = {(r["stage"],r["component"]):r for r in read_csv(COMP)}
stages = ["replay1","stage5"]
volumes = [1000,5000,10000]
scenarios = [b["ai_min"]+monthly/n for n in volumes]
def num(x, decimals=2):
    s = f"{x:,.{decimals}f}"
    return s.translate(str.maketrans(",.",".,"))
def pct(x):
    return num(x*100,1)+"%"
def pair(key, digits=2):
    return [num(r[key],digits) for r in runs]
def money(key):
    return pair(key,5)

rows = []
def metric(section, name, unit, a="", b="", projection="", source="", boundary=""):
    rows.append(dict(category=section,metric=name,unit=unit,replay_1=a,concurrency_5=b,projection=projection,
                     evidence=source,measurement_boundary=boundary))
def two(section,name,key,unit,kind,boundary):
    basis = {"wire":"s*-qa-wire.jsonl", "usage":"spend.jsonl + usage/*.jsonl + s*-qa-wire.jsonl + runner-*.out + pricing.csv",
             "resource":"resources.txt","booking":"runner-*.out + db_after.txt"}[kind]
    metric(section,name,unit,a[key],b[key],source=f"{paths(BASE)} | {paths(FIVE)} | {basis}",boundary=boundary)
for name,key,unit,kind,boundary in [
    ("Concurrent Sessions","n","sessions","booking","Concurrently started QA sessions"),
    ("E2E Response Latency p50","p50","s","wire","WAV end sent to first client PCM, matched within turn"),
    ("E2E Response Latency p95","p95","s","wire","Same boundary; inclusive linear percentile"),
    ("Attempted Turns","attempts","turns","wire","WAV end sent"),
    ("Turns with Client Audio","samples","turns","wire","First PCM received after WAV end"),
    ("Active Stage Window","wall","s","wire","First session ready to last terminal wire event"),
    ("Throughput","throughput","turns/min","wire","Turns with client audio / active stage minutes"),
    ("Booking Success Count","booking","bookings","booking","Confirmed simulated booking matched to voice event"),
    ("Booking Success Rate","success","ratio","booking","Confirmed simulated bookings / started sessions"),
    ("QA API Peak CPU","cpu","percent","resource","Peak sampled Docker CPU; 100% corresponds to one core"),
    ("QA API Peak RAM","mem","MiB","resource","Peak sampled Docker memory"),
    ("QA API Resource Samples","resource_samples","samples","resource","Number of available API Docker samples"),
    ("STT Usage","stt_s","billed s","usage","STT usage in the archived ledger"),
    ("TTS Usage","tts_chars","characters","usage","Requested TTS characters in the QA ledger, including 42 in stage5 with unconfirmed outcome"),
    ("DeepSeek Response Receipts","rpc","calls","usage","Responses with measured API usage"),
    ("DeepSeek Cache Hit","hit","tokens","usage","Measured cache hit"),
    ("DeepSeek Cache Miss","miss","tokens","usage","Measured cache miss"),
    ("DeepSeek Completion","out","tokens","usage","Measured completion tokens"),
    ("Observed Conversation Time","minutes","min","wire","Sum of each ready-to-last-wire interval; includes failed sessions"),
    ("STT Cost","stt","USD","usage","Recorded billed seconds / 60 x STT rate"),
    ("LLM Cost","llm","USD","usage","Measured hit/miss/completion x off-peak rates"),
    ("TTS Cost","tts","USD","usage","Requested characters x list rate; includes an unresolved reservation for 42 characters in stage5"),
    ("Total AI Processing Cost","total","USD","usage","Recorded STT + LLM + TTS"),
    ("AI Processing Cost per Minute","ai_min","USD/min","usage","AI cost / all observed session minutes"),
    ("AI Processing Cost per Conversation","ai_session","USD/conversation","usage","AI cost / all started sessions"),
    ("AI Processing Cost per Successful Booking","ai_booking","USD/booking","usage","AI cost including failures / successful bookings"),
]:
    two("Cost" if kind=="usage" else "Performance",name,key,unit,kind,boundary)
metric("Performance","Successful Session Durations","s",str(a["booking_durations"]),str(b["booking_durations"]),
       source=f"{paths(BASE)} | {paths(FIVE)} | runner-*.out", boundary="SESSION_START to SESSION_END on successful sessions")
for k,name in zip(components,component_names):
    for f,unit in [("p50_ms","ms"),("p95_ms","ms"),("count","samples")]:
        vals=[spans[s,k][f] for s in stages]
        metric("Components",f"{name} {f}",unit,*vals,source=paths(COMP),boundary="Trace span duration grouped by QA run UTC window")
for group,value in infrastructure.items():
    metric("Infrastructure",group,"USD/month",projection=value,source=paths(INFRA),boundary="730 h gross projection, quantified amounts")
metric("Infrastructure","Monthly Infrastructure Cost","USD/month",projection=monthly,source=paths(INFRA))
for n,value in zip(volumes,scenarios):
    metric("Projection",f"Combined cost at {n} conversation minutes","USD/min",projection=value,source=f"{paths(INFRA)} | stage5 measured usage",
           boundary=f"5-session AI cost per minute + monthly infrastructure / {n}")
with (OUT/"gsm08-baseline-metrics.csv").open("w",encoding="utf-8-sig",newline="") as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

COL = ["#436790","#007c70"]
plt.rcParams.update({"axes.labelcolor":"#263b50","text.color":"#193044","axes.edgecolor":"#9aabb9","axes.titleweight":"bold"})
def grid(ax, axis="y"):
    ax.grid(axis=axis,color="#dfe7ee",linewidth=.8)
    ax.set_axisbelow(True)
def bars(ax, labels, values, y, fmt, colors=COL):
    parts = ax.bar(labels,[float(v) for v in values],color=colors,width=.55)
    ax.bar_label(parts,labels=[fmt(v) for v in values],padding=4,fontsize=10)
    ax.set_ylabel(y)
    ax.set_ylim(0,max(values)*D("1.25") if isinstance(max(values),D) else max(values)*1.25)
    grid(ax)
def save(fig,name):
    style["finalize_figure"](fig,FIG,name)
    svg = FIG / f"{name}.svg"
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text(encoding="utf-8").splitlines()) + "\n", encoding="utf-8")
labels = ["1 phiên","5 phiên"]
fig,axs=plt.subplots(1,2,figsize=(8.6,3.4),layout="constrained")
for ax,k in zip(axs,["p50","p95"]):
    bars(ax,labels,[r[k] for r in runs],"Giây",lambda x:num(x,2))
    ax.set_title(f"E2E Response Latency · {k}")
save(fig,"01-e2e")
fig,axs=plt.subplots(1,2,figsize=(10,4.5),sharey=True,layout="constrained")
for ax,f,title in zip(axs,["p50_ms","p95_ms"],["p50","p95"]):
    for i,s in enumerate(stages):
        vals=[float(spans[s,k][f])/1000 for k in components]
        y=[j+(i-.5)*.31 for j in range(len(vals))]
        marks=ax.barh(y,vals,height=.29,color=COL[i],label=labels[i])
        ax.bar_label(marks,labels=[num(x,2) for x in vals],padding=4,fontsize=8)
    ax.set_yticks(range(len(components)),component_names)
    ax.set_xlim(0,6.1)
    ax.set_xlabel("Giây")
    ax.set_title(title)
    grid(ax,"x")
axs[0].invert_yaxis()
axs[1].legend(loc="upper right",fontsize=9)
save(fig,"02-component-latency")
fig,axs=plt.subplots(2,2,figsize=(9.7,6.1),layout="constrained")
for ax,key,title,unit,fmt in zip(axs.flat,["throughput","success","cpu","mem"],
  ["Throughput","Booking Success Rate","QA API Peak CPU","QA API Peak RAM"],
  ["Lượt có audio/phút","% phiên","% CPU Docker","MiB"],
  [lambda x:num(x,2),lambda x:num(x,0)+"%",lambda x:num(x,1)+"%",lambda x:num(x,1)]):
    vals=[r[key]*(100 if key=="success" else 1) for r in runs]
    bars(ax,labels,vals,unit,fmt)
    if key=="success": ax.set_yticks(range(0,101,25))
    ax.set_title(title)
save(fig,"03-throughput-booking-resources")
fig,axs=plt.subplots(1,2,figsize=(10.3,3.9),layout="constrained")
bottom=[0,0]
for k,color in zip(["stt","llm","tts"],["#557aa0","#c68339","#268475"]):
    vals=[float(r[k]) for r in runs]
    axs[0].bar(labels,vals,bottom=bottom,color=color,label=k.upper(),width=.54)
    bottom=[x+y for x,y in zip(bottom,vals)]
for i,v in enumerate(bottom): axs[0].text(i,v+.004,num(v,5),ha="center",fontsize=9)
axs[0].set_ylim(0,.162)
axs[0].set_title("AI Processing Cost theo lượt đo")
axs[0].set_ylabel("USD")
axs[0].legend(loc="upper left",fontsize=9)
grid(axs[0])
for i,r in enumerate(runs):
    x=[j+(i-.5)*.32 for j in range(3)]
    vals=[float(r[k]) for k in ["ai_min","ai_session","ai_booking"]]
    marks=axs[1].bar(x,vals,width=.30,color=COL[i],label=labels[i])
    axs[1].bar_label(marks,labels=[num(v,4) for v in vals],padding=3,fontsize=8)
axs[1].set_xticks(range(3),["Mỗi phút","Mỗi phiên","Mỗi booking\nthành công"])
axs[1].set_ylim(0,.082)
axs[1].set_ylabel("USD")
axs[1].set_title("Chi phí AI theo đơn vị")
axs[1].legend(loc="upper left",fontsize=9)
grid(axs[1])
save(fig,"04-ai-cost")
fig,axs=plt.subplots(1,2,figsize=(10.2,4.5),layout="constrained")
infra_labels=["Compute Engine","Persistent Disk","Static IPv4","Snapshot","Network egress","Cloud Logging","Cloud Trace","Cloud Monitoring"]
infra_values=[infrastructure["Compute Engine vCPU"]+infrastructure["Compute Engine RAM"]]+[infrastructure[k] for k in infra_labels[1:]]
marks=axs[0].barh(infra_labels,[float(v) for v in infra_values],color=COL[0])
axs[0].bar_label(marks,labels=[num(v,5 if v<D(".1") else 2) for v in infra_values],padding=4,fontsize=9)
axs[0].invert_yaxis()
axs[0].set_xlim(0,310)
axs[0].set_xlabel("USD/tháng")
axs[0].set_title("Chi phí hạ tầng dự phóng")
grid(axs[0],"x")
bars(axs[1],[num(n,0) for n in volumes],scenarios,"USD/phút",lambda x:num(x,5),[COL[1]]*3)
axs[1].set_xlabel("Phút hội thoại/tháng")
axs[1].set_title("AI + hạ tầng theo lưu lượng")
save(fig,"05-infrastructure")

def table(headers, data):
    return '<div class="table"><table><thead><tr>'+''.join(f'<th scope="col">{escape(str(h))}</th>' for h in headers)+'</tr></thead><tbody>'+''.join(
        '<tr>'+''.join(f'<{t}{attr}>{escape(str(v))}</{t}>' for j,v in enumerate(row)
                    for t,attr in [('th',' scope="row"') if j==0 else ('td','')])+'</tr>' for row in data)+'</tbody></table></div>'
def figure(name,alt,caption):
    image = base64.b64encode((FIG/f"{name}.png").read_bytes()).decode()
    return f'<figure><img alt="{escape(alt)}" src="data:image/png;base64,{image}"><figcaption>{escape(caption)} <a href="figures/{name}.svg">SVG</a></figcaption></figure>'
def card(name,val,note):
    return f'<div class="card"><dt>{name}</dt><dd>{val}</dd><small>{note}</small></div>'
def bookings(r):
    return f'{r["booking"]}/{r["n"]} ({pct(r["success"])})'
heads=["Metric","1 phiên · chạy lại","5 phiên"]
perf=[
    ["E2E Response Latency p50 / p95 (s)",*[f'{num(r["p50"],3)} / {num(r["p95"],3)}' for r in runs]],
    ["Lượt có audio / lượt đã gửi",*[f'{r["samples"]}/{r["attempts"]}' for r in runs]],
    ["Throughput (lượt có audio/phút)",*pair("throughput")],
    ["Booking Success Rate",*[bookings(r) for r in runs]],
    ["Thời lượng phiên đặt thành công (s)",*[", ".join(num(n,2) for n in r["booking_durations"]) for r in runs]],
    ["QA API Peak CPU",*[num(r["cpu"],2)+"%" for r in runs]],
    ["QA API Peak RAM (MiB)",*pair("mem",1)],
]
cost=[
    ["STT Cost (USD)",*money("stt")],
    ["LLM Cost (USD)",*money("llm")],
    ["TTS Cost (USD)",*money("tts")],
    ["Total AI Processing Cost (USD)",*money("total")],
    ["AI Processing Cost per Minute (USD/phút)",*money("ai_min")],
    ["AI Processing Cost per Conversation (USD/phiên)",*money("ai_session")],
    ["AI Processing Cost per Successful Booking (USD/booking)",*money("ai_booking")],
]
comparison = [
    [name+" p50 / p95 (ms)",*[f'{num(float(spans[s,k]["p50_ms"]),1)} / {num(float(spans[s,k]["p95_ms"]),1)} (n={spans[s,k]["count"]})' for s in stages]]
    for k,name in zip(components,component_names)]
delta=b["p95"]-a["p95"]
cards=''.join([
    card("E2E Response Latency",f'{num(b["p50"],2)} / {num(b["p95"],2)} s',"p50 / p95 · 15 lượt nhận audio"),
    card("Throughput",f'{num(b["throughput"])} lượt/phút',"Lượt nhận audio trong cửa sổ hoạt động"),
    card("Booking Success Rate",bookings(b),"Booking mô phỏng trên 5 phiên QA"),
    card("AI Processing Cost per Minute",f'{num(b["ai_min"],5)} USD',"Mỗi phút hội thoại quan sát được"),
    card("AI Processing Cost per Successful Booking",f'{num(b["ai_booking"],5)} USD',"Gồm chi phí của 3 phiên thất bại"),
    card("Projected Monthly Infrastructure Cost",f'{num(monthly)} USD',"730 giờ · trước hạn mức miễn phí và credits"),
])
css="""
:root{color-scheme:light;--ink:#193044;--muted:#476073;--line:#d6e1e9;--accent:#00695e;--paper:#fff;--soft:#f1f7f7}
*{box-sizing:border-box} body{margin:0;background:#edf2f5;color:var(--ink);font:16px/1.58 system-ui,"Segoe UI",sans-serif}
main{max-width:1100px;margin:auto;padding:0 clamp(1rem,4vw,3rem) 3rem;background:var(--paper)}
header{padding:3rem 0 1.2rem;border-bottom:1px solid var(--line)} h1{font-size:clamp(2rem,5vw,3.55rem);line-height:1.08;margin:0;letter-spacing:-.045em}
.subtitle{font-size:1.25rem;color:var(--accent);margin:.55rem 0 0;font-weight:650}
h2{font-size:1.62rem;line-height:1.2;margin:0 0 .65rem;letter-spacing:-.025em} h3{font-size:1.05rem}
section{padding:1.65rem 0;border-bottom:1px solid var(--line)} p{max-width:79ch;margin:.55rem 0 1rem}
a{color:#005b7a;text-underline-offset:.17em} nav{display:flex;gap:.5rem 1rem;flex-wrap:wrap;margin:1rem 0 0;font-size:.87rem}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,275px),1fr));gap:.75rem;margin:1rem 0 0}
.card{border:1px solid var(--line);border-top:3px solid var(--accent);background:var(--soft);padding:1rem}
.card dt{font-weight:650;font-size:.88rem}.card dd{font-size:clamp(1.25rem,2.8vw,1.85rem);font-weight:750;margin:.25rem 0;line-height:1.2}.card small,figcaption,.note{color:var(--muted)}
.table{overflow:auto;margin:1rem 0}table{border-collapse:collapse;width:100%;font-size:.94rem;font-variant-numeric:tabular-nums}
th,td{padding:.54rem .72rem;text-align:left;border-bottom:1px solid var(--line)}thead th{background:#eaf2f6}
td{white-space:nowrap}tbody th{font-weight:550}figure{margin:1rem 0 1.2rem;border:1px solid var(--line);padding:.65rem}
figure img{width:100%;height:auto;display:block}figcaption{font-size:.86rem;margin:.45rem .25rem .1rem}
details{margin:.7rem 0}summary{cursor:pointer;font-weight:650}li{margin:.3rem 0}
@media print{body{background:#fff}main{padding:0}figure,.card,tr{break-inside:avoid}nav{display:none}}
"""
html=f"""<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>GSM-08 — Performance &amp; Cost Evaluation | Pre-optimization Baseline</title><style>{css}</style></head><body><main>
<header><h1>GSM-08 — Performance &amp; Cost Evaluation</h1><p class="subtitle">Pre-optimization Baseline</p>
<nav aria-label="Mục lục"><a href="#performance">Hiệu năng</a><a href="#cost">Chi phí AI</a><a href="#infra">Hạ tầng</a><a href="#baseline">Bảng baseline</a><a href="#limits">Giới hạn</a></nav></header>
<section id="summary"><h2>1. Tóm tắt điều hành</h2>
<p>GSM-08 được đo trên kịch bản đặt xe bằng giọng nói ở mức 1 và 5 phiên đồng thời. Các KPI dưới đây lấy từ lượt 5 phiên, với {bookings(b)} booking thành công và E2E p95 đạt {num(b['p95'],2)} giây. Chi phí hạ tầng là dự phóng theo tháng.</p><dl class="cards">{cards}</dl></section>
<section id="method"><h2>2. Phương pháp đánh giá</h2>
<p>QA chạy cô lập trên GCP Singapore, máy e2-standard-8 (8 vCPU, 32 GiB RAM), dùng Google Chirp 2 cho STT, DeepSeek Flash cho LLM, Google Aoede cho TTS và VietMap thật. Lượt 5 phiên mô phỏng 5 người dùng với tài khoản và mã cuộc gọi riêng. Cả 5 chạy cùng một kịch bản đặt xe Cần Thơ, mỗi phiên tối đa bốn lượt WAV phát theo thời gian thực và chỉ đặt xe mô phỏng.</p>
<p>Hai cột xuyên suốt báo cáo là lượt <strong>chạy lại 1 phiên</strong> có đủ dữ liệu usage và lượt <strong>5 phiên đồng thời</strong>. E2E tính từ lúc gửi hết WAV đến khi client nhận khung audio đầu tiên của lượt đó. Throughput lấy số lượt có audio chia cho cửa sổ từ phiên đầu sẵn sàng đến sự kiện cuối cùng ở client. Chi phí AI lấy usage ghi nhận nhân đơn giá, trước hạn mức miễn phí và credits.</p></section>
<section id="performance"><h2>3. Hiệu năng khi tăng tải</h2>{table(heads,perf)}
{figure('01-e2e','So sánh E2E p50 và p95 giữa 1 và 5 phiên','Hình 1. p50 và p95 trên 4 và 15 lượt nhận audio. Phân vị nội suy tuyến tính.')}
<p>Ở 5 phiên, E2E p95 tăng {num(delta,2)} giây ({pct(delta/a['p95'])}). Trong các thành phần đã đo, LangGraph có mức tăng p95 lớn nhất. LangGraph bao gồm cả thời gian gọi DeepSeek và công cụ, nên các span có thể lồng nhau. p95 của TTS cũng tăng, dù p50 giảm.</p>
{figure('02-component-latency','Phân vị độ trễ các thành phần tại 1 và 5 phiên','Hình 2. Độ trễ span từ Cloud Trace, nhóm theo cửa sổ UTC. Các span có thể lồng nhau. Lượt 5 phiên có 21 span xử lý TTS, trong đó 20 span có RPC Google.')}
{figure('03-throughput-booking-resources','Thông lượng, tỷ lệ đặt xe, CPU và RAM theo mức đồng thời','Hình 3. CPU và RAM là đỉnh lấy mẫu của container QA API. CPU 100% tương ứng một lõi.')}
<p>Ba phiên không đặt được xe gồm một lỗi TTS, một kịch bản dừng khi agent vẫn yêu cầu chọn xe và một phản hồi hết xe phù hợp sau xác nhận. Thời lượng trong bảng tính cho cả phiên thành công, từ bắt đầu đến kết thúc.</p></section>
<section id="cost"><h2>4. Chi phí xử lý AI</h2>{table(heads,cost)}
<p>Lượt 5 phiên ghi nhận {num(b['stt_s'],0)} giây STT, {num(b['tts_chars'],0)} ký tự yêu cầu TTS trong sổ QA và {b['rpc']}/{b['rpc']} phản hồi DeepSeek có token usage. TTS ước tính 0,10818 USD theo đơn giá, chiếm <strong>{pct(float(b['tts']/b['total']))}</strong> chi phí AI theo sổ QA. Tổng ký tự gồm 42 ký tự đã ghi yêu cầu nhưng thiếu bản ghi kết thúc (0,00126 USD theo đơn giá). Phí thực tế của yêu cầu đó chưa được xác nhận. Chi phí theo phút chia cho tổng thời gian quan sát của các phiên. Chi phí mỗi booking thành công tính cả các phiên thất bại. Chi phí tiền tệ VietMap nằm ngoài phạm vi.</p>
{figure('04-ai-cost','Chi phí STT, LLM, TTS và chi phí theo phút, phiên, booking thành công','Hình 4. Chi phí tính từ usage lưu trong QA và đơn giá áp dụng. Các mức đồng thời có số phiên khác nhau.')}
</section>
<section id="infra"><h2>5. Hạ tầng và chi phí vận hành dự phóng</h2>
<p>Hạ tầng định lượng được là <strong>{num(monthly)} USD/tháng</strong>. Mô hình dùng 730 giờ, giữ cấu hình máy và dung lượng snapshot quan sát được, đồng thời ngoại suy mức sử dụng biến đổi trung bình mỗi giờ từ cửa sổ 128 giờ. Chi phí gộp lấy AI/phút của lượt 5 phiên cộng chi phí hạ tầng chia theo lưu lượng tháng.</p>
{figure('05-infrastructure','Chi phí hạ tầng theo khoản mục và tổng chi phí theo ba lưu lượng','Hình 5. Cả ba mức dùng cùng 262,19 USD/tháng, gồm phần biến đổi ngoại suy từ 128 lên 730 giờ. Egress ước tính từ payload đi ra ngoài.')}
{table(['Phút hội thoại/tháng','AI (USD/phút)','Hạ tầng (USD/phút)','Gộp (USD/phút)'],[[num(n,0),num(b['ai_min'],5),num(monthly/n,5),num(v,5)] for n,v in zip(volumes,scenarios)])}
</section>
<section id="findings"><h2>6. Phát hiện chính</h2><ul>
<li>Thông lượng lượt nhận audio tăng khi chạy đồng thời, nhưng chỉ {b['booking']}/{b['n']} phiên hoàn tất booking mô phỏng. Hai chỉ số đo hai kết quả khác nhau.</li>
<li>p95 của span LangGraph tăng từ 2,64 lên 3,95 giây. Các span lồng nhau nên mức tăng này chưa cho biết phần độ trễ E2E do LangGraph gây ra. Số đo CPU và RAM mô tả tài nguyên trong lượt thử, chưa cô lập nguyên nhân làm tăng độ trễ.</li>
<li>TTS chi phối chi phí AI. Khi số phút hội thoại tăng, phần hạ tầng trên mỗi phút giảm theo giả định giữ nguyên cấu hình.</li></ul></section>
<section id="baseline"><h2>7. Bảng baseline để đối chiếu sau tối ưu</h2>
{table(heads,perf+comparison+[[row[0],*row[1:]] for row in cost[3:]]+[['Projected Monthly Infrastructure Cost (USD/tháng)',num(monthly),num(monthly)]])}
<p class="note">Đây là mốc QA trước tối ưu, với cùng định nghĩa dùng cho cả hai cột.</p></section>
<section id="limits"><h2>8. Giới hạn đánh giá</h2><ul>
<li>Chỉ có một lượt 1 phiên và một lượt 5 phiên trong bảng đối chiếu. Mẫu nhỏ và p95 chỉ có tính mô tả. Mức 10 phiên chưa được đo.</li>
<li>Một phiên bị chặn vì kịch bản cố định không thích ứng khi hội thoại rẽ nhánh. Tỷ lệ 2/5 chỉ áp dụng cho lần chạy QA này.</li>
<li>E2E kết thúc khi client nhận audio. Thời điểm âm thanh phát qua loa chưa được đo.</li>
<li>Số liệu hạ tầng dự phóng bao gồm các khoản định lượng được. Ước tính TTS dùng số ký tự yêu cầu trong sổ QA. Một yêu cầu thiếu bản ghi kết thúc, như nêu ở phần chi phí AI.</li>
</ul><details><summary>Dữ liệu và phép tính</summary><ul>
<li><a href="gsm08-baseline-metrics.csv">CSV số đo, đơn vị, mốc đo và đường dẫn nguồn</a></li>
<li><a href="{paths(COMP)}">Phân vị Cloud Trace và số mẫu</a></li>
<li><a href="{paths(INFRA)}">Ngoại suy hạ tầng 730 giờ</a></li>
<li><a href="{paths(PRICING)}">Đơn giá AI sử dụng trong phép tính</a></li>
<li><a href="evidence/stage5-summary.md">Nhật ký lượt chạy lại và kiểm thử 5 phiên</a></li></ul></details></section>
</main></body></html>"""
(OUT/"gsm08-performance-cost-baseline.vi.html").write_text(html,encoding="utf-8")
print({k:[str(r[k]) for r in runs] for k in ("p50","p95","wall","throughput","cpu","mem","total","ai_min")})
