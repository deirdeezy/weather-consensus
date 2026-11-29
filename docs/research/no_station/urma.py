"""Extract the US station points from NOAA's public URMA grid with a portable reader and an optional ecCodes cross-check.

Only the Lambert grid and GRIB2 packing used by these files are supported. See
ECMWF's GRIB2 templates 3.30, 5.0, 5.3 and 7.3. Unknown formats fail closed.
"""
import argparse
import csv
from datetime import timedelta
import math
import struct
import time
from urllib import error, request

import numpy as np
import pandas as pd
from study import CACHE, START, TEST, END, STATIONS

US = [s for s in STATIONS if s.id.startswith("US")]
BASE = "https://noaa-urma-pds.s3.amazonaws.com/urma2p5."


def integer(b):
    return int.from_bytes(b, "big")


def signed(b):
    n = integer(b)
    sign = 1 << (len(b)*8-1)
    return sign-n if n & sign else n


def positions(g):
    if integer(g[12:14]) != 30 or g[14] != 1 or g[64] != 64 or g[63] != 0 or g[65:69] != g[69:73]:
        raise ValueError("unsupported grid or scan order")
    nx, ny = struct.unpack(">II",g[30:38])
    radius = integer(g[16:20])*10**(-signed(g[15:16]))
    phi = math.radians(signed(g[65:69])/1e6)
    n = math.sin(phi)
    lon0 = signed(g[51:55])/1e6
    def xy(lat,lon):
        rho = radius*math.cos(phi)/n*(math.tan(math.pi/4+phi/2)/
                                     math.tan(math.pi/4+math.radians(lat)/2))**n
        angle = n*math.radians((lon-lon0+180)%360-180)
        return rho*math.sin(angle), -rho*math.cos(angle)
    x0,y0 = xy(signed(g[38:42])/1e6, signed(g[42:46])/1e6)
    dx,dy = (v/1000 for v in struct.unpack(">II",g[55:63]))
    indices = []
    for s in US:
        x,y = xy(s.lat,s.lon)
        i,j = round((x-x0)/dx),round((y-y0)/dy)
        if not (0<=i<nx and 0<=j<ny):
            raise ValueError("point outside grid")
        indices.append(i+j*nx)
    return np.array(indices)


def unpack_at(buf, bits, width):
    """Read unsigned packed integers of variable width, MSB first."""
    octets = np.frombuffer(buf+b"\0"*4,dtype=np.uint8)
    pos = bits//8
    word = octets[pos].astype(np.int64)
    for j in (1,2,3):
        word = (word<<8) | octets[pos+j]
    if np.max(width+bits%8)>32:
        raise ValueError("unsupported GRIB field width")
    return (word >> (32-bits%8-width)) & ((1<<width)-1)


def values(message):
    if message[:4]!=b"GRIB" or message[7]!=2 or message[-4:]!=b"7777" or integer(message[8:16])!=len(message):
        raise ValueError("truncated GRIB2 message")
    sections = {}
    pos = 16
    while pos < len(message)-4:
        size = integer(message[pos:pos+4])
        if size < 5:
            raise ValueError("bad section")
        sections[message[pos+4]] = message[pos:pos+size]
        pos += size
    indices = positions(sections[3])
    r = sections[5]
    payload = sections[7][5:]
    if sections[6][5]!=255:
        raise ValueError("unsupported bitmap")
    kind, count = integer(r[9:11]), integer(r[5:9])
    ref = struct.unpack(">f",r[11:15])[0]
    if kind==0:
        x = unpack_at(payload,indices*r[19],r[19])
    elif kind==3 and r[21]==1 and r[22] in (0,1) and r[47]==1:
        ng, nb = integer(r[31:35]), r[48]
        first, minimum = integer(payload[:nb]), signed(payload[nb:2*nb])
        offset = 2*nb
        def groups(width):
            nonlocal offset
            length = (ng*width+7)//8
            a = unpack_at(payload[offset:offset+length],np.arange(ng)*width,width)
            offset += length
            return a
        refs = groups(r[19])
        widths = groups(r[36])+r[35]
        lengths = groups(r[46])*r[41]+integer(r[37:41])
        lengths[-1] = integer(r[42:46])
        if lengths.sum()!=count:
            raise ValueError("invalid group sizes")
        # Only the prefix through the last site is needed for first differences.
        stop = max(indices)+1
        groups_used = np.searchsorted(lengths.cumsum(),stop)+1
        lengths = lengths[:groups_used].copy()
        lengths[-1] -= lengths.sum()-stop
        w = np.repeat(widths[:groups_used],lengths)
        bases = np.repeat(refs[:groups_used],lengths)
        packed = unpack_at(payload[offset:], w.cumsum()-w, w)
        missing = ((w==0)&(bases==(1<<r[19])-1) | (w>0)&(packed==(1<<w)-1)) if r[22] else np.zeros(stop,bool)
        diffs = np.where(missing,0,bases+packed+minimum)
        diffs[np.flatnonzero(~missing)[0]] = first
        x = np.where(missing[indices],np.nan,diffs.cumsum()[indices])
    else:
        raise ValueError(f"unsupported packing {kind}")
    return (ref+x*2.0**signed(r[15:17]))*10.0**(-signed(r[17:19])), sections[4]


