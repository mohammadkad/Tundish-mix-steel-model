"""
Author: Mohammad Kadkhodaei
GitHub: https://github.com/mohammadkad/Tundish-mix-steel-model
Units : kg, m, s; density kg/m3.
"""
import ast, math

def formula(f, v):
    def ev(n):
        if isinstance(n, ast.Constant): return n.value
        if isinstance(n, ast.Name): return v[n.id]
        if isinstance(n, ast.BinOp):
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Add): return a+b
            if isinstance(n.op, ast.Sub): return a-b
            if isinstance(n.op, ast.Mult): return a*b
            if isinstance(n.op, ast.Div): return a/b if b else 0   # DivByZeroResult
        raise ValueError("Formulas allow only + - * / and element names")
    p = lambda s: ev(ast.parse(str(s).upper(), mode="eval").body)
    den = p(f.get("den", 1))
    return (p(f["num"])/den if den else 0) + f.get("offset", 0)

def analysis(heat, forms, new_heat=None, x=0):
    """Ei = E_AIM1*C_old + E_AIM2*C_new, then formulas."""
    v = {k.upper(): a[1]*(1-x) + (new_heat or heat)["el"][k][1]*x for k, a in heat["el"].items()}
    for f in forms: v[f["name"]] = formula(f, v)
    return v

def limits(heat, forms):
    """[min, max] per element/formula, widened to include the heat's own value."""
    own = analysis(heat, forms)
    r = {k.upper(): (a[0], a[2]) for k, a in heat["el"].items()}
    for f in forms: r[f["name"]] = tuple(heat["f"][f["name"]])
    return {k: (min(a, own[k]), max(b, own[k])) for k, (a, b) in r.items()}

def transition(h1, h2, forms):
    """MixOk summary element: % new steel leaving grade 1 / entering grade 2."""
    l1, l2 = limits(h1, forms), limits(h2, forms)
    lo, hi = 1.0, 0.0
    for i in range(1001):
        x = i/1000
        for k, y in analysis(h1, forms, h2, x).items():
            if not l1[k][0]-1e-9 <= y <= l1[k][1]+1e-9: lo = min(lo, x)
            if not l2[k][0]-1e-9 <= y <= l2[k][1]+1e-9: hi = max(hi, x)
    return lo*100, hi*100

conc = lambda b: b[1]/(b[0]+b[1]) if b[0]+b[1] > 0 else 0   # b = [old, new]

def step(boxes, weight, out_m3, k, rho, drain_below):
    """CalculateMIXStep. out_m3 = volume leaving each box. Returns ladle inflow kg."""
    n = len(boxes); prev = [b[:] for b in boxes]
    start = sum(map(sum, boxes))
    out = [[v*rho*(1-conc(b)), v*rho*conc(b)] for b, v in zip(boxes, out_m3)]
    inflow = max(0, weight + sum(map(sum, out)) - start)     # GetInletFlow * dt
    for b, o, ki in zip(boxes, out, k):
        b[0] = max(0, b[0]-o[0]); b[1] = max(0, b[1]-o[1]) + inflow*ki
    target = sum(map(sum, boxes))/n
    left = [0, 0]
    for i, b in enumerate(boxes):                            # CalculateWeightDistrib
        right = [0, 0]
        if i < n-1:
            d = target - sum(b) - sum(left)
            c = conc(boxes[i+1] if d > 0 else b)
            right = [d*(1-c), d*c]
        for j in (0, 1): b[j] = max(0, b[j]+left[j]+right[j])
        left = [-right[0], -right[1]]
    total = sum(map(sum, boxes))
    if total and sum(b[1] for b in boxes)/total < drain_below:   # IsToDrain
        for b, p in zip(boxes, prev):
            b[0] = max(0, p[0]-sum(map(sum, out))/n); b[1] = max(0, total/n-b[0])
    return inflow

def simulate(c):
    t, s, heats, forms = c["tundish"], c["strands"], c["heats"], c.get("formulas", [])
    k, dt, rho = c["k"], float(t["dt"]), float(t["density"])
    n = len(k)
    if not 1 <= n <= 6 or abs(sum(k)-1) > 1e-3: raise ValueError("Give 1-6 K values that add up to 1")
    if dt < 1 or t["fill_rate"] <= 0 or len(heats) < 2: raise ValueError("Need dt >= 1, fill rate > 0 and 2 heats")
    if any(not 1 <= x["box"] <= n for x in s) or len({x["box"] for x in s}) != len(s):
        raise ValueError("Each strand needs its own box number")
    mult = min(2, max(.5, t["transition_multiplier"]))
    W = float(t["min_weight"]); boxes = [[W/n, 0] for _ in range(n)]
    cast = [0.0]*len(s); frames = []; events = []; trans = []; time = 0
    for h in range(1, len(heats)):
        old, new = heats[h-1], heats[h]
        boxes = [[sum(b), 0] for b in boxes]; ladle = float(new["ladle_weight"])
        lo, hi = transition(old, new, forms); trans.append([lo, hi]); done = set()
        while True:
            out = [0]*n
            for i, x in enumerate(s):
                v = x["speed"]/60*dt; cast[i] += v
                out[x["box"]-1] = v*x["width"]/1000*x["thickness"]/1000*mult
            cast_kg = sum(out)*rho
            if cast_kg <= 0: raise ValueError("At least one strand must be casting")
            want = min(ladle, t["fill_rate"]*dt, max(0, t["op_weight"]-W+cast_kg))
            new_w = max(0, W+want-cast_kg)
            if ladle <= 0 and new_w <= t["min_weight"]: break   # next ladle opens
            prev_c = [conc(b) for b in boxes]
            qin = step(boxes, new_w, out, k, rho, t["drain_below"]/100)
            ladle = max(0, ladle-want); W = new_w; time += dt
            fr = []
            for i, b in enumerate(boxes):
                p = conc(b)*100
                phys = t["mix_start"] <= p < t["mix_end"]
                chem = (p > lo) + 2*(p < hi)    # 0 ok, 1 old out, 2 new out, 3 both out
                fr.append([round(p, 2), round(sum(b)), int(phys), int(chem)])
                for j, x in enumerate(s):
                    if x["box"] != i+1: continue
                    for name, level in (("Mix start", t["mix_start"]), ("Heat separation", t["heat_sep"]), ("Mix end", t["mix_end"])):
                        if (j, name) not in done and prev_c[i]*100 < level <= p:
                            done.add((j, name))
                            events.append({"heat": new["id"], "strand": j+1, "event": name, "time": time,
                                           "mould_m": round(cast[j], 2), "cut_m": round(cast[j]+x["length"], 2)})
            frames.append({"t": time, "h": h, "w": round(W), "qin": round(qin/dt, 2), "qout": round(cast_kg/dt, 2),
                           "ladle": round(ladle), "boxes": fr, "cast": [round(v, 2) for v in cast]})
            if len(frames) > 20000: raise ValueError("Run too long: raise dt or casting speed")
    return {"frames": frames, "events": events, "transitions": trans,
            "limits": [limits(h, forms) for h in heats]}
