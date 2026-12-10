/// Buggy: `off + len` can wrap, and the slice then panics (or, in release builds, wraps past the check).
pub fn read_record_buggy(buf: &[u8], off: usize, len: usize) -> Option<&[u8]> {
    if off + len <= buf.len() {
        Some(&buf[off..off + len])
    } else {
        None
    }
}

/// Fixed: checked addition, so the bounds check cannot be bypassed.
pub fn read_record_fixed(buf: &[u8], off: usize, len: usize) -> Option<&[u8]> {
    off.checked_add(len)
        .filter(|&end| end <= buf.len())
        .map(|end| &buf[off..end])
}

#[cfg(kani)]
mod proofs {
    use super::*;

    #[kani::proof]
    fn buggy_never_panics() {
        let buf: [u8; 8] = kani::any();
        let off: usize = kani::any();
        let len: usize = kani::any();
        let _ = read_record_buggy(&buf, off, len);
    }

    #[kani::proof]
    fn fixed_never_panics() {
        let buf: [u8; 8] = kani::any();
        let off: usize = kani::any();
        let len: usize = kani::any();
        let out = read_record_fixed(&buf, off, len);
        if let Some(s) = out {
            assert!(s.len() == len);
        }
    }
}
