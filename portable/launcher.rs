//! Static x86-64 launcher. Unpack once per build, then exec the private runtime.
use std::env;
use std::fs::{self, DirBuilder, File, OpenOptions};
use std::io::{self, Read, Seek, SeekFrom, Write};
use std::os::unix::{
    fs::{DirBuilderExt, OpenOptionsExt},
    process::CommandExt,
};
use std::path::{Component, Path, PathBuf};
use std::process::Command;

#[link(name = "zstd", kind = "static")]
unsafe extern "C" {
    fn ZSTD_decompress(out: *mut u8, cap: usize, input: *const u8, len: usize) -> usize;
}

fn invalid() -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, "damaged Mirza bundle")
}

fn number(file: &mut File) -> io::Result<usize> {
    let mut bytes = [0; 4];
    file.read_exact(&mut bytes)?;
    Ok(u32::from_le_bytes(bytes) as usize)
}

// Each frame contains one regular file, never a symlink or a device.
fn extract(file: &mut File, dir: &Path, dest: &Path) -> io::Result<()> {
    loop {
        let length = number(file)?;
        if length == 0 {
            break;
        }
        let size = number(file)?;
        let packed = number(file)?;
        let mode = number(file)?;
        if length > 4096 || size > 128 << 20 || packed > 128 << 20 || !matches!(mode, 0o600 | 0o700)
        {
            return Err(invalid());
        }
        let mut name = vec![0; length];
        file.read_exact(&mut name)?;
        let path = PathBuf::from(String::from_utf8(name).map_err(|_| invalid())?);
        if !path.components().all(|c| matches!(c, Component::Normal(_))) {
            return Err(invalid());
        }
        let mut frame = vec![0; packed];
        file.read_exact(&mut frame)?;
        let mut data = vec![0; size];
        // The buffers are separate and the lengths passed are their exact capacities.
        if unsafe { ZSTD_decompress(data.as_mut_ptr(), size, frame.as_ptr(), packed) } != size {
            return Err(invalid());
        }
        let path = dir.join(path);
        fs::create_dir_all(path.parent().ok_or_else(invalid)?)?;
        OpenOptions::new()
            .create_new(true)
            .write(true)
            .mode(mode as u32)
            .open(path)?
            .write_all(&data)?;
    }
    let template = fs::read_to_string(dir.join("loaders.in"))?;
    let escaped = dest
        .to_string_lossy()
        .replace('\\', "\\\\")
        .replace('"', "\\\"");
    fs::write(
        dir.join("loaders.cache"),
        template.replace("@RUNTIME@", &escaped),
    )?;
    Ok(())
}

fn run() -> io::Result<()> {
    let exe = env::current_exe()?;
    let mut file = File::open("/proc/self/exe")?;
    file.seek(SeekFrom::End(-20))?;
    let offset = number(&mut file)?;
    let mut id = [0; 16];
    file.read_exact(&mut id)?;
    let id = u128::from_le_bytes(id);
    let cache = env::var_os("XDG_CACHE_HOME")
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .or_else(|| env::var_os("HOME").map(|v| PathBuf::from(v).join(".cache")))
        .ok_or_else(|| io::Error::other("HOME not set"))?
        .join("mirza/runtime");
    let root = cache.join(format!("{id:032x}"));
    if !root.is_dir() {
        DirBuilder::new()
            .recursive(true)
            .mode(0o700)
            .create(&cache)?;
        let temp = cache.join(format!(".{id:032x}-{}", std::process::id()));
        DirBuilder::new().mode(0o700).create(&temp)?;
        file.seek(SeekFrom::Start(offset as u64))?;
        let result = extract(&mut file, &temp, &root).and_then(|_| fs::rename(&temp, &root));
        if result.is_err() {
            let _ = fs::remove_dir_all(&temp);
            if !root.is_dir() {
                result?;
            }
        }
    }
    let mut cmd = Command::new(root.join("lib/ld-linux-x86-64.so.2"));
    cmd.arg("--library-path")
        .arg(root.join("lib"))
        .arg(root.join("tools/python3.11"))
        .args(["-s", "-B"])
        .arg(root.join("start.py"))
        .env_remove("LD_LIBRARY_PATH")
        .env_remove("LD_PRELOAD")
        .env("PYTHONHOME", &root)
        .env("PYTHONPATH", root.join("packages"))
        .env("MIRZA_EXECUTABLE", &exe)
        .env("MIRZA_RUNTIME", &root)
        .args(env::args_os().skip(1));
    Err(cmd.exec())
}

fn main() {
    if let Err(error) = run() {
        eprintln!("Mirza: {error}");
        std::process::exit(1);
    }
}
