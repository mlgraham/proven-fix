#[cfg(kani)]
#[kani::proof]
fn reply_never_reads_past_the_request() {
    let claimed: u16 = kani::any();
    let payload_len: usize = kani::any();
    kani::assume(payload_len <= 4);
    let [hi, lo] = claimed.to_be_bytes();
    let packet = [1_u8, hi, lo, 0xAA, 0xBB, 0xCC, 0xDD];
    let request = &packet[..3 + payload_len];
    let mut reply = [0_u8; 16];
    let echoed = heartbeat_reply(request, &mut reply);
    assert!(echoed <= payload_len, "echoed more bytes than the client sent");
}
