//! Resolve the configured model set and validate replacements.
use crate::Result;
use std::path::PathBuf;
use tinyasr::{Models, Session, Vad, lid};

pub(crate) fn model_file(key: &str) -> PathBuf {
    let file = match key {
        "fa" => "fa.tzf",
        "en" => "en-ru-uk.tzf",
        "vad" => "silero_vad.onnx",
        "lid" => "tinylid.bin",
        "par" => "tinypar.tpar",
        _ => unreachable!(),
    };
    std::env::var_os(format!("MIRZA_MODEL_{}", key.to_ascii_uppercase()))
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("models").join(file))
}

pub(crate) fn threads() -> usize {
    std::env::var("MIRZA_THREADS")
        .ok()
        .and_then(|s| s.parse().ok())
        .unwrap_or(4)
        .clamp(1, 8)
}

pub(crate) fn check(key: &str) -> Result<()> {
    match key {
        "lid" => {
            let detector = lid::Model::from_bytes(&std::fs::read(model_file("lid"))?)?;
            for lang in ["fa", "en"] {
                if !detector.languages().iter().any(|code| code == lang) {
                    return Err(format!("TinyLID does not support {lang}").into());
                }
            }
        }
        "vad" => {
            Vad::from_onnx(&std::fs::read(model_file("vad"))?)?;
        }
        "par" => {
            let mut models = Models::load_file(model_file("fa"), model_file("vad"))?;
            let bytes = std::fs::read(model_file("par"))?;
            if bytes.is_empty() {
                return Err("empty paragraph model".into());
            }
            models.set_para(Some(&bytes))?;
        }
        "en" | "fa" => {
            let models = Models::load_file(model_file(key), model_file("vad"))?;
            Session::new(&models, key, Default::default())?;
        }
        _ => return Err("unknown model".into()),
    }
    Ok(())
}
