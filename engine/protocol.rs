//! Read raw little-endian PCM and write one JSON event per line.
use crate::Result;
use std::io::{self, Read, Write};
use tinyasr::Event;

// Read a complete frame unless stdin closed, even on fragmented pipe writes.
pub(crate) fn read_pcm(input: &mut impl Read, samples: usize) -> Result<Vec<f32>> {
    let mut bytes = Vec::with_capacity(samples * 4);
    input.take((samples * 4) as u64).read_to_end(&mut bytes)?;
    let (whole, tail) = bytes.as_chunks::<4>();
    if !tail.is_empty() {
        return Err("incomplete PCM sample".into());
    }
    Ok(whole.iter().copied().map(f32::from_le_bytes).collect())
}

fn quote(s: &str) -> String {
    let mut out = String::from("\"");
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\0'..='\x1f' => out.push_str(&format!("\\u{:04x}", c as u32)),
            _ => out.push(c),
        }
    }
    out.push('"');
    out
}

pub(crate) fn emit(out: &mut impl Write, event: Event) -> io::Result<()> {
    let (kind, words) = match event {
        Event::Commit(words) => ("commit", words),
        Event::Replace(words) => ("replace", words),
        Event::Partial { mut open, tail } => {
            open.extend(tail);
            ("partial", open)
        }
        Event::Eou { at, p } => {
            writeln!(
                out,
                r#"{{"type":"eou","source":"model","at":{at:.3},"probability":{p},"ended":{}}}"#,
                p > 0.5
            )?;
            return out.flush();
        }
    };
    write!(out, r#"{{"type":"{kind}","words":["#)?;
    for (i, word) in words.iter().enumerate() {
        if i > 0 {
            write!(out, ",")?;
        }
        write!(
            out,
            r#"{{"text":{},"start":{:.3},"end":{:.3},"join":{}}}"#,
            quote(&word.text),
            word.start,
            word.end,
            word.join
        )?;
    }
    writeln!(out, "]}}")?;
    out.flush()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_one_frame_and_preserves_remainder() {
        let bytes = [1.0_f32, -0.5, 0.25].map(f32::to_le_bytes).concat();
        let mut input = bytes.as_slice();
        assert_eq!(read_pcm(&mut input, 2).unwrap(), [1.0, -0.5]);
        assert_eq!(read_pcm(&mut input, 2).unwrap(), [0.25]);
        assert!(read_pcm(&mut input, 2).unwrap().is_empty());
    }

    #[test]
    fn rejects_truncated_sample() {
        assert!(read_pcm(&mut &[0u8; 7][..], 2).is_err());
    }

    #[test]
    fn escapes_control_characters_without_losing_unicode() {
        assert_eq!(quote("میرزا\n\t\\\""), r#""میرزا\u000a\u0009\\\"""#);
    }
}
