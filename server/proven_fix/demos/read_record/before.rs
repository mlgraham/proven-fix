pub fn read_record(buf: &[u8], offset: usize, len: usize) -> Option<&[u8]> {
    if offset + len <= buf.len() {
        Some(&buf[offset..offset + len])
    } else {
        None
    }
}
