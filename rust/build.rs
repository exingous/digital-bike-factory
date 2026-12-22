//! Cargo runs this small program before it compiles our code.

fn main() {
    // Cargo skips compiling when no file has a newer date than the last build. A file put
    // back from a backup has an older date, so cargo would keep the previous version of the
    // code. Watching a file that never exists makes it compile our own code every time.
    println!("cargo::rerun-if-changed=no-such-file");
}
