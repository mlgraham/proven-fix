#[cfg(kani)]
#[kani::proof]
fn record_range_is_in_bounds() {
    let offset: usize = kani::any();
    let len: usize = kani::any();
    let buf = [0_u8; 8];
    if let Some(record) = read_record(&buf, offset, len) {
        assert!(offset.checked_add(len).is_some_and(|end| end <= buf.len()));
        assert!(record.len() == len);
    }
}
