pub fn read_record(buf: &[u8], offset: usize, len: usize) -> Option<&[u8]> {
    offset
        .checked_add(len)
        .filter(|&end| end <= buf.len())
        .map(|end| &buf[offset..end])
}
