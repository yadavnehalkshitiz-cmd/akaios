use std::path::Path;

use burn::backend;
use burn::prelude::*;
use burn::tensor::DType;
use burn::tensor::{PrintOptions, set_print_options};
use burn_store::ModuleSnapshot;
use clap::Parser;
use hound::{SampleFormat, WavReader};
use voxcpm_rs::audiovae::{AudioVae, AudioVaeConfig};
use voxcpm_rs::voxcpm::{VoxCPM, VoxCPMConfig};

// type B = burn::backend::Wgpu<f32, i32>;
// type Device = burn::backend::wgpu::WgpuDevice;

#[derive(Parser, Debug)]
#[command(version, about, long_about = None)]
enum Args {
    /*
    Convert {
        #[arg(long)]
        input_path: String,
        #[arg(long)]
        output_path: String,
    },
    */
    Run {
        #[arg(long)]
        model_path: String,
        #[arg(long)]
        target_text: Option<String>,
        #[arg(long)]
        prompt_text: Option<String>,
        #[arg(long)]
        prompt_wav_path: Option<String>,
        #[arg(long)]
        min_len: Option<usize>,
        #[arg(long)]
        max_len: Option<usize>,
        #[arg(long)]
        inference_timesteps: Option<usize>,
        #[arg(long)]
        cfg_value: Option<f32>,
        #[arg(long)]
        retry_badcase: Option<bool>,
        #[arg(long)]
        retry_badcase_max_times: Option<usize>,
        #[arg(long)]
        retry_badcase_ratio_threshold: Option<f32>,
        output_path: Option<String>,
        #[arg(long, default_value_t = false)]
        interactive: bool,
        #[arg(long, default_value_t = false)]
        cpu: bool,
    },
}

fn run<B: Backend>(args: Args, device: B::Device) {
    let (
        target_text,
        prompt_text,
        prompt_wav_path,
        model_path,
        min_len,
        max_len,
        inference_timesteps,
        cfg_value,
        retry_badcase,
        retry_badcase_max_times,
        retry_badcase_ratio_threshold,
        output_path,
        interactive,
        _cpu,
    ) = match args {
        // Args::Convert { .. } => panic!("shouldn't be here!"),
        Args::Run {
            target_text,
            prompt_text,
            prompt_wav_path,
            model_path,
            min_len,
            max_len,
            inference_timesteps,
            cfg_value,
            retry_badcase,
            retry_badcase_max_times,
            retry_badcase_ratio_threshold,
            output_path,
            interactive,
            cpu,
        } => (
            target_text,
            prompt_text,
            prompt_wav_path,
            model_path,
            min_len,
            max_len,
            inference_timesteps,
            cfg_value,
            retry_badcase,
            retry_badcase_max_times,
            retry_badcase_ratio_threshold,
            output_path,
            interactive,
            cpu,
        ),
    };

    // let device: Device = Default::default();

    let model_path = Path::new(&model_path);

    let mut tts: VoxCPM<B> = VoxCPMConfig::load(model_path.join("config.json"))
        .unwrap()
        .init(&device);

    let mut store = burn_store::SafetensorsStore::from_file(model_path.join("voxcpm.safetensors"))
        .skip_enum_variants(true);
    tts.load_from(&mut store)
        .expect("couldn't load tts model from safetensors");
    eprintln!("[VoxCPM] TTS Model Loaded");


    let mut audio_vae: AudioVae<B> = AudioVaeConfig::new().init(&device);
    let mut store = burn_store::SafetensorsStore::from_file(model_path.join("audiovae.safetensors"))
        .skip_enum_variants(true);
    audio_vae
        .load_from(&mut store)
        .expect("couldn't load audio_vae model from safetensors");
    eprintln!("[VoxCPM] AudioVAE Loaded");


    let prompt = match (prompt_text, prompt_wav_path) {
        (Some(prompt_text), Some(prompt_wav_path)) => Some((
            prompt_text,
            Tensor::<B, 1>::from_floats(&read_wav(&prompt_wav_path)[..], &device).unsqueeze(),
        )),
        (None, None) => None,
        _ => panic!("provide none or both prompt text and prompt audio"),
    };

    if interactive {
        use std::io::{self, BufRead, Write};
        
        eprintln!("[VoxCPM Daemon] Engine loaded and listening");
        io::stdout().flush().unwrap();
        
        let stdin = io::stdin();
        let mut iterator = stdin.lock().lines();

        while let Some(Ok(line)) = iterator.next() {
            let line = line.trim();
            if line.is_empty() {
                continue;
            }
            if line == "EXIT" {
                break;
            }
            
            let parts: Vec<&str> = line.splitn(2, '|').collect();
            if parts.len() != 2 {
                eprintln!("[VoxCPM] ERROR: Invalid format. Expected <output_path_or_STREAM>|<text_to_speak>");
                continue;
            }
            
            let out_dest = parts[0];
            let text_to_speak = parts[1];
            
            // Ensure hardware sync before compute
            let _ = B::sync(&device);
            
            let wav_tensor = tts.generate(
                text_to_speak,
                prompt.clone(),
                &model_path.join("tokenizer.json"),
                min_len,
                max_len,
                inference_timesteps,
                cfg_value,
                retry_badcase.unwrap_or(false),
                retry_badcase_max_times.unwrap_or(3),
                retry_badcase_ratio_threshold.unwrap_or(6.0),
                &audio_vae,
                &device,
                &device,
            );

            let mut wav_data: Vec<f32> = wav_tensor.cast(DType::F32).to_data().to_vec().unwrap();
            
            // Force WGPU synchronization to flush pending fusion kernels and release VRAM
            let _ = B::sync(&device);
            
            // Peak Normalization
            let max_peak = wav_data.iter().map(|&x| x.abs()).fold(0.0f32, f32::max);
            if max_peak > 0.0 {
                let scale = 0.99 / max_peak;
                for x in wav_data.iter_mut() {
                    *x *= scale;
                }
            }

            if out_dest == "STREAM" {
                let mut out = io::stdout().lock();
                // Send Header: START[length_in_bytes]
                let mut pcm_bytes = Vec::with_capacity(wav_data.len() * 2);
                for s in wav_data.iter() {
                    let i = ((*s * (i16::MAX as f32)).clamp(i16::MIN as f32, i16::MAX as f32)).round() as i16;
                    pcm_bytes.extend_from_slice(&i.to_le_bytes());
                }
                
                let header = format!("AUDIO_START:{}\n", pcm_bytes.len());
                out.write_all(header.as_bytes()).unwrap();
                out.flush().unwrap(); // Ensure header is sent before data
                
                out.write_all(&pcm_bytes).unwrap();
                out.flush().unwrap();
            } else {
                let spec = hound::WavSpec {
                    channels: 1,
                    sample_rate: 16000,
                    bits_per_sample: 16,
                    sample_format: hound::SampleFormat::Int,
                };
                
                let mut writer = hound::WavWriter::create(out_dest, spec).unwrap();
                for s in wav_data.iter() {
                    let i = ((*s * (i16::MAX as f32)).clamp(i16::MIN as f32, i16::MAX as f32)).round() as i16;
                    writer.write_sample(i).unwrap();
                }
                println!("[VoxCPM] READY");
                io::stdout().flush().unwrap();
            }
        }
    } else {
        let wav = tts.generate(
            target_text
                .as_deref()
                .unwrap_or("VoxCPM Tokenizer Free TTS for Context Aware Speech Generation and True to Life Voice Cloning"),
            prompt,
            &model_path.join("tokenizer.json"),
            min_len,
            max_len,
            inference_timesteps,
            cfg_value,
            retry_badcase.unwrap_or(false),
            retry_badcase_max_times.unwrap_or(3),
            retry_badcase_ratio_threshold.unwrap_or(6.0),
            &audio_vae,
            &device,
            &device,
        );

        let wav: Vec<f32> = wav.cast(DType::F32).to_data().to_vec().unwrap();

        let spec = hound::WavSpec {
            channels: 1,
            sample_rate: 16000,
            bits_per_sample: 16,
            sample_format: hound::SampleFormat::Int,
        };
        let mut writer =
            hound::WavWriter::create(output_path.as_deref().unwrap_or("output.wav"), spec).unwrap();

        for s in wav.iter() {
            let i = ((*s * (i16::MAX as f32)).clamp(i16::MIN as f32, i16::MAX as f32)).round() as i16;
            writer.write_sample(i).unwrap();
        }
    }
}

