//! Choose a recognizer from the speech prefix and track Persian pauses.
use crate::{
    RATE, Result,
    models::{model_file, threads},
    protocol::read_pcm,
};
use std::io::{self, Read, Write};
use tinyasr::{Vad, VadState, lid};

// Probe speech, not the time since record was pressed. Replay the entire prefix
// into recognition so that the first word and the original timestamps survive.
pub(crate) fn detect(
    input: &mut impl Read,
    prefix: &mut Vec<f32>,
) -> Result<(String, Option<f32>)> {
    let mut model = lid::Model::from_bytes(&std::fs::read(model_file("lid"))?)?;
    model.set_vad(&std::fs::read(model_file("vad"))?)?;
    model.set_threads(threads());
    let step = RATE * 4 / 5;
    // A finite probe also bounds memory for files with very long introductions.
    while prefix.len() < 60 * RATE {
        let block = read_pcm(input, step)?;
        let eof = block.len() < step;
        prefix.extend(block);
        let start = prefix.len().saturating_sub(4 * RATE);
        let ranges = model.speech_ranges(&prefix[start..]).unwrap();
        let voiced: usize = ranges.iter().map(|(a, b)| b - a).sum();
        let paused = ranges
            .last()
            .is_some_and(|&(_, end)| start + end < prefix.len());
        if eof || voiced >= RATE * 3 / 2 || (paused && voiced >= RATE * 3 / 5) {
            break;
        }
    }
    Ok(match model.detect(prefix, &["fa", "en"]) {
        Some((lang, p)) => (lang, Some(p)),
        None => ("fa".into(), None),
    })
}

// fa.tzf at the pinned revision has no end-of-turn head. Mirror its Silero
// hysteresis and 1.6 s timeout, reporting pauses without inventing a score.
pub(crate) struct PauseDetector {
    vad: Vad,
    state: VadState,
    pending: Vec<f32>,
    samples: usize,
    quiet: usize,
    voiced: bool,
    speaking: bool,
}

impl PauseDetector {
    pub(crate) fn new() -> Result<Self> {
        Ok(Self {
            vad: Vad::from_onnx(&std::fs::read(model_file("vad"))?)?,
            state: VadState::new(),
            pending: Vec::new(),
            samples: 0,
            quiet: 0,
            voiced: false,
            speaking: false,
        })
    }

    pub(crate) fn push(&mut self, pcm: &[f32], out: &mut impl Write) -> io::Result<()> {
        const BLOCK: usize = 512; // 32 ms
        self.pending.extend_from_slice(pcm);
        let (blocks, tail) = self.pending.as_chunks::<BLOCK>();
        for block in blocks {
            self.samples += BLOCK;
            let p = self.vad.chunk(&mut self.state, block);
            self.voiced = p > 0.5 || (self.voiced && p > 0.35);
            if self.voiced {
                self.speaking = true;
                self.quiet = 0;
            } else if self.speaking {
                self.quiet += 1;
                if self.quiet == 15 || self.quiet == 50 {
                    let ended = self.quiet == 50;
                    let at = self.samples as f64 / RATE as f64;
                    writeln!(
                        out,
                        r#"{{"type":"eou","source":"vad","at":{at:.3},"probability":null,"ended":{ended}}}"#
                    )?;
                    out.flush()?;
                    self.speaking = !ended;
                }
            }
        }
        self.pending.drain(..self.pending.len() - tail.len());
        Ok(())
    }
}
