/// Parse a frame: [total_len: u16 big-endian, includes the 4-byte header][flags: u16][body].
pub fn frame_body(frame: &[u8]) -> Option<&[u8]> {
    if frame.len() < 4 {
        return None;
    }
    let total = u16::from_be_bytes([frame[0], frame[1]]) as usize;
    if total > frame.len() {
        return None;
    }
    let body_len = total.checked_sub(4)?;
    Some(&frame[4..4 + body_len])
}