fn read_wav(path: &str) -> Vec<f32> {
    let mut reader = WavReader::open(Path::new(&path)).unwrap();
    let spec = reader.spec();
    
    let mut data: Vec<f32> = match spec.sample_format {
        SampleFormat::Float => reader.samples::<f32>().map(|s| s.unwrap()).collect(),
        SampleFormat::Int => {
            let bits = spec.bits_per_sample;
            if bits == 16 {
                reader.samples::<i16>().map(|s| (s.unwrap() as f32 / i16::MAX as f32).clamp(-1.0, 1.0)).collect()
            } else if bits == 32 {
                reader.samples::<i32>().map(|s| (s.unwrap() as f32 / i32::MAX as f32).clamp(-1.0, 1.0)).collect()
            } else {
                panic!("Unsupported bit depth: {}", bits);
            }
        }
    };

    // 1. Mono conversion if needed
    if spec.channels > 1 {
        let mut mono = Vec::with_capacity(data.len() / spec.channels as usize);
        for chunk in data.chunks_exact(spec.channels as usize) {
            let sum: f32 = chunk.iter().sum();
            mono.push(sum / spec.channels as f32);
        }
        data = mono;
    }

    // 2. Resample to 16000Hz if needed
    if spec.sample_rate != 16000 {
        eprintln!("[VoxCPM] Resampling prompt from {}Hz to 16000Hz...", spec.sample_rate);
        let ratio = spec.sample_rate as f32 / 16000.0;
        let target_len = (data.len() as f32 / ratio) as usize;
        let mut resampled = Vec::with_capacity(target_len);
        for i in 0..target_len {
            let pos = i as f32 * ratio;
            let idx = pos as usize;
            let frac = pos - idx as f32;
            if idx + 1 < data.len() {
                resampled.push(data[idx] * (1.0 - frac) + data[idx + 1] * frac);
            } else if idx < data.len() {
                resampled.push(data[idx]);
            }
        }
        data = resampled;
    }

    data
}

fn main() {
    let print_options = PrintOptions {
        precision: Some(4),
        //threshold: 10000,
        ..Default::default()
    };

    set_print_options(print_options);

    let args = Args::parse();
    match &args {
        Args::Run { cpu, .. } => {
            if *cpu {
                eprintln!("[VoxCPM] Using NdArray (CPU) Backend");
                run::<burn::backend::NdArray<f32, i32>>(args, Default::default());
            } else {
                eprintln!("[VoxCPM] Using WGPU (GPU) Backend");
                run::<burn::backend::Wgpu<f32, i32>>(args, Default::default());
            }
        }
    }
}

/*
fn convert(input_path: &str, output_path: &str) {
    ...
}

fn load_tensor<const D: usize, B: Backend>(path: &str) -> Tensor<B, D> {
    ...
}
*/
