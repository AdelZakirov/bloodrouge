// The same port of `nltk/stem/porter.py` (Copyright (C) 2001-2026 NLTK Project, Apache License 2.0) as
// `core/porter.blood`, function by function, in Rust.

#[derive(Clone, Copy)]
enum When { Always, Positive, AboveOne, Logi, Ion }
use When::*;
type Rule = (&'static str, &'static str, When);

fn is_vowel(c: u8) -> bool { matches!(c, b'a' | b'e' | b'i' | b'o' | b'u') }

fn is_consonant(word: &[u8], i: usize) -> bool {
    if is_vowel(word[i]) { return false }
    if word[i] == b'y' {
        let (mut negate, mut at) = (false, i);
        while at > 0 && word[at] == b'y' { negate = !negate; at -= 1 }
        return !is_vowel(word[at]) != negate
    }
    true
}

fn measure(stem: &[u8]) -> usize {
    let (mut n, mut last) = (0, true);
    for i in 0..stem.len() {
        let flag = if is_vowel(stem[i]) { false } else if stem[i] == b'y' { i == 0 || !last } else { true };
        if flag && !last { n += 1 }
        last = flag;
    }
    n
}

fn contains_vowel(stem: &[u8]) -> bool {
    let mut last = true;
    for i in 0..stem.len() {
        last = if is_vowel(stem[i]) { false } else if stem[i] == b'y' { i == 0 || !last } else { true };
        if !last { return true }
    }
    false
}

fn ends_double_consonant(word: &[u8]) -> bool {
    let n = word.len();
    n >= 2 && word[n - 1] == word[n - 2] && is_consonant(word, n - 1)
}

fn ends_cvc(word: &[u8]) -> bool {
    let n = word.len();
    if n >= 3 && is_consonant(word, n - 3) && !is_consonant(word, n - 2) && is_consonant(word, n - 1) && !matches!(word[n - 1], b'w' | b'x' | b'y') { return true }
    n == 2 && !is_consonant(word, 0) && is_consonant(word, 1)
}

// An owned word can be cut and grown in place in both languages; Blood's `swapped` copies up to 23 bytes without
// taking memory, Rust's `String` keeps its block.
fn swapped(mut word: String, cut: usize, put: &str) -> String {
    word.truncate(word.len() - cut);
    word.push_str(put);
    word
}

fn holds(when: When, word: &str, stem: &[u8]) -> bool {
    match when {
        Always => true,
        Positive => measure(stem) > 0,
        AboveOne => measure(stem) > 1,
        Logi => measure(&word.as_bytes()[..word.len() - 3]) > 0,
        Ion => measure(stem) > 1 && matches!(stem[stem.len() - 1], b's' | b't'),
    }
}

fn apply(word: String, rules: &[Rule]) -> String {
    for &(suffix, put, when) in rules {
        if word.ends_with(suffix) {
            if holds(when, &word, &word.as_bytes()[..word.len() - suffix.len()]) { return swapped(word, suffix.len(), put) }
            return word
        }
    }
    word
}

fn step1a(word: String) -> String {
    if word.len() == 4 && word.ends_with("ies") { return swapped(word, 3, "ie") }
    apply(word, &[("sses", "ss", Always), ("ies", "i", Always), ("ss", "ss", Always), ("s", "", Always)])
}

fn step1b(word: String) -> String {
    let n = word.len();
    if word.ends_with("ied") { return swapped(word, 3, if n == 4 { "ie" } else { "i" }) }
    if word.ends_with("eed") {
        if measure(&word.as_bytes()[..n - 3]) > 0 { return swapped(word, 1, "") }
        return word
    }
    let cut = if word.ends_with("ed") && contains_vowel(&word.as_bytes()[..n - 2]) { 2 } else if word.ends_with("ing") && contains_vowel(&word.as_bytes()[..n - 3]) { 3 } else { 0 };
    if cut == 0 { return word }
    let stem = swapped(word, cut, "");
    if stem.ends_with("at") || stem.ends_with("bl") || stem.ends_with("iz") { return swapped(stem, 0, "e") }
    if ends_double_consonant(stem.as_bytes()) {
        if !matches!(stem.as_bytes()[stem.len() - 1], b'l' | b's' | b'z') { return swapped(stem, 1, "") }
        return stem
    }
    if measure(stem.as_bytes()) == 1 && ends_cvc(stem.as_bytes()) { return swapped(stem, 0, "e") }
    stem
}

