// The same direct port of rouge-score 0.1.2 (Copyright 2022 The rouge_score Authors, Apache License 2.0) as
// `core/direct.blood`, function by function, in Rust: what the language alone makes.
use crate::porter;
#[cfg(feature = "fx")]
use rustc_hash::{FxHashMap as HashMap, FxHashSet as HashSet};
#[cfg(not(feature = "fx"))]
use std::collections::{HashMap, HashSet};

#[derive(Clone, Copy)]
pub enum Kind { N(usize), L, Lsum }

pub type Score = [f64; 3];

fn of(hits: u64, target: u64, prediction: u64) -> Score {
    let (p, r) = (hits as f64 / prediction as f64, hits as f64 / target as f64);
    [p, r, if p + r > 0.0 { 2.0 * p * r / (p + r) } else { 0.0 }]
}

fn lower(text: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(text.len());
    let mut i = 0;
    while i < text.len() {
        let c = text[i];
        if c.is_ascii_uppercase() {
            out.push(c + 32)
        } else if c == 0xe2 && i + 2 < text.len() && text[i + 1] == 0x84 && text[i + 2] == 0xaa {
            out.push(b'k');
            i += 2
        } else if c == 0xc4 && i + 1 < text.len() && text[i + 1] == 0xb0 {
            out.push(b'i');
            out.push(0xcc);
            i += 1
        } else {
            out.push(c)
        }
        i += 1
    }
    out
}

fn spaced(text: &[u8]) -> String {
    let mut out = Vec::with_capacity(text.len());
    let mut gap = false;
    for &c in text {
        if matches!(c, b'a'..=b'z' | b'0'..=b'9') {
            out.push(c);
            gap = false
        } else if !gap {
            out.push(b' ');
            gap = true
        }
    }
    String::from_utf8(out).unwrap()
}

pub fn tokenize(text: &[u8], stemmer: bool) -> Vec<String> {
    let mut tokens: Vec<String> = spaced(&lower(text)).split(' ').map(str::to_owned).collect();
    if stemmer { tokens = tokens.into_iter().map(|t| if t.len() > 3 { porter::stem(t) } else { t }).collect() }
    tokens.retain(|t| !t.is_empty());
    tokens
}

fn sentences(text: &[u8]) -> Vec<&[u8]> { text.split(|&c| c == b'\n').filter(|s| !s.is_empty()).collect() }

fn create_ngrams(tokens: &[String], n: usize) -> HashMap<Vec<String>, u64> {
    let mut m: HashMap<Vec<String>, u64> = HashMap::default();
    for gram in tokens.windows(n) {
        if let Some(c) = m.get_mut(gram) { *c += 1 } else { m.insert(gram.to_vec(), 1); }
    }
    m
}

fn score_ngrams(target: &HashMap<Vec<String>, u64>, prediction: &HashMap<Vec<String>, u64>) -> Score {
    let hits = target.iter().map(|(g, n)| prediction.get(g).map_or(0, |p| *p.min(n))).sum();
    of(hits, target.values().sum::<u64>().max(1), prediction.values().sum::<u64>().max(1))
}

fn lcs_table(a: &[String], b: &[String]) -> Vec<u64> {
    let width = b.len() + 1;
    let mut t = vec![0; (a.len() + 1) * width];
    for (i, w) in a.iter().enumerate() {
        let (done, rest) = t.split_at_mut((i + 1) * width);
        let above = &done[i * width + 1..][..b.len()];
        let here = &mut rest[1..width];
        let (mut corner, mut left) = (0, 0);
        for j in 0..b.len() {
            left = if *w == b[j] { corner + 1 } else { above[j].max(left) };
            corner = above[j];
            here[j] = left
        }
    }
    t
}

fn score_lcs(target: &[String], prediction: &[String]) -> Score {
    if target.is_empty() || prediction.is_empty() { return [0.0; 3] }
    let t = lcs_table(target, prediction);
    of(t[t.len() - 1], target.len() as u64, prediction.len() as u64)
}

fn lcs_ind(a: &[String], b: &[String]) -> Vec<usize> {
    let t = lcs_table(a, b);
    let width = b.len() + 1;
    let mut row = a.len() * width;
    let (mut i, mut j, mut out) = (a.len(), b.len(), vec![]);
    while i > 0 && j > 0 {
        if a[i - 1] == b[j - 1] {
            out.push(i - 1);
            i -= 1;
            j -= 1;
            row -= width
        } else if t[row + j - 1] > t[row - width + j] {
            j -= 1
        } else {
            i -= 1;
            row -= width
        }
    }
    out.reverse();
    out
}

fn union_lcs(r: &[String], sentences: &[Vec<String>]) -> Vec<usize> {
    let mut all: HashSet<usize> = HashSet::with_capacity_and_hasher(r.len(), Default::default());
    for c in sentences { all.extend(lcs_ind(r, c)) }
    let mut out: Vec<usize> = all.into_iter().collect();
    out.sort();
    out
}

fn counts(sentences: &[Vec<String>], words: usize) -> HashMap<String, u64> {
    let mut m: HashMap<String, u64> = HashMap::with_capacity_and_hasher(words, Default::default());
    for t in sentences.iter().flatten() {
        if let Some(c) = m.get_mut(t) { *c += 1 } else { m.insert(t.clone(), 1); }
    }
    m
}

fn summary_level_lcs(target: &[Vec<String>], prediction: &[Vec<String>]) -> Score {
    let (m, n) = (target.iter().map(Vec::len).sum::<usize>(), prediction.iter().map(Vec::len).sum::<usize>());
    if m == 0 || n == 0 { return [0.0; 3] }
    let (mut left_target, mut left_prediction) = (counts(target, m), counts(prediction, n));
    let mut hits = 0;
    for r in target {
        for i in union_lcs(r, prediction) {
            if let (Some(p), Some(t)) = (left_prediction.get_mut(&r[i]), left_target.get_mut(&r[i])) {
                if *p > 0 && *t > 0 {
                    hits += 1;
                    *p -= 1;
                    *t -= 1
                }
            }
        }
    }
    of(hits, m as u64, n as u64)
}

pub fn score(kinds: &[Kind], stemmer: bool, target: &[u8], prediction: &[u8]) -> Vec<Score> {
    let only_lsum = matches!(kinds, [Kind::Lsum]);
    let (t, p) = if only_lsum { (vec![], vec![]) } else { (tokenize(target, stemmer), tokenize(prediction, stemmer)) };
    kinds.iter().map(|k| match *k {
        Kind::L => score_lcs(&t, &p),
        Kind::Lsum => {
            let split = |x| sentences(x).into_iter().map(|s| tokenize(s, stemmer)).collect::<Vec<_>>();
            summary_level_lcs(&split(target), &split(prediction))
        }
        Kind::N(n) => score_ngrams(&create_ngrams(&t, n), &create_ngrams(&p, n)),
    }).collect()
}
