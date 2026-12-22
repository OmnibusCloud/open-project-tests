//! A project whose tests touch known things: tests/check_rust_run.py knows which.

/// ```
/// assert_eq!(rust_sample::plain(1), 2);
/// ```
pub fn plain(value: i32) -> i32 {
    value + 1
}

pub fn pick(value: i32) -> &'static str {
    if value > 1 { "many" } else { "one" }
}

pub fn kind<T: PartialOrd + Default>(value: T) -> bool {
    value > T::default() && value != T::default()
}

pub fn closure(values: &[i32]) -> i32 {
    values.iter().map(|v| if *v > 1 { *v } else { 1 }).sum()
}

pub struct Holder(pub i32);

impl Holder {
    pub fn twice(&self) -> i32 {
        match self.0 { 0 => 0, n => n * 2 }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn helper(value: i32) -> i32 {
        if value > 0 { value } else { 0 }
    }

    #[test]
    fn nothing() { assert_eq!(pick(helper(2)), "many"); }

    #[test]
    fn no_branch() { assert_eq!(plain(1), 2); }

    #[test]
    fn generic() { assert!(kind(2u8)); assert!(kind(2.0f64)); }

    #[test]
    fn in_a_closure() { assert_eq!(closure(&[1, 2]), 3); }

    #[test]
    fn a_method() { assert_eq!(Holder(2).twice(), 4); }

    #[test]
    fn chance() { let mut m = std::collections::HashMap::new(); m.insert(1, 2); assert_eq!(m[&1], 2); }

    #[test]
    #[should_panic]
    fn panics() { panic!("as it should"); }

    #[test]
    fn fails() { assert!(std::env::var("NEVER_SET").is_ok()); }

    #[test]
    #[ignore]
    fn left_out() {}
}
