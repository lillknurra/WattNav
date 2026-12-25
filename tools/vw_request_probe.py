#!/usr/bin/env python3
"""Create a structural, privacy-reduced report of VW request API calls from a HAR.
Run locally. Never upload the original HAR. No network access or request replay.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlsplit, parse_qsl

HOSTS = {"eu-data-act.vwgroup-datahub.com", "eu-data-act.drivesomethinggreater.com"}
# Output only expected structural route segments, redact all other segments.
SEGMENTS = {"proxy_api","euda-apim","datarequest","vehicles","metadata","partial",
            "continuous","create","request","requests","subscription","subscriptions",
            "data","full","customised","customized","save","status","list","update"}
SAFE_KEYS = {"type","name","frequency","interval","duration","unit","period",
             "requestType","dataRequestType","dataType","dataClusters","clusters",
             "cluster","dataCluster","identifier","id","vin","vehicleId","startDate",
             "endDate","start","end","active","status","continuous","delivery",
             "deliveryFrequency","deliveryInterval","configuration","data","value",
             "metadata","selection","allData","selected","enabled","request",
             "requestName","payload","dataPoints","dataFields","dataset","datasets",
             "granularity","validity","expiration","schedule","frequencyUnit"}
SAFE_VALUES = {"ALL_DATA", "All Data", "ALL", "all", "partial", "continuous", "CONTINUOUS",
               "minutes", "MINUTES", "MINUTE", "minute", "PT15M", "PT900S",
               "15", "900", "unlimited", "UNLIMITED", "one-time", "ONETIME"}


def shape(obj, depth=0):
    if depth > 7:
        return "<depth-limit>"
    if isinstance(obj, dict):
        out = {}
        for i, (k, v) in enumerate(list(obj.items())[:50]):
            key = k if k.lower() in {v.lower() for v in SAFE_KEYS} else f"<other_field_{i}>"
            out[key] = shape(v, depth+1)
        return out
    if isinstance(obj, list):
        return {"count":len(obj), "sample":[shape(v, depth+1) for v in obj[:4]]}
    if isinstance(obj, bool) or obj is None:
        return obj
    if isinstance(obj, (int,float)):
        return obj if obj in (15, 900, 60, 1, 0, 365, 12) else "<number>"
    if isinstance(obj, str):
        return obj if obj in SAFE_VALUES else "<string>"
    return "<other>"


def analyze(har):
    calls=[]
    for e in har.get("log",{}).get("entries",[]):
        req=e.get("request",{})
        url=urlsplit(req.get("url",""))
        if url.scheme != "https" or url.hostname not in HOSTS or not url.path.startswith("/proxy_api/euda-apim/"):
            continue
        method=str(req.get("method","")).upper()
        if method not in {"GET","POST","PUT","PATCH","DELETE","OPTIONS"}:
            continue
        if method not in {"POST","PUT","PATCH","DELETE"} and not url.path.startswith("/proxy_api/euda-apim/datarequest"):
            continue
        path="/".join(s if s.lower() in SEGMENTS else "<redacted>" for s in url.path.split("/") if s)
        status = e.get("response",{}).get("status")
        report={"method":method,"path":"/"+path,"status":status if type(status) is int and 0 <= status <= 599 else None}
        # Never output headers, cookies, query values, response bodies, redirect URLs,
        # credentials, original timestamps, HAR filenames, VINs or user identifiers.
        query_keys=[k for k,_ in parse_qsl(url.query,keep_blank_values=True)]
        if query_keys:
            report["query_keys"]=[k if k in SAFE_KEYS else "<other_key>" for k in query_keys]
        body=req.get("postData",{}).get("text")
        if isinstance(body,str) and len(body)<1_000_000:
            try:
                report["body_shape"]=shape(json.loads(body))
            except (ValueError,TypeError):
                report["body_shape"]="<non-JSON body omitted>"
        calls.append(report)
    return {"tool":"WattNav VW request probe","matched_calls":len(calls),"calls":calls}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("har",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    if args.har.resolve()==args.output.resolve():
        p.error("Input and output must be different files")
    result=analyze(json.loads(args.har.read_text(encoding="utf-8-sig")))
    args.output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(f"Matched calls: {result['matched_calls']}. Inspect output before sharing; never send raw HAR.")
