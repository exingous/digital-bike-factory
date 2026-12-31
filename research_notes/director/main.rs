// Throwaway: which way of choosing machines and people is best? A factory in weeks, not in minutes.
use std::thread;
const K: usize = 11;
const F: usize = 18;
const H: usize = 12;
const LIFE: f64 = 416.0;
const MIN: [f64; 10] = [8.0, 5.0, 15.5, 7.0, 10.2, 3.5, 10.0, 11.5, 14.5, 7.3];
const PRICE: [f64; 10] = [45e3, 63e3, 12e3, 20e3, 35e3, 3e3, 25e3, 5e3, 6e3, 15e3];
const LEAD: [usize; 10] = [8, 8, 3, 4, 8, 2, 8, 2, 2, 4];
#[derive(Clone)]
struct Rng(u64);
impl Rng {
    fn new(s: u64) -> Self {
        let mut r = Rng(s.wrapping_mul(0x9E3779B97F4A7C15) ^ 0xD1B54A32D192ED03);
        for _ in 0..4 {
            r.next();
        }
        r
    }
    fn next(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        self.0 = x;
        x.wrapping_mul(0x2545F4914F6CDD1D)
    }
    fn u(&mut self) -> f64 {
        (self.next() >> 11) as f64 / (1u64 << 53) as f64
    }
    fn r(&mut self, a: f64, b: f64) -> f64 {
        a + (b - a) * self.u()
    }
    fn lr(&mut self, a: f64, b: f64) -> f64 {
        self.r(a.ln(), b.ln()).exp()
    }
    fn n(&mut self) -> f64 {
        (-2.0 * self.u().max(1e-300).ln()).sqrt() * (6.283185307 * self.u()).cos()
    }
}
#[derive(Clone)]
struct World {
    m: [f64; 10],
    d0: f64,
    grow: f64,
    phase: f64,
    margin: f64,
    space: f64,
    weeks: usize,
    real: Vec<f64>,
    cash: f64,
    rent: f64,
    start: usize,
    busy: bool,
    run_in: f64,
}
impl World {
    fn plan(&self, w: usize) -> f64 {
        let t = (w as f64 / 156.0).min(1.5);
        self.d0 * (1.0 + (self.grow - 1.0) * t) * (1.0 + 0.4 * (6.283185307 * (w as f64 / 52.0 + self.phase)).sin())
    }
    fn new(seed: u64, weeks: usize, mid: bool) -> World {
        let mut r = Rng::new(seed);
        let mut m = MIN;
        for x in &mut m {
            *x *= r.r(0.75, 1.3);
        }
        let d0 = r.lr(250.0, 2000.0);
        let grow = r.lr(0.6, 3.0);
        let busy = mid && r.u() < 0.6;
        let start = if busy { r.r(0.0, 104.0) as usize } else { 0 };
        let mut w = World {
            m,
            d0,
            grow,
            phase: r.u(),
            margin: 130.0 * r.r(0.85, 1.15),
            space: 0.0,
            weeks,
            real: vec![],
            cash: 0.0,
            rent: 0.0,
            start,
            busy,
            run_in: r.lr(0.5, 1.5),
        };
        let need: f64 = (0..10).map(|s| (d0 * 1.15 * m[s] / 3840.0).ceil()).sum();
        let cost: f64 = (0..10).map(|s| (d0 * 1.15 * m[s] / 3840.0).ceil() * PRICE[s]).sum();
        w.space = (need * r.r(0.95, 2.2)).max(12.0);
        w.cash = cost * r.lr(0.7, 2.5) + d0 * 600.0;
        w.rent = 8e3 + 500.0 * w.space;
        w.real = luck(&mut r, start + weeks, 1.0);
        w
    }
    fn again(&self, seed: u64, weeks: usize, mid: bool) -> World {
        let mut o = World::new(seed, weeks, mid);
        let mut w = self.clone();
        w.start = o.start;
        w.busy = o.busy;
        w.run_in = o.run_in;
        w.weeks = weeks;
        w.real = std::mem::take(&mut o.real);
        w
    }
}
// What really comes, against the plan: it drifts, and now and then it jumps for good. Nobody is told.
fn luck(r: &mut Rng, n: usize, from: f64) -> Vec<f64> {
    let mut l = from.ln();
    let mut v = vec![];
    for _ in 0..n {
        l = l * 0.995 + 0.025 * r.n();
        if r.u() < 1.0 / 90.0 {
            l += r.r(-0.6, 0.5);
        }
        v.push((l + 0.13 * r.n()).exp());
    }
    v
}
#[derive(Clone)]
struct S {
    w: usize,
    mach: [Vec<f64>; 10],
    coming: Vec<(usize, usize)>,
    people: f64,
    hires: Vec<(usize, f64)>,
    queue: f64,
    rep: f64,
    cash: f64,
    trend: f64,
    last: f64,
    paid: f64,
}
#[derive(Clone)]
enum Brain {
    Rule([f64; 7]),
    Lin(Vec<f64>),
    Net(Vec<f64>),
    Skip(Vec<f64>),
}
fn cap(w: &World, s: &S, k: usize, with: bool) -> f64 {
    if k < 10 {
        (s.mach[k].len() + if with { s.coming.iter().filter(|c| c.1 == k).count() } else { 0 }) as f64 * 3840.0 / w.m[k]
    } else {
        (s.people + if with { s.hires.iter().map(|h| h.1).sum::<f64>() } else { 0.0 }) * 2040.0 / w.m.iter().sum::<f64>()
    }
}
fn used(s: &S) -> f64 {
    s.mach.iter().map(|m| m.len()).sum::<usize>() as f64 + s.coming.len() as f64
}
struct Seen {
    trend: f64,
    rep: f64,
    near: [f64; 12],
    far_mean: f64,
    far_max: f64,
    half: f64,
}
fn look(w: &World, s: &S) -> Seen {
    let t = s.w;
    let mut near = [0.0; 12];
    for i in 0..12 {
        near[i] = w.plan(t + i) * s.trend * s.rep / 100.0;
    }
    let y: Vec<f64> = (0..13).map(|i| w.plan(t + i * 4) * s.trend).collect();
    Seen {
        trend: s.trend,
        rep: s.rep,
        near,
        far_mean: y.iter().sum::<f64>() / 13.0,
        far_max: y.iter().cloned().fold(0.0, f64::max),
        half: y[..7].iter().cloned().fold(0.0, f64::max),
    }
}
fn facts(w: &World, s: &S, e: &Seen, k: usize, open: bool, caps: &[f64; K], low: f64) -> [f64; F] {
    let c = caps[k].max(1.0);
    let end = w.start + w.weeks;
    let lead = if open {
        0
    } else if k < 10 {
        LEAD[k]
    } else {
        3
    };
    let price = if k < 10 { PRICE[k] } else { 4000.0 };
    let each = if k < 10 {
        3840.0 / w.m[k]
    } else {
        2040.0 / w.m.iter().sum::<f64>()
    };
    [
        1.0,
        e.near[0] / c - 1.0,
        e.near[lead] / c - 1.0,
        e.far_mean / c - 1.0,
        e.far_max / c - 1.0,
        e.half / c - 1.0,
        (s.queue / low.max(1.0)).min(8.0) / 4.0,
        1.0 - e.rep / 100.0,
        low / c,
        (price / s.cash.max(1.0)).min(2.0),
        1.0 - used(s) / w.space,
        0.0 * end as f64,
        (price / (w.margin * each) / 52.0).min(3.0),
        if k == 10 { 1.0 } else { 0.0 },
        if open { 1.0 } else { 0.0 },
        e.trend - 1.0,
        (s.cash / (s.people * 1200.0 + w.rent) / 26.0).clamp(-1.0, 2.0),
        if k == 10 { (1200.0 / (w.margin * each)).min(3.0) } else { 0.0 },
    ]
}
fn think(b: &Brain, x: &[f64; F]) -> [f64; 2] {
    let lin = |p: &[f64]| {
        let mut o = [0.0; 2];
        for a in 0..2 {
            for i in 0..F {
                o[a] += p[a * F + i] * x[i];
            }
        }
        o
    };
    let mlp = |p: &[f64]| {
        let mut h = [0.0; H];
        for j in 0..H {
            for i in 0..F {
                h[j] += p[j * F + i] * x[i];
            }
            h[j] = h[j].tanh();
        }
        let q = &p[H * F..];
        let mut o = [0.0; 2];
        for a in 0..2 {
            for j in 0..H {
                o[a] += q[a * H + j] * h[j];
            }
        }
        o
    };
    match b {
        Brain::Lin(p) => lin(p),
        Brain::Net(p) => mlp(p),
        Brain::Skip(p) => {
            let (a, c) = (lin(&p[..2 * F]), mlp(&p[2 * F..]));
            [a[0] + c[0], a[1] + c[1]]
        }
        // How a sensible boss does it: buy what will be too small when it arrives, let go what is far too large for a year.
        Brain::Rule(p) => {
            let people = x[13] > 0.5;
            let (near, year) = (x[2] + 1.0, x[4] + 1.0);
            if people {
                [near * (1.0 + p[6] * x[6]) - p[2], p[3] - near]
            } else {
                [
                    (1.0 - p[4]) * near + p[4] * year + p[6] * x[6] - p[0] - if x[16] * 26.0 < p[5] * 26.0 { 9.0 } else { 0.0 },
                    p[1] - year,
                ]
            }
        }
    }
}
fn act(w: &World, s: &mut S, b: &Brain, extra: Option<(usize, i32)>, scale: f64) {
    let open = s.w == w.start && !w.busy && s.paid == 0.0 && s.people < 0.5;
    let mut rounds = if open { 400 } else { 4 };
    if open {
        for k in 0..10 {
            s.mach[k].push(0.0);
            s.cash -= PRICE[k];
            s.paid += 1.0;
        }
        s.people = 4.0;
        s.cash -= 4.0 * 3000.0;
    }
    let mut seen = look(w, s);
    if open {
        for x in &mut seen.near {
            *x *= scale;
        }
        seen.far_mean *= scale;
        seen.far_max *= scale;
        seen.half *= scale;
    }
    if let Some((k, d)) = extra {
        if d > 0 {
            buy(w, s, k, open);
        } else {
            sell(w, s, k);
        }
    }
    while rounds > 0 {
        rounds -= 1;
        let mut caps = [0.0; K];
        for k in 0..K {
            caps[k] = cap(w, s, k, true);
        }
        let low = (0..K).map(|k| cap(w, s, k, false)).fold(1e18, f64::min);
        let (mut bk, mut bv, mut sk, mut sv) = (99, 0.0, 99, 0.0);
        for k in 0..K {
            let o = think(b, &facts(w, s, &seen, k, open, &caps, low));
            if o[0] > bv && can(w, s, k) {
                bv = o[0];
                bk = k;
            }
            if o[1] > sv && !open && (if k < 10 { s.mach[k].len() > 1 } else { s.people > 5.0 }) {
                sv = o[1];
                sk = k;
            }
        }
        if bk < 99 {
            buy(w, s, bk, open);
        } else if sk < 99 {
            sell(w, s, sk);
        } else {
            break;
        }
    }
}
fn can(w: &World, s: &S, k: usize) -> bool {
    if k < 10 {
        s.cash >= PRICE[k] && used(s) + 1.0 <= w.space
    } else {
        s.cash > -600.0 * w.d0
    }
}
fn chunk(s: &S) -> f64 {
    (s.people * 0.04).round().max(1.0)
}
fn buy(w: &World, s: &mut S, k: usize, open: bool) {
    if !can(w, s, k) {
        return;
    }
    if k < 10 {
        s.cash -= PRICE[k];
        if open {
            s.mach[k].push(0.0)
        } else {
            s.coming.push((s.w + LEAD[k], k))
        }
    } else {
        let n = chunk(s);
        s.cash -= 3000.0 * n;
        if open {
            s.people += n
        } else {
            s.hires.push((s.w + 3, n))
        }
    }
}
fn sell(_w: &World, s: &mut S, k: usize) {
    if k < 10 {
        if s.mach[k].len() > 1 {
            let a = s.mach[k].remove(0);
            s.cash += 0.4 * PRICE[k] * (1.0 - a / LIFE).max(0.0);
        }
    } else if s.people > 5.0 {
        let n = chunk(s);
        s.people -= n;
        s.cash -= 4800.0 * n;
    }
}
fn week(w: &World, s: &mut S, real: f64) {
    let t = s.w;
    let mut i = 0;
    while i < s.coming.len() {
        if s.coming[i].0 <= t {
            let k = s.coming.remove(i).1;
            s.mach[k].push(0.0)
        } else {
            i += 1
        }
    }
    i = 0;
    while i < s.hires.len() {
        if s.hires[i].0 <= t {
            s.people += s.hires.remove(i).1
        } else {
            i += 1
        }
    }
    let o = w.plan(t) * real * s.rep / 100.0;
    s.trend += 0.12 * (real - s.trend);
    s.last = o;
    s.queue += o;
    let mut c = 0.0;
    for k in 0..K {
        c += cap(w, s, k, false).powi(-10);
    }
    let c = c.powf(-0.1);
    let wait = s.queue / c;
    let made = c.min(s.queue * 0.75);
    s.queue -= made;
    let late = ((wait - 2.2) / 1.5).clamp(0.0, 1.0);
    let cut = (0.25 * (wait - 2.2).max(0.0)).min(0.5);
    s.rep = (s.rep - 25.0 * late + if late == 0.0 { 2.0 } else { 0.0 }).clamp(5.0, 100.0);
    s.cash += made * w.margin * (1.0 - 0.0) - made * w.margin * 4.0 * cut - s.people * 1200.0 - w.rent;
    if s.cash < 0.0 {
        s.cash += s.cash * 0.1 / 52.0;
    }
    for m in &mut s.mach {
        for a in m.iter_mut() {
            *a += 1.0;
        }
    }
    s.w += 1;
}
fn worth(s: &S) -> f64 {
    let mut v = s.cash;
    for k in 0..10 {
        for a in &s.mach[k] {
            v += PRICE[k] * (1.0 - a / LIFE).max(0.0);
        }
    }
    v + s.coming.iter().map(|c| PRICE[c.1]).sum::<f64>()
}
fn begin(w: &World) -> S {
    let mut s = S {
        w: w.start,
        mach: Default::default(),
        coming: vec![],
        people: 0.0,
        hires: vec![],
        queue: 0.0,
        rep: 100.0,
        cash: w.cash,
        trend: 1.0,
        last: 0.0,
        paid: 0.0,
    };
    if w.busy {
        let d = w.plan(w.start) * w.run_in;
        for k in 0..10 {
            for i in 0..(d * w.m[k] / 3840.0).ceil() as usize {
                s.mach[k].push(((i * 37) % 200) as f64);
            }
        }
        s.people = (d * w.m.iter().sum::<f64>() / 2040.0).ceil().max(5.0);
        s.queue = d;
        s.cash = w.cash * 0.4;
        s.trend = w.real[w.start.saturating_sub(1)];
    }
    s
}
// Profit a week for each bike a week that was ordered at the start, in $, so that large and small factories count alike.
fn score(w: &World, s: &S, from: f64) -> f64 {
    (worth(s) - from) / w.weeks as f64 / w.d0
}
fn play(w: &World, b: &Brain, ahead: Option<&Brain>) -> f64 {
    let mut s = begin(w);
    let from = worth(&s);
    let end = w.start + w.weeks;
    while s.w < end {
        if let Some(base) = ahead {
            if (s.w - w.start) % 4 == 0 {
                ahead_act(w, &mut s, base)
            } else {
                act(w, &mut s, base, None, 1.0)
            }
        } else {
            act(w, &mut s, b, None, 1.0);
        }
        let r = w.real[s.w];
        week(w, &mut s, r);
    }
    score(w, &s, from)
}
// Each idea is played on for a year in 8 made-up futures. Those are new luck, never the real one.
fn ahead_act(w: &World, s: &mut S, b: &Brain) {
    let open = s.w == w.start && !w.busy;
    let n = 8;
    let to = (s.w + 52).min(w.start + w.weeks);
    let mut r = Rng::new((s.w as u64) << 32 ^ (w.d0 * 1e6) as u64);
    let fut: Vec<Vec<f64>> = (0..n).map(|_| luck(&mut r, to - s.w, s.trend)).collect();
    let mut ideas: Vec<S> = vec![];
    let mut add = |e: Option<(usize, i32)>, sc: f64, none: bool| {
        let mut x = s.clone();
        if !none {
            act(w, &mut x, b, e, sc);
        }
        ideas.push(x);
    };
    add(None, 1.0, false);
    if open {
        for sc in [0.6, 0.75, 0.87, 1.15, 1.3, 1.6] {
            add(None, sc, false);
        }
    } else {
        add(None, 1.0, true);
        for k in 0..K {
            add(Some((k, 1)), 1.0, false);
        }
        add(Some((10, -1)), 1.0, false);
    }
    let mut best = 0;
    let mut gain = 0.0;
    let mut base = vec![];
    for (i, x) in ideas.iter().enumerate() {
        let v: Vec<f64> = fut
            .iter()
            .map(|f| {
                let mut y = x.clone();
                let mut j = 0;
                while y.w < to {
                    if j > 0 {
                        act(w, &mut y, b, None, 1.0);
                    }
                    let q = f[j];
                    week(w, &mut y, q);
                    j += 1;
                }
                worth(&y)
            })
            .collect();
        if i == 0 {
            base = v;
            continue;
        }
        let d: Vec<f64> = v.iter().zip(&base).map(|(a, b)| a - b).collect();
        let m = d.iter().sum::<f64>() / n as f64;
        let se = (d.iter().map(|x| (x - m).powi(2)).sum::<f64>() / 56.0).sqrt();
        if m > 1.0 * se && m > gain {
            gain = m;
            best = i;
        }
    }
    *s = ideas.swap_remove(best);
}
fn many(jobs: &[(Brain, Vec<World>)], ahead: bool) -> Vec<Vec<f64>> {
    let n = 7.min(jobs.len()).max(1);
    let next = std::sync::atomic::AtomicUsize::new(0);
    let mut out = vec![vec![]; jobs.len()];
    let r: Vec<Vec<(usize, Vec<f64>)>> = thread::scope(|sc| {
        let hs: Vec<_> = (0..n)
            .map(|_| {
                sc.spawn(|| {
                    let mut v = vec![];
                    loop {
                        let i = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                        if i >= jobs.len() {
                            break v;
                        }
                        let (b, ws) = &jobs[i];
                        v.push((i, ws.iter().map(|w| play(w, b, if ahead { Some(b) } else { None })).collect()));
                    }
                })
            })
            .collect();
        hs.into_iter().map(|h| h.join().unwrap()).collect()
    });
    for v in r {
        for (i, x) in v {
            out[i] = x;
        }
    }
    out
}
fn mean(v: &[f64]) -> f64 {
    v.iter().sum::<f64>() / v.len() as f64
}
fn worlds(from: u64, n: usize, weeks: usize, mid: bool) -> Vec<World> {
    (0..n as u64).map(|i| World::new(from + i, weeks, mid)).collect()
}
fn genetic(
    seed: u64,
    gens: usize,
    pop: usize,
    games: usize,
    weeks: usize,
    mk: &dyn Fn(Vec<f64>) -> Brain,
    size: usize,
    init: &dyn Fn(&mut Rng) -> Vec<f64>,
    judge: &[World],
) -> (Vec<f64>, f64) {
    let mut r = Rng::new(seed);
    let mut p: Vec<Vec<f64>> = (0..pop).map(|_| init(&mut r)).collect();
    let mut best = (p[0].clone(), -1e18);
    for g in 0..gens {
        let ws = worlds(1_000_000 * (seed + 1) + (g * games) as u64, games, weeks, true);
        let f = many(&p.iter().map(|x| (mk(x.clone()), ws.clone())).collect::<Vec<_>>(), false);
        let mut o: Vec<usize> = (0..pop).collect();
        let m: Vec<f64> = f.iter().map(|v| mean(v)).collect();
        o.sort_by(|a, b| m[*b].total_cmp(&m[*a]));
        if g % 5 == 4 || g + 1 == gens {
            let top: Vec<Vec<f64>> = o[..3].iter().map(|i| p[*i].clone()).collect();
            for (x, v) in top.iter().zip(split(judge, &top, mk)) {
                if v > best.1 {
                    best = (x.clone(), v);
                }
            }
        }
        let par: Vec<Vec<f64>> = o[..pop / 5].iter().map(|i| p[*i].clone()).collect();
        let mut n: Vec<Vec<f64>> = par[..4].to_vec();
        while n.len() < pop {
            let a = &par[(r.u() * par.len() as f64) as usize];
            let b = &par[(r.u() * par.len() as f64) as usize];
            let s = 0.3 * (1.0 - 0.8 * g as f64 / gens as f64);
            n.push(
                (0..size)
                    .map(|i| {
                        let v = if r.u() < 0.5 { a[i] } else { b[i] };
                        if r.u() < 0.25 {
                            v + s * r.n()
                        } else {
                            v
                        }
                    })
                    .collect(),
            );
        }
        p = n;
    }
    best
}
fn split(judge: &[World], xs: &[Vec<f64>], mk: &dyn Fn(Vec<f64>) -> Brain) -> Vec<f64> {
    let mut j = vec![];
    for x in xs {
        for c in judge.chunks(judge.len() / 8 + 1) {
            j.push((mk(x.clone()), c.to_vec()));
        }
    }
    let r = many(&j, false);
    let n = j.len() / xs.len();
    r.chunks(n).map(|c| mean(&c.concat())).collect()
}
fn es(
    seed: u64,
    gens: usize,
    pairs: usize,
    games: usize,
    weeks: usize,
    mk: &dyn Fn(Vec<f64>) -> Brain,
    mut x: Vec<f64>,
    judge: &[World],
) -> (Vec<f64>, f64) {
    let mut r = Rng::new(seed ^ 0xE5);
    let n = x.len();
    let (mut m1, mut m2) = (vec![0.0; n], vec![0.0; n]);
    let mut best = (x.clone(), split(judge, &[x.clone()], mk)[0]);
    let sg: f64 = std::env::var("SG").map(|x| x.parse().unwrap()).unwrap_or(0.05);
    for g in 0..gens {
        let ws = worlds(1_000_000 * (seed + 1) + 500_000 + (g * games) as u64, games, weeks, true);
        let e: Vec<Vec<f64>> = (0..pairs).map(|_| (0..n).map(|_| r.n()).collect()).collect();
        let mut j = vec![];
        for v in &e {
            for s in [sg, -sg] {
                j.push((mk(x.iter().zip(v).map(|(a, b)| a + s * b).collect()), ws.clone()));
            }
        }
        let f: Vec<f64> = many(&j, false).iter().map(|v| mean(v)).collect();
        let mut o: Vec<usize> = (0..f.len()).collect();
        o.sort_by(|a, b| f[*a].total_cmp(&f[*b]));
        let mut rk = vec![0.0; f.len()];
        for (i, k) in o.iter().enumerate() {
            rk[*k] = i as f64 / (f.len() - 1) as f64 - 0.5;
        }
        let t = (g + 1) as f64;
        let lr = 0.03 * (1.0 - 0.7 * g as f64 / gens as f64);
        for i in 0..n {
            let d: f64 = e.iter().enumerate().map(|(q, v)| (rk[2 * q] - rk[2 * q + 1]) * v[i]).sum::<f64>() / (pairs as f64 * 2.0 * sg);
            m1[i] = 0.9 * m1[i] + 0.1 * d;
            m2[i] = 0.99 * m2[i] + 0.01 * d * d;
            x[i] += lr * (m1[i] / (1.0 - 0.9f64.powf(t))) / ((m2[i] / (1.0 - 0.99f64.powf(t))).sqrt() + 1e-8);
        }
        if g % 5 == 4 || g + 1 == gens {
            let v = split(judge, &[x.clone()], mk)[0];
            if v > best.1 {
                best = (x.clone(), v);
            }
        }
    }
    best
}
fn trace() {
    for seed in [1u64, 2, 3, 4] {
        let w = World::new(900_000_000 + seed, 156, false);
        let mut s = begin(&w);
        let b = Brain::Rule([0.85, 0.4, 0.95, 0.7, 0.3, 0.3, 0.0]);
        println!(
            "d0 {:.0} grow {:.2} space {:.0} cash {:.0} rent {:.0} margin {:.0}",
            w.d0, w.grow, w.space, w.cash, w.rent, w.margin
        );
        let from = worth(&s);
        while s.w < 156 {
            act(&w, &mut s, &b, None, 1.0);
            let r = w.real[s.w];
            if s.w % 13 == 0 {
                let caps: Vec<f64> = (0..K).map(|k| cap(&w, &s, k, false)).collect();
                println!(
                    "w{} plan {:.0} real {:.2} low {:.0} people {:.0} used {:.0} queue {:.0} rep {:.0} cash {:.0}k at {}",
                    s.w,
                    w.plan(s.w),
                    r,
                    caps.iter().cloned().fold(1e9, f64::min),
                    s.people,
                    used(&s),
                    s.queue,
                    s.rep,
                    s.cash / 1e3,
                    (0..K).min_by(|a, b| caps[*a].total_cmp(&caps[*b])).unwrap()
                );
            }
            week(&w, &mut s, r);
        }
        println!("score {:.1}", score(&w, &s, from));
    }
}
// Seldom (`every` weeks) or never again after the opening.
fn slow(w: &World, b: &Brain, every: usize) -> f64 {
    let mut s = begin(w);
    let from = worth(&s);
    while s.w < w.start + w.weeks {
        if (s.w - w.start) % every == 0 {
            act(w, &mut s, b, None, 1.0);
        }
        let r = w.real[s.w];
        week(w, &mut s, r);
    }
    score(w, &s, from)
}
fn line(n: &str, v: &[f64]) {
    let m = mean(v);
    let sd = (v.iter().map(|x| (x - m).powi(2)).sum::<f64>() / (v.len() - 1) as f64).sqrt();
    println!("{n:44} {m:7.2} ± {:.2}", 1.98 * sd / (v.len() as f64).sqrt());
}
fn extra(sd: u64) {
    let judge = worlds(800_000_000, 160, 52, true);
    let small = |r: &mut Rng| (0..2 * F).map(|_| 0.1 * r.n()).collect::<Vec<f64>>();
    let (g, _) = genetic(sd, 150, 120, 48, 52, &|x| Brain::Lin(x), 2 * F, &small, &judge);
    let b = Brain::Lin(g);
    let test = worlds(900_000_000, 300, 156, false);
    let every: Vec<f64> = test.iter().map(|w| play(w, &b, None)).collect();
    line("every Monday", &every);
    for e in [4usize, 13, 1000] {
        let v: Vec<f64> = test.iter().zip(&every).map(|(w, x)| slow(w, &b, e) - x).collect();
        line(&format!("only every {e} weeks, against every Monday"), &v);
    }
    let mut d = vec![];
    let mut hours = 0.0;
    for i in 0..12u64 {
        let f = &test[i as usize];
        let t = std::time::Instant::now();
        let j: Vec<World> = (0..60).map(|q| f.again(700_000_000 + i * 1000 + q, 52, true)).collect();
        let mut r = Rng::new(sd * 100 + i);
        let mut p: Vec<Vec<f64>> = (0..60).map(|_| small(&mut r)).collect();
        let mut best = (p[0].clone(), -1e18);
        for gen in 0..80 {
            let ws: Vec<World> = (0..24)
                .map(|q| f.again(600_000_000 + i * 100_000 + gen * 24 + q, 52, true))
                .collect();
            let v = many(&p.iter().map(|x| (Brain::Lin(x.clone()), ws.clone())).collect::<Vec<_>>(), false);
            let m: Vec<f64> = v.iter().map(|v| mean(v)).collect();
            let mut o: Vec<usize> = (0..60).collect();
            o.sort_by(|a, b| m[*b].total_cmp(&m[*a]));
            if gen % 5 == 4 {
                let v = split(&j, &[p[o[0]].clone()], &|x| Brain::Lin(x))[0];
                if v > best.1 {
                    best = (p[o[0]].clone(), v);
                }
            }
            let par: Vec<Vec<f64>> = o[..12].iter().map(|i| p[*i].clone()).collect();
            let mut n = par[..4].to_vec();
            while n.len() < 60 {
                let a = &par[(r.u() * 12.0) as usize];
                let b = &par[(r.u() * 12.0) as usize];
                let s = 0.3 * (1.0 - 0.8 * gen as f64 / 80.0);
                n.push(
                    (0..2 * F)
                        .map(|i| {
                            let v = if r.u() < 0.5 { a[i] } else { b[i] };
                            if r.u() < 0.25 {
                                v + s * r.n()
                            } else {
                                v
                            }
                        })
                        .collect(),
                );
            }
            p = n;
        }
        let own = Brain::Lin(best.0);
        let v: Vec<f64> = (0..60)
            .map(|q| {
                let w = f.again(500_000_000 + i * 1000 + q, 156, false);
                play(&w, &own, None) - play(&w, &b, None)
            })
            .collect();
        d.push(mean(&v));
        hours += t.elapsed().as_secs_f64();
    }
    line("a brain for one factory, against the general", &d);
    eprintln!("{hours}");
}
// Leo's combination, with all the time it wants: the genetic algorithm to the end, then the network goes on from its answer.
fn combo(sd: u64) {
    let judge = worlds(800_000_000, 160, 156, true);
    let fresh = worlds(810_000_000, 400, 156, true);
    let test = worlds(900_000_000, 300, 156, false);
    let mut r = Rng::new(sd * 31 + 7);
    let n0 = 2 * F;
    let small = |r: &mut Rng| (0..n0).map(|_| 0.1 * r.n()).collect::<Vec<f64>>();
    let (g, _) = genetic(sd * 10 + 2, 120, 120, 48, 52, &|x| Brain::Lin(x), n0, &small, &judge);
    let (more, _) = genetic(sd * 10 + 2, 240, 120, 48, 52, &|x| Brain::Lin(x), n0, &small, &judge);
    let mx = g.iter().fold(0.0f64, |a, b| a.max(b.abs())).max(1.0);
    let mut l: Vec<f64> = g.iter().map(|x| x / mx).collect();
    l.extend((0..H * F).map(|_| 0.1 * r.n()));
    l.extend(vec![0.0; 2 * H]);
    let (c, _) = es(sd * 10 + 4, 120, 60, 48, 52, &|x| Brain::Skip(x), l, &judge);
    let _ = fresh;
    let p = |b: &Brain| -> Vec<f64> { many(&test.chunks(8).map(|c| (b.clone(), c.to_vec())).collect::<Vec<_>>(), false).concat() };
    let (a, b, d) = (p(&Brain::Lin(g)), p(&Brain::Lin(more)), p(&Brain::Skip(c)));
    line(&format!("#{sd} genetic 120"), &a);
    line(
        "  genetic 240 - genetic 120",
        &b.iter().zip(&a).map(|(x, y)| x - y).collect::<Vec<_>>(),
    );
    line(
        "  genetic 120 then network 120 - genetic 240",
        &d.iter().zip(&b).map(|(x, y)| x - y).collect::<Vec<_>>(),
    );
}
fn show(w: &World, b: &Brain) {
    let mut s = begin(w);
    let from = worth(&s);
    let mut o = String::new();
    while s.w < w.start + w.weeks {
        act(w, &mut s, b, None, 1.0);
        if s.w % 26 == 0 {
            o += &format!(
                " [w{} want {:.0} can {:.0} people {:.0} machines {:.0}/{:.0} queue {:.0} rep {:.0} cash {:.0}k]",
                s.w,
                w.plan(s.w) * w.real[s.w],
                (0..K).map(|k| cap(w, &s, k, false)).fold(1e9, f64::min),
                s.people,
                used(&s),
                w.space,
                s.queue,
                s.rep,
                s.cash / 1e3
            );
        }
        let r = w.real[s.w];
        week(w, &mut s, r);
    }
    println!("   {:.1}{o}", score(w, &s, from));
}
fn stuck() {
    let judge = worlds(800_000_000, 160, 156, true);
    let test = worlds(900_000_000, 160, 156, false);
    for sd in 0..5u64 {
        let s = sd * 10 + 1;
        let mut r = Rng::new(s + 77);
        let x0: Vec<f64> = (0..H * F + 2 * H).map(|_| 0.1 * r.n()).collect();
        let (n, _) = es(s + 2, 120, 60, 48, 52, &|x| Brain::Net(x), x0, &judge);
        let b = Brain::Net(n);
        let v: Vec<f64> = test.iter().map(|w| play(w, &b, None)).collect();
        line(&format!("network #{sd}"), &v);
        if sd < 2 {
            show(&test[0], &b);
            show(&test[2], &b);
        }
    }
}
fn main() {
    if std::env::args().nth(1).as_deref() == Some("stuck") {
        stuck();
        return;
    }
    if std::env::args().nth(1).as_deref() == Some("combo") {
        for i in 0..5 {
            combo(i);
        }
        return;
    }
    if std::env::args().nth(1).as_deref() == Some("extra") {
        extra(std::env::args().nth(2).unwrap().parse().unwrap());
        return;
    }
    let a: Vec<String> = std::env::args().collect();
    if a.len() < 2 {
        trace();
        return;
    }
    let seeds: u64 = a[1].parse().unwrap();
    let gens: usize = a[2].parse().unwrap();
    let tests: usize = a[3].parse().unwrap();
    let test = worlds(900_000_000, tests, 156, false);
    let mut table: Vec<(String, Vec<f64>)> = vec![];
    let run =
        |b: &Brain, ahead: bool| -> Vec<f64> { many(&test.chunks(8).map(|c| (b.clone(), c.to_vec())).collect::<Vec<_>>(), ahead).concat() };
    let small = |r: &mut Rng, n: usize| (0..n).map(|_| 0.1 * r.n()).collect::<Vec<f64>>();
    let mut rec = |name: String, b: Brain, look: bool| {
        let t = std::time::Instant::now();
        let v = run(&b, false);
        eprintln!("{name:34} {:7.2}  {:?}", mean(&v), t.elapsed());
        table.push((name.clone(), v));
        if look {
            let t = std::time::Instant::now();
            let v = run(&b, true);
            eprintln!("{:34} {:7.2}  {:?}", format!("{name} + tries"), mean(&v), t.elapsed());
            table.push((format!("{name} + tries"), v));
        }
    };
    for sd in 0..seeds {
        let s = sd * 10 + 1;
        let t = std::time::Instant::now();
        let judge = worlds(800_000_000, 160, 156, true);
        if sd < 2 {
            let (p, _) = genetic(
                s,
                60,
                60,
                32,
                104,
                &|x| Brain::Rule(x.try_into().unwrap()),
                7,
                &|r| {
                    vec![
                        r.r(0.8, 1.2),
                        r.r(0.3, 0.7),
                        r.r(0.8, 1.1),
                        r.r(0.5, 0.9),
                        r.r(0.0, 1.0),
                        r.r(0.0, 0.8),
                        r.r(0.0, 0.3),
                    ]
                },
                &judge,
            );
            rec(format!("rule #{sd}"), Brain::Rule(p.try_into().unwrap()), true);
        }
        for (weeks, games, y) in [(52usize, 48usize, "1y"), (156, 16, "3y")] {
            let mut r = Rng::new(s + 77);
            let n0 = 2 * F;
            let (g, _) = genetic(s + 1, gens, 120, games, weeks, &|x| Brain::Lin(x), n0, &|r| small(r, n0), &judge);
            rec(format!("genetic {y} #{sd}"), Brain::Lin(g), weeks == 52);
            let (n, _) = es(
                s + 2,
                gens,
                60,
                games,
                weeks,
                &|x| Brain::Net(x),
                small(&mut r, H * F + 2 * H),
                &judge,
            );
            rec(format!("network {y} #{sd}"), Brain::Net(n), weeks == 52);
            let mk = |mut l: Vec<f64>, r: &mut Rng| {
                l.extend((0..H * F).map(|_| 0.1 * r.n()));
                l.extend(vec![0.0; 2 * H]);
                l
            };
            let (g2, _) = genetic(
                s + 3,
                gens / 3,
                120,
                games,
                weeks,
                &|x| Brain::Lin(x),
                n0,
                &|r| small(r, n0),
                &judge,
            );
            let mx = g2.iter().fold(0.0f64, |a, b| a.max(b.abs())).max(1.0);
            let (c, _) = es(
                s + 4,
                gens - gens / 3,
                60,
                games,
                weeks,
                &|x| Brain::Skip(x),
                mk(g2.iter().map(|x| x / mx).collect(), &mut r),
                &judge,
            );
            rec(format!("both {y} #{sd}"), Brain::Skip(c), weeks == 52);
        }
        eprintln!("-- seed {sd} took {:?}", t.elapsed());
    }
    println!("name\t{}", (0..tests).map(|i| i.to_string()).collect::<Vec<_>>().join("\t"));
    for (n, v) in table {
        println!("{n}\t{}", v.iter().map(|x| format!("{x:.3}")).collect::<Vec<_>>().join("\t"));
    }
}
