use std::{fs, hint::black_box, time::Instant};

#[path = "../../../core/src/inflate.rs"]
mod inflate;
#[allow(dead_code)]
#[path = "../../../core/src/mem.rs"]
mod mem;

fn main() {
    let src = fs::read("classes.deflate").unwrap();
    let expected = fs::read("classes.dex").unwrap();
    for i in 0..11 {
        let start = Instant::now();
        let data = inflate::whole(black_box(&src), expected.len()).unwrap();
        let ns = start.elapsed().as_nanos();
        assert!(data == expected);
        if i > 0 {
            println!("{ns}");
        }
    }
}
