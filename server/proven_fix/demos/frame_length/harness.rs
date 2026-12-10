#[cfg(kani)]
#[kani::proof]
fn frame_parser_never_panics() {
    let declared: u16 = kani::any();
    let received: usize = kani::any();
    kani::assume(received >= 4 && received <= 8);
    let [hi, lo] = declared.to_be_bytes();
    let bytes = [hi, lo, 0, 0, 0xAA, 0xBB, 0xCC, 0xDD];
    if let Some(body) = frame_body(&bytes[..received]) {
        assert!(4 + body.len() == declared as usize);
    }
}
