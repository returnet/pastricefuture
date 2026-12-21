// 0..N is the active window. Gaps are represented by NaN.
static mut VALUES: [f64; 32768] = [0.0; 32768];

#[no_mangle]
pub extern "C" fn buffer() -> *mut f64 {
    std::ptr::addr_of_mut!(VALUES).cast()
}

fn metric(data: &[f64], kind: u32) -> f64 {
    if data.is_empty() || data.iter().any(|x| !x.is_finite()) { return f64::NAN; }
    match kind {
        0 => data.iter().sum::<f64>() / data.len() as f64,
        1 => data.iter().copied().fold(f64::INFINITY, f64::min),
        2 => data.iter().copied().fold(f64::NEG_INFINITY, f64::max),
        3 if data[0] != 0.0 => (data[data.len()-1]/data[0] - 1.0)*100.0,
        4 => data.iter().sum(),
        _ => f64::NAN
    }
}

#[no_mangle]
pub extern "C" fn calc(start: u32, end: u32, kind: u32) -> f64 {
    if start >= end || end > 32768 {return f64::NAN}
    // Single-threaded instance, input is copied from the browser before each call.
    unsafe { metric(std::slice::from_raw_parts(buffer().add(start as usize), (end-start) as usize),kind) }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn prices(){
        let x=[150.0,100.0,300.0];
        assert_eq!(metric(&x,1),100.0);
        assert_eq!(metric(&x,2),300.0);
        assert_eq!(metric(&x,3),100.0);
        assert_eq!(metric(&x,4),550.0);
        assert_eq!(metric(&[1.,2.,3.],0),2.);
    }
    #[test] fn invalid(){
        assert!(metric(&[1.,f64::NAN],0).is_nan());
        assert!(metric(&[0.,2.],3).is_nan());
        assert!(calc(8,9_999_999,1).is_nan());
        assert!(calc(3,1,0).is_nan());
    }
}
