//! Mirza engine. stdin: mono 16 kHz f32le. stdout: flushed JSON lines.
mod detection;
mod models;
mod protocol;

use detection::{PauseDetector, detect};
use models::{check, model_file, threads};
use protocol::{emit, read_pcm};
use std::io::{self, Write};
use tinyasr::{DEFAULT_BEAM, Event, Models, Session, Transcription};

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const RATE: usize = tinyasr::SAMPLE_RATE as usize;

fn main() -> Result<()> {
    let mut args = std::env::args().skip(1);
    let requested = args.next().ok_or("expected auto, fa or en")?;
    if requested == "--check" {
        return check(&args.next().ok_or("missing model")?);
    }
    let live = match args.next().as_deref() {
        Some("live") => true,
        Some("file") => false,
        _ => return Err("expected live or file".into()),
    };
    let topic = args.next().unwrap_or_default();
    let path = args.next().unwrap_or_default();
    let context = if path.is_empty() {
        String::new()
    } else {
        std::fs::read_to_string(path)?
    };
    let terms: Vec<_> = args.collect();
    let phrases: Vec<_> = terms.iter().map(String::as_str).collect();
    let vocabulary = terms.join("\n");
    let sources = [
        (topic.as_str(), 2.0),
        (vocabulary.as_str(), 1.8),
        (context.as_str(), 1.0),
    ];
    let bias_text = !topic.trim().is_empty() || !context.trim().is_empty();

    let mut input = io::stdin().lock();
    let mut out = io::stdout().lock();
    let mut prefix = Vec::new();
    let (lang, confidence) = if requested == "auto" {
        detect(&mut input, &mut prefix)?
    } else {
        (requested, None)
    };
    if lang != "fa" && lang != "en" {
        return Err("expected auto, fa or en".into());
    }
    let score = confidence.map_or("null".to_owned(), |p| p.to_string());
    writeln!(
        out,
        r#"{{"type":"language","language":"{lang}","confidence":{score}}}"#
    )?;
    out.flush()?;
    let mut models = Models::load_file(model_file(&lang), model_file("vad"))?;
    models.set_threads(threads());
    if std::env::var("MIRZA_PARAGRAPHS").as_deref() != Ok("0") {
        models.set_para_file(Some(&model_file("par")))?;
    }

    if live {
        let mut session = Session::new(&models, &lang, Default::default())?;
        if bias_text {
            session.set_context(&sources, 0.0);
        } else {
            session.set_context_phrases(&phrases, 0.0);
        }
        let mut pauses = if lang == "fa" {
            Some(PauseDetector::new()?)
        } else {
            None
        };
        let frame = RATE / 25;
        let mut push = |chunk: &[f32]| -> Result<()> {
            if let Some(detector) = &mut pauses {
                detector.push(chunk, &mut out)?;
            }
            for event in session.push(chunk) {
                emit(&mut out, event)?;
            }
            Ok(())
        };
        for chunk in prefix.chunks(frame) {
            push(chunk)?;
        }
        loop {
            let chunk = read_pcm(&mut input, frame)?;
            if chunk.is_empty() {
                break;
            }
            push(&chunk)?;
        }
        for event in session.finish() {
            emit(&mut out, event)?;
        }
    } else {
        let mut transcript = Transcription::new(&models, &lang, DEFAULT_BEAM)?;
        if bias_text {
            transcript.set_context(&sources, 0.0);
        } else {
            transcript.set_context_phrases(&phrases, 0.0);
        }
        transcript.push(&prefix);
        loop {
            let chunk = read_pcm(&mut input, RATE)?;
            if chunk.is_empty() {
                transcript.finish();
            } else {
                transcript.push(&chunk);
            }
            for words in transcript.by_ref() {
                emit(&mut out, Event::Commit(words))?;
            }
            if chunk.is_empty() {
                break;
            }
        }
    }
    Ok(())
}
