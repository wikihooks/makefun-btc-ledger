
import sys, json
history={}
for line in sys.stdin:
    line=line.strip()
    if not line: continue
    try: row=json.loads(line)
    except Exception:
        print(json.dumps({"action":"hold"}), flush=True); continue
    asset=row.get("asset") or row.get("symbol") or "BTC"
    price=row.get("close") or row.get("price")
    if not isinstance(price,(int,float)) or price<=0:
        print(json.dumps({"action":"hold","asset":asset}), flush=True); continue
    hist=history.setdefault(asset,[]); hist.append(float(price)); hist=hist[-20:]; history[asset]=hist
    if len(hist)<5:
        print(json.dumps({"action":"hold","asset":asset}), flush=True); continue
    momentum=(hist[-1]/hist[-5]-1)
    peak=max(hist); drawdown=1-hist[-1]/peak if peak else 0
    if momentum>0.01 and drawdown<0.05:
        pct=min(100,max(20,int(momentum*2000)))
        print(json.dumps({"action":"buy","asset":asset,"pct":pct}), flush=True)
    elif momentum<-0.01 or drawdown>0.08:
        print(json.dumps({"action":"sell","asset":asset,"pct":100}), flush=True)
    else:
        print(json.dumps({"action":"hold","asset":asset}), flush=True)