fn step1c(word: String) -> String {
    let n = word.len();
    if word.ends_with('y') && n > 2 && is_consonant(&word.as_bytes()[..n - 1], n - 2) { return swapped(word, 1, "i") }
    word
}

fn step2(word: String) -> String {
    if word.ends_with("alli") && measure(&word.as_bytes()[..word.len() - 4]) > 0 { return step2(swapped(word, 4, "al")) }
    apply(word, &[
        ("ational", "ate", Positive), ("tional", "tion", Positive), ("enci", "ence", Positive), ("anci", "ance", Positive),
        ("izer", "ize", Positive), ("bli", "ble", Positive), ("alli", "al", Positive), ("entli", "ent", Positive),
        ("eli", "e", Positive), ("ousli", "ous", Positive), ("ization", "ize", Positive), ("ation", "ate", Positive),
        ("ator", "ate", Positive), ("alism", "al", Positive), ("iveness", "ive", Positive), ("fulness", "ful", Positive),
        ("ousness", "ous", Positive), ("aliti", "al", Positive), ("iviti", "ive", Positive), ("biliti", "ble", Positive),
        ("fulli", "ful", Positive), ("logi", "log", Logi),
    ])
}

fn step3(word: String) -> String {
    apply(word, &[("icate", "ic", Positive), ("ative", "", Positive), ("alize", "al", Positive), ("iciti", "ic", Positive), ("ical", "ic", Positive), ("ful", "", Positive), ("ness", "", Positive)])
}

fn step4(word: String) -> String {
    apply(word, &[
        ("al", "", AboveOne), ("ance", "", AboveOne), ("ence", "", AboveOne), ("er", "", AboveOne), ("ic", "", AboveOne),
        ("able", "", AboveOne), ("ible", "", AboveOne), ("ant", "", AboveOne), ("ement", "", AboveOne), ("ment", "", AboveOne),
        ("ent", "", AboveOne), ("ion", "", Ion), ("ou", "", AboveOne), ("ism", "", AboveOne), ("ate", "", AboveOne),
        ("iti", "", AboveOne), ("ous", "", AboveOne), ("ive", "", AboveOne), ("ize", "", AboveOne),
    ])
}

fn step5a(word: String) -> String {
    if word.ends_with('e') {
        let stem = &word.as_bytes()[..word.len() - 1];
        let m = measure(stem);
        if m > 1 || (m == 1 && !ends_cvc(stem)) { return swapped(word, 1, "") }
    }
    word
}

fn step5b(word: String) -> String {
    if word.ends_with("ll") && measure(&word.as_bytes()[..word.len() - 1]) > 1 { return swapped(word, 1, "") }
    word
}

fn irregular(word: &str) -> Option<&'static str> {
    Some(match word {
        "sky" | "skies" => "sky",
        "dying" => "die",
        "lying" => "lie",
        "tying" => "tie",
        "news" => "news",
        "innings" | "inning" => "inning",
        "outings" | "outing" => "outing",
        "cannings" | "canning" => "canning",
        "howe" => "howe",
        "proceed" => "proceed",
        "exceed" => "exceed",
        "succeed" => "succeed",
        _ => return None,
    })
}

pub fn stem(word: String) -> String {
    if let Some(s) = irregular(&word) { return s.to_owned() }
    if word.len() <= 2 { return word }
    step5b(step5a(step4(step3(step2(step1c(step1b(step1a(word))))))))
}
