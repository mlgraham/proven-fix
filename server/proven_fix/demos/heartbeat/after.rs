/// Echo a heartbeat request: [type: u8][payload_len: u16 big-endian][payload].
/// Copies the payload into `reply` and returns how many bytes were echoed.
pub fn heartbeat_reply(request: &[u8], reply: &mut [u8; 16]) -> usize {
    if request.len() < 3 {
        return 0;
    }
    let claimed = u16::from_be_bytes([request[1], request[2]]) as usize;
    if claimed > request.len() - 3 {
        return 0; // RFC 6520: silently discard a message whose length lies
    }
    let count = claimed.min(reply.len());
    unsafe {
        core::ptr::copy_nonoverlapping(request.as_ptr().add(3), reply.as_mut_ptr(), count);
    }
    count
}
