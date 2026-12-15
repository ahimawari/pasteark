//! One allocation per input/output, each released by its caller. Same ABI in WebAssembly.
use std::{ptr, slice};
#[no_mangle]
pub extern "C" fn pa_alloc(n: usize) -> *mut u8 {
    if n > 16_777_216 {
        return ptr::null_mut();
    }
    Box::into_raw(vec![0u8; n].into_boxed_slice()).cast()
}
#[no_mangle]
pub unsafe extern "C" fn pa_free(p: *mut u8, n: usize) {
    if !p.is_null() {
        let mut data = Box::from_raw(ptr::slice_from_raw_parts_mut(p, n));
        for byte in data.iter_mut() {
            ptr::write_volatile(byte, 0)
        }
    }
}
#[no_mangle]
pub unsafe extern "C" fn pa_run(p: *const u8, n: usize) -> *mut u8 {
    if p.is_null() {
        return ptr::null_mut();
    }
    let data = super::request(slice::from_raw_parts(p, n));
    let mut out = Vec::with_capacity(4 + data.len());
    out.extend_from_slice(&(data.len() as u32).to_le_bytes());
    out.extend(data);
    Box::into_raw(out.into_boxed_slice()).cast()
}
