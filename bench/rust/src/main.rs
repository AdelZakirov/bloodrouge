//! `rivals ENGINE SET.pairs [--types ..] [--stem] [--rounds 7] [--out SCORES.bin]`, the counterpart of
//! `bench/native.blood`. ENGINE: `rougers`, the crate as it is; `direct`, our direct port in Rust.
mod direct;
mod porter;
use std::{hint::black_box, time::Instant};

#[cfg(feature = "mimalloc")]
#[global_allocator]
static ALLOC: mimalloc::MiMalloc = mimalloc::MiMalloc;

fn option(a: &[String], name: &str) -> Option<String> { a.iter().position(|x| x == name).map(|i| a[i + 1].clone()) }

fn measure<R>(a: &[String], texts: &[&str], score: impl Fn(&str, &str) -> R, bits: impl Fn(&R) -> Vec<f64>) {
    let rounds: usize = option(a, "--rounds").map_or(7, |x| x.parse().unwrap());
    let pairs = texts.len() / 2;
    let pass = || {
        let t0 = Instant::now();
        for p in texts.chunks(2) { black_box(&score(p[0], p[1])); }
        t0.elapsed().as_nanos() as usize
    };
    let warm = Instant::now();
    let mut one = pass();
    while warm.elapsed().as_millis() < 500 { one = pass() }
    let passes = 50_000_000 / one + 1;
    let mut totals: Vec<usize> = (0..rounds).map(|_| (0..passes).map(|_| pass()).sum::<usize>() / passes).collect();
    totals.sort();
    if let Some(path) = option(a, "--out") {
        let all: Vec<u8> = texts.chunks(2).flat_map(|p| bits(&score(p[0], p[1]))).flat_map(f64::to_le_bytes).collect();
        std::fs::write(path, all).unwrap()
    }
    println!("{{\"engine\":\"{}\",\"pairs\":{pairs},\"ns_per_pair\":{},\"best_ns_per_pair\":{}}}", a[0], totals[rounds / 2] / pairs, totals[0] / pairs)
}

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let blob = std::fs::read(&a[1]).unwrap();
    let (mut texts, mut at) = (vec![], 0);
    while at < blob.len() {
        let n = u32::from_le_bytes(blob[at..at + 4].try_into().unwrap()) as usize;
        texts.push(std::str::from_utf8(&blob[at + 4..at + 4 + n]).unwrap());
        at += 4 + n
    }
    let types = option(&a, "--types").unwrap_or("rouge1,rouge2,rougeL,rougeLsum".into());
    let stem = a.iter().any(|x| x == "--stem");
    if a[0] == "rougers" {
        let scorer = rougers::RougeScorer::new(types.split(','), stem).unwrap();
        measure(&a, &texts, |t, p| scorer.score(t, p), |s| s.iter().flat_map(|(_, s)| [s.precision, s.recall, s.fmeasure]).collect())
    } else {
        let kinds: Vec<direct::Kind> = types.split(',').map(|k| match k {
            "rougeL" => direct::Kind::L,
            "rougeLsum" => direct::Kind::Lsum,
            _ => direct::Kind::N(k[5..].parse().unwrap()),
        }).collect();
        measure(&a, &texts, |t, p| direct::score(&kinds, stem, t.as_bytes(), p.as_bytes()), |s| s.concat())
    }
}