def read(url, span=None):
    req = request.Request(url,headers={"Range":f"bytes={span[0]}-{span[1]-1}"} if span else {})
    with request.urlopen(req,timeout=45) as reply:
        if span and reply.status!=206:
            raise ValueError("server ignored GRIB message range")
        return reply.read()


def reference_values(message, indexes):
    import eccodes as ec

    handle = ec.codes_new_from_message(message)
    try:
        grid = ec.codes_get(handle,"md5Section3")
        if grid not in indexes:
            nearest = ec.codes_grib_find_nearest_multiple(handle,False,[s.lat for s in US],[s.lon for s in US])
            indexes[grid] = [p["index"] for p in nearest]
        vals = np.array(ec.codes_get_double_elements(handle,"values",indexes[grid]))
        return np.where(vals==ec.codes_get(handle,"missingValue"),np.nan,vals)
    finally:
        ec.codes_release(handle)


def field(stamp, name, background=False, indexes=None):
    date,hour = stamp.strftime("%Y%m%d"),stamp.strftime("%H")
    root = BASE+date+"/urma2p5."
    if name.startswith("pcp"):
        data = read(root+date+hour+"."+name+".wexp.grb2")
    else:
        kind = "2dvarges" if background else "2dvaranl"
        url = root+"t"+hour+"z."+kind+"_ndfd.grb2_wexp"
        index = [s.split(":") for s in read(url+".idx").decode().splitlines()]
        i, = [i for i,r in enumerate(index) if r[3]==name and r[4]=="2 m above ground"]
        data = read(url,(int(index[i][1]), int(index[i+1][1])))
    v,p = values(data)
    if indexes is not None:
        official = reference_values(data,indexes)
        np.testing.assert_allclose(v,official,rtol=0,atol=1e-6,equal_nan=True)
        v = official
    if p[9:11] != {"TMAX":bytes([0,4]),"TMIN":bytes([0,5])}.get(name,bytes([1,8])):
        raise ValueError("wrong parameter")
    if name.startswith("pcp"):
        if np.any(v[np.isfinite(v)] < 0):
            raise ValueError("negative US accumulation")
        return v
    v -= 273.15
    if np.any(np.abs(v[np.isfinite(v)])>65):
        raise ValueError("invalid extrema")
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--background",action="store_true")
    ap.add_argument("--check-eccodes",action="store_true",help="independently decode each new field and compare")
    args = ap.parse_args()
    background = args.background
    indexes = {} if args.check_eccodes else None
    path = CACHE/("urma-background.csv" if background else "urma-fields.csv")
    done = set()
    if path.exists():
        with path.open() as f:
            done = {(r["utc"],r["field"]) for r in csv.DictReader(f)}
    with path.open("a") as f:
        writer = csv.writer(f)
        if not done:
            writer.writerow(["utc","field",*[s.id for s in US]])
        for d in pd.date_range(TEST if background else START,pd.Timestamp(END)+timedelta(days=1)):
            # 06-to-06 totals plus the end-minus-start edge hours for MST and PST.
            fields = [(h,"pcp_06h") for h in (0,6,12,18)]+[(7,"pcp_01h"),(8,"pcp_01h"),(8,"TMAX"),(20,"TMIN")]
            if background:
                fields = [(8,"TMAX"),(20,"TMIN")]
            for h,k in fields:
                t = d+timedelta(hours=h)
                stamp = t.isoformat()
                if (stamp,k) in done:
                    continue
                for attempt in range(4):
                    try:
                        v = field(t,k,background,indexes)
                        break
                    except error.HTTPError as exc:
                        if exc.code==404:
                            v = np.full(len(US),np.nan)
                            break
                        if attempt==3:
                            raise
                        time.sleep(2**attempt)
                    except OSError:
                        if attempt==3:
                            raise
                        time.sleep(2**attempt)
                if indexes is not None and np.isfinite(v).any():
                    with (CACHE/"decoder-checks.csv").open("a") as audit:
                        csv.writer(audit).writerow([stamp,k,"background" if background else "analysis",len(US)])
                writer.writerow([stamp,k,*v])
                f.flush()
            print(d.date(),flush=True)


if __name__=="__main__":
    main()
