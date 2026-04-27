use burn::{
    Tensor,
    config::Config,
    module::{Module, Param},
    nn::{
        Tanh,
        conv::{Conv1dConfig, ConvTranspose1dConfig},
    },
    prelude::Backend,
    tensor::{
        module::{conv_transpose1d, conv1d},
        ops::{ConvOptions, ConvTransposeOptions, PadMode},
        s,
    },
};

use crate::vdbg;

#[derive(Debug, Config)]
pub struct AudioVaeConfig {
    #[config(default = 128)]
    encoder_dim: usize,
    #[config(default = "[2, 5, 8, 8]")]
    encoder_rates: [usize; 4],
    #[config(default = "Some(64)")]
    latent_dim: Option<usize>,
    #[config(default = 1536)]
    decoder_dim: usize,
    #[config(default = "[8, 8, 5, 2]")]
    decoder_rates: [usize; 4],
    #[config(default = true)]
    depthwise: bool,
    #[config(default = 16000)]
    sample_rate: usize,
    #[config(default = false)]
    use_noise_block: bool,
}

impl AudioVaeConfig {
    pub fn init<B: Backend>(&self, device: &B::Device) -> AudioVae<B> {
        let latent_dim = match self.latent_dim {
            Some(val) => val,
            None => self.encoder_dim * (2usize.pow(self.encoder_rates.len() as u32)),
        };
        AudioVae {
            encoder: CausalEncoderConfig::new()
                .with_d_model(self.encoder_dim)
                .with_latent_dim(latent_dim)
                .with_strides(self.encoder_rates)
                .with_depthwise(self.depthwise)
                .init(device),
            decoder: CausalDecoderConfig::new(latent_dim, self.decoder_dim, self.decoder_rates)
                .with_depthwise(self.depthwise)
                .with_use_noise_block(self.use_noise_block)
                .init(device),
            sample_rate: self.sample_rate,
            hop_length: self.encoder_rates.iter().product(),
            latent_dim,
            chunk_size: self.encoder_rates.iter().product(),
        }
    }
}

#[derive(Module, Debug)]
pub struct AudioVae<B: Backend> {
    encoder: CausalEncoder<B>,
    decoder: CausalDecoder<B>,
    pub sample_rate: usize,
    hop_length: usize,
    pub latent_dim: usize,
    pub chunk_size: usize,
}

impl<B: Backend> AudioVae<B> {
    pub fn preprocess(&self, audio_date: Tensor<B, 3>, sample_rate: Option<usize>) -> Tensor<B, 3> {
        let sample_rate = match sample_rate {
            Some(val) => val,
            None => self.sample_rate,
        };

        let pad_to = self.hop_length;
        let length = audio_date.dims()[2];
        let right_pad = ((length as f32 / pad_to as f32).ceil()) as usize * pad_to - length;
        audio_date.pad((right_pad, 0, 0, 0), PadMode::Constant(0.0))
    }
    pub fn decode(&self, z: Tensor<B, 3>) -> Tensor<B, 3> {
        self.decoder.forward(z)
    }

    pub fn encode(&self, audio_data: Tensor<B, 3>, sample_rate: Option<usize>) -> Tensor<B, 3> {
        let audio_data = if audio_data.dims().len() == 2 {
            audio_data.unsqueeze_dim(1)
        } else {
            audio_data
        };
        let audio_data = self.preprocess(audio_data, sample_rate);
        self.encoder.forward(audio_data).mu
    }
}

#[derive(Debug, Config)]
pub struct CausalEncoderConfig {
    #[config(default = 64)]
    d_model: usize,
    #[config(default = 32)]
    latent_dim: usize,
    #[config(default = "[2, 4, 8, 8]")]
    strides: [usize; 4],
    #[config(default = false)]
    depthwise: bool,
}

impl CausalEncoderConfig {
    pub fn init<B: Backend>(&self, device: &B::Device) -> CausalEncoder<B> {
        let mut d_model_n = self.d_model;
        
        let l0 = WNCausalConv1dConfig::new(1, self.d_model, 7)
            .with_padding(3)
            .init(device);
            
        let mut strides_iter = self.strides.iter();
        
        d_model_n *= 2;
        let s1 = CausalEncoderBlockConfig::new()
            .with_output_dim(d_model_n)
            .with_stride(*strides_iter.next().unwrap())
            .with_groups(if self.depthwise { d_model_n / 2 } else { 1 })
            .init(device);
            
        d_model_n *= 2;
        let s2 = CausalEncoderBlockConfig::new()
            .with_output_dim(d_model_n)
            .with_stride(*strides_iter.next().unwrap())
            .with_groups(if self.depthwise { d_model_n / 2 } else { 1 })
            .init(device);
            
        d_model_n *= 2;
        let s3 = CausalEncoderBlockConfig::new()
            .with_output_dim(d_model_n)
            .with_stride(*strides_iter.next().unwrap())
            .with_groups(if self.depthwise { d_model_n / 2 } else { 1 })
            .init(device);
            
        d_model_n *= 2;
        let s4 = CausalEncoderBlockConfig::new()
            .with_output_dim(d_model_n)
            .with_stride(*strides_iter.next().unwrap())
            .with_groups(if self.depthwise { d_model_n / 2 } else { 1 })
            .init(device);

        CausalEncoder {
            block: (l0, s1, s2, s3, s4),
            fc_mu: WNCausalConv1dConfig::new(d_model_n, self.latent_dim, 3)
                .with_padding(1)
                .init(device),
            fc_logvar: WNCausalConv1dConfig::new(d_model_n, self.latent_dim, 3)
                .with_padding(1)
                .init(device),
        }
    }
}

#[derive(Debug)]
pub struct EncoderOutput<B: Backend> {
    hidden_state: Tensor<B, 3>,
    mu: Tensor<B, 3>,
    logvar: Tensor<B, 3>,
}

#[derive(Module, Debug)]
pub struct CausalEncoder<B: Backend> {
    fc_mu: WNCausalConv1d<B>,
    fc_logvar: WNCausalConv1d<B>,
    block: (
        WNCausalConv1d<B>,
        CausalEncoderBlock<B>,
        CausalEncoderBlock<B>,
        CausalEncoderBlock<B>,
        CausalEncoderBlock<B>,
    ),
}

impl<B: Backend> CausalEncoder<B> {
    pub fn forward(&self, x: Tensor<B, 3>) -> EncoderOutput<B> {
        let x = self.block.0.forward(x);
        let x = self.block.1.forward(x);
        let x = self.block.2.forward(x);
        let x = self.block.3.forward(x);
        let x = self.block.4.forward(x);

        EncoderOutput {
            hidden_state: x.clone(),
            mu: self.fc_mu.forward(x.clone()),
            logvar: self.fc_logvar.forward(x),
        }
    }
}

#[derive(Debug, Config)]
pub struct CausalDecoderConfig {
    input_channel: usize,
    channels: usize,
    rates: [usize; 4],
    #[config(default = "false")]
    depthwise: bool,
    #[config(default = 1)]
    d_out: usize,
    #[config(default = "false")]
    use_noise_block: bool,
}

impl CausalDecoderConfig {
    pub fn init<B: Backend>(&self, device: &B::Device) -> CausalDecoder<B> {
        let l0_dw = WNCausalConv1dConfig::new(self.input_channel, self.input_channel, 7)
            .with_padding(3)
            .with_groups(self.input_channel)
            .init(device);
        let l0_pw = WNCausalConv1dConfig::new(self.input_channel, self.channels, 1)
            .with_padding(0)
            .init(device);

        let mut output_dim = 0;
        let mut rates_iter = self.rates.iter();
        
        // Block 0
        let stride = *rates_iter.next().unwrap();
        let input_dim = self.channels / 2usize.pow(0);
        output_dim = self.channels / 2usize.pow(1);
        let b1 = CausalDecoderBlockConfig::new()
            .with_input_dim(input_dim)
            .with_output_dim(output_dim)
            .with_stride(stride)
            .with_groups(if self.depthwise { output_dim } else { 1 })
            .init(device);

        // Block 1
        let stride = *rates_iter.next().unwrap();
        let input_dim = self.channels / 2usize.pow(1);
        output_dim = self.channels / 2usize.pow(2);
        let b2 = CausalDecoderBlockConfig::new()
            .with_input_dim(input_dim)
            .with_output_dim(output_dim)
            .with_stride(stride)
            .with_groups(if self.depthwise { output_dim } else { 1 })
            .init(device);

        // Block 2
        let stride = *rates_iter.next().unwrap();
        let input_dim = self.channels / 2usize.pow(2);
        output_dim = self.channels / 2usize.pow(3);
        let b3 = CausalDecoderBlockConfig::new()
            .with_input_dim(input_dim)
            .with_output_dim(output_dim)
            .with_stride(stride)
            .with_groups(if self.depthwise { output_dim } else { 1 })
            .init(device);

        // Block 3
        let stride = *rates_iter.next().unwrap();
        let input_dim = self.channels / 2usize.pow(3);
        output_dim = self.channels / 2usize.pow(4);
        let b4 = CausalDecoderBlockConfig::new()
            .with_input_dim(input_dim)
            .with_output_dim(output_dim)
            .with_stride(stride)
            .with_groups(if self.depthwise { output_dim } else { 1 })
            .init(device);

        let snake = Snake1dConfig::new(output_dim).init(device);
        let l_out = WNCausalConv1dConfig::new(output_dim, self.d_out, 7)
            .with_padding(3)
            .init(device);
        let tanh = Tanh::new();

        CausalDecoder { 
            model: (l0_dw, l0_pw, b1, b2, b3, b4, snake, l_out, tanh) 
        }
    }
}

#[derive(Module, Debug)]
pub struct CausalDecoder<B: Backend> {
    model: (
        WNCausalConv1d<B>,
        WNCausalConv1d<B>,
        CausalDecoderBlock<B>,
        CausalDecoderBlock<B>,
        CausalDecoderBlock<B>,
        CausalDecoderBlock<B>,
        Snake1d<B>,
        WNCausalConv1d<B>,
        Tanh,
    ),
}

impl<B: Backend> CausalDecoder<B> {
    pub fn forward(&self, mut x: Tensor<B, 3>) -> Tensor<B, 3> {
        let x = self.model.0.forward(x);
        let x = self.model.1.forward(x);
        let x = self.model.2.forward(x);
        let x = self.model.3.forward(x);
        let x = self.model.4.forward(x);
        let x = self.model.5.forward(x);
        let x = self.model.6.forward(x);
        let x = self.model.7.forward(x);
        let x = self.model.8.forward(x);
        x
    }
}

#[derive(Debug, Config)]
pub struct CausalDecoderBlockConfig {
    #[config(default = 16)]
    input_dim: usize,
    #[config(default = 8)]
    output_dim: usize,
    #[config(default = 1)]
    stride: usize,
    #[config(default = 1)]
    groups: usize,
    #[config(default = "false")]
    use_noise_block: bool,
}

impl CausalDecoderBlockConfig {
    pub fn init<B: Backend>(&self, device: &B::Device) -> CausalDecoderBlock<B> {
        let snake = Snake1dConfig::new(self.input_dim).init(device);
        let upsample = WNCausalTransposeConv1dConfig::new(
            self.input_dim,
            self.output_dim,
            2 * self.stride,
            self.stride,
            (self.stride as f32 / 2.0).ceil() as usize,
            self.stride % 2,
        ).init(device);

        let r1 = CausalResidualUnitConfig::new()
            .with_dim(self.output_dim)
            .with_dilation(1)
            .with_groups(self.groups)
            .init(device);
            
        let r2 = CausalResidualUnitConfig::new()
            .with_dim(self.output_dim)
            .with_dilation(3)
            .with_groups(self.groups)
            .init(device);

        let r3 = CausalResidualUnitConfig::new()
            .with_dim(self.output_dim)
            .with_dilation(9)
            .with_groups(self.groups)
            .init(device);

        CausalDecoderBlock { 
            block: (snake, upsample, r1, r2, r3) 
        }
    }
}

#[derive(Module, Debug)]
pub struct CausalDecoderBlock<B: Backend> {
    block: (
        Snake1d<B>,
        WNCausalTransposeConv1d<B>,
        CausalResidualUnit<B>,
        CausalResidualUnit<B>,
        CausalResidualUnit<B>,
    ),
}

impl<B: Backend> CausalDecoderBlock<B> {
    pub fn forward(&self, x: Tensor<B, 3>) -> Tensor<B, 3> {
        let x = self.block.0.forward(x);
        let x = self.block.1.forward(x);
        let x = self.block.2.forward(x);
        let x = self.block.3.forward(x);
        let x = self.block.4.forward(x);
        x
    }
}

#[derive(Debug, Config)]
pub struct NoiseBlockConfig {
    dim: usize,
}

impl NoiseBlockConfig {
    pub fn init<B: Backend>(&self, device: &B::Device) -> NoiseBlock<B> {
        NoiseBlock {
            linear: WNCausalConv1dConfig::new(self.dim, self.dim, 1)
                .with_bias(false)
                .init(device),
        }
    }
}

#[derive(Module, Debug)]
pub struct NoiseBlock<B: Backend> {
    linear: WNCausalConv1d<B>,
}

impl<B: Backend> NoiseBlock<B> {
    pub fn forward(&self, x: Tensor<B, 3>) -> Tensor<B, 3> {
        let [b, c, t] = x.dims();
        let noise = Tensor::random([b, 1, t], Default::default(), &x.device());
        let h = self.linear.forward(x.clone());
        let n = noise * h;
        x + n
    }
}

#[derive(Debug, Config)]
pub struct WNCausalTransposeConv1dConfig {
    input_dim: usize,
    output_dim: usize,
    kernel_size: usize,
    stride: usize,
    padding: usize,
    output_padding: usize,
    #[config(default = true)]
    bias: bool,
}

impl WNCausalTransposeConv1dConfig {
    pub fn init<B: Backend>(&self, device: &B::Device) -> WNCausalTransposeConv1d<B> {
        let conv = ConvTranspose1dConfig::new([self.input_dim, self.output_dim], self.kernel_size)
            .with_stride(self.stride)
            .with_padding(self.padding)
            .with_padding_out(self.output_padding)
            .init(device);

        let v = conv.weight.clone();
        let g = Param::from_tensor(
            v.val()
                .clone()
                .powf_scalar(2.0)
                .sum_dim(2)
                .sum_dim(1)
                .sqrt(),
        );

        WNCausalTransposeConv1d {
            weight_v: v,
            weight_g: g,
            bias: if self.bias { conv.bias } else { None },
            stride: self.stride,
            padding: self.padding,
            output_padding: self.output_padding,
        }
    }
}

#[derive(Module, Debug)]
pub struct WNCausalTransposeConv1d<B: Backend> {
    pub weight_g: Param<Tensor<B, 3>>,
    pub weight_v: Param<Tensor<B, 3>>,
    pub bias: Option<Param<Tensor<B, 1>>>,
    stride: usize,
    padding: usize,
    output_padding: usize,
}

impl<B: Backend> WNCausalTransposeConv1d<B> {
    pub fn forward(&self, x: Tensor<B, 3>) -> Tensor<B, 3> {
        let v = self.weight_v.val();
        let norm = v.clone().powf_scalar(2.0).sum_dim(2).sum_dim(1).sqrt();
        let v_hat = v / (norm + 1e-12);
        let w = self.weight_g.val() * v_hat;

        let out = conv_transpose1d(
            x,
            w,
            self.bias.clone().map(|b| b.val()),
            ConvTransposeOptions::<1>::new(
                [self.stride],
                [0],
                [0],
                [1],
                1,
            ),
        );

        let trim = self.padding * 2 - self.output_padding;
        let length = out.dims()[2];
        out.narrow(2, 0, length - trim)
    }
}

#[derive(Debug, Config)]
pub struct WNCausalConv1dConfig {
    channels_in: usize,
    channels_out: usize,
    kernel_size: usize,
    #[config(default = 1)]
    stride: usize,
    #[config(default = 1)]
    dilation: usize,
    #[config(default = 1)]
    groups: usize,
    #[config(default = 0)]
    padding: usize,
    #[config(default = true)]
    bias: bool,
}

impl WNCausalConv1dConfig {
    pub fn init<B: Backend>(&self, device: &B::Device) -> WNCausalConv1d<B> {
        let conv = Conv1dConfig::new(self.channels_in, self.channels_out, self.kernel_size)
            .with_groups(self.groups)
            .init(device);

        let v = conv.weight.clone();
        let g = Param::from_tensor(
            v.val()
                .clone()
                .powf_scalar(2.0)
                .sum_dim(2)
                .sum_dim(1)
                .sqrt(),
        );

        WNCausalConv1d {
            weight_v: v,
            weight_g: g,
            bias: if self.bias { conv.bias } else { None },
            stride: self.stride,
            dilation: self.dilation,
            groups: self.groups,
            padding: self.padding,
        }
    }
}

#[derive(Module, Debug)]
pub struct WNCausalConv1d<B: Backend> {
    pub weight_g: Param<Tensor<B, 3>>,
    pub weight_v: Param<Tensor<B, 3>>,
    pub bias: Option<Param<Tensor<B, 1>>>,
    padding: usize,
    stride: usize,
    dilation: usize,
    groups: usize,
}

impl<B: Backend> WNCausalConv1d<B> {
    pub fn forward(&self, x: Tensor<B, 3>) -> Tensor<B, 3> {
        let v = self.weight_v.val();
        let norm = v.clone().powf_scalar(2.0).sum_dim(2).sum_dim(1).sqrt();
        let v_hat = v / (norm.clone() + 1e-12);
        let w = self.weight_g.val() * v_hat;

        let x = x.pad((self.padding * 2, 0, 0, 0), PadMode::Constant(0.0));

        conv1d(
            x,
            w,
            self.bias.clone().map(|b| b.val()),
            ConvOptions::<1>::new([self.stride], [0], [self.dilation], self.groups),
        )
    }
}

#[derive(Debug, Config)]
pub struct CausalEncoderBlockConfig {
    #[config(default = 16)]
    output_dim: usize,
    input_dim: Option<usize>,
    #[config(default = 1)]
    stride: usize,
    #[config(default = 1)]
    groups: usize,
}

impl CausalEncoderBlockConfig {
    pub fn init<B: Backend>(&self, device: &B::Device) -> CausalEncoderBlock<B> {
        let input_dim = match self.input_dim {
            Some(val) => val,
            None => self.output_dim / 2,
        };

        let r1 = CausalResidualUnitConfig::new()
            .with_dim(input_dim)
            .with_dilation(1)
            .with_groups(self.groups)
            .init(device);
        let r2 = CausalResidualUnitConfig::new()
            .with_dim(input_dim)
            .with_dilation(3)
            .with_groups(self.groups)
            .init(device);
        let r3 = CausalResidualUnitConfig::new()
            .with_dim(input_dim)
            .with_dilation(9)
            .with_groups(self.groups)
            .init(device);
        let snake = Snake1dConfig::new(input_dim).init(device);
        let conv = WNCausalConv1dConfig::new(input_dim, self.output_dim, 2 * self.stride)
            .with_padding((self.stride as f32 / 2.0).ceil() as usize)
            .with_stride(self.stride)
            .init(device);

        CausalEncoderBlock { 
            block: (r1, r2, r3, snake, conv) 
        }
    }
}

#[derive(Module, Debug)]
pub struct CausalEncoderBlock<B: Backend> {
    block: (
        CausalResidualUnit<B>,
        CausalResidualUnit<B>,
        CausalResidualUnit<B>,
        Snake1d<B>,
        WNCausalConv1d<B>,
    ),
}

impl<B: Backend> CausalEncoderBlock<B> {
    pub fn forward(&self, x: Tensor<B, 3>) -> Tensor<B, 3> {
        let x = self.block.0.forward(x);
        let x = self.block.1.forward(x);
        let x = self.block.2.forward(x);
        let x = self.block.3.forward(x);
        let x = self.block.4.forward(x);
        x
    }
}

#[derive(Debug, Config)]
pub struct CausalResidualUnitConfig {
    #[config(default = 16)]
    dim: usize,
    #[config(default = 1)]
    dilation: usize,
    #[config(default = 7)]
    kernel: usize,
    #[config(default = 1)]
    groups: usize,
}

impl CausalResidualUnitConfig {
    pub fn init<B: Backend>(&self, device: &B::Device) -> CausalResidualUnit<B> {
        let pad = ((7 - 1) * self.dilation) / 2;
        let s0 = Snake1dConfig::new(self.dim).init(device);
        let c1 = WNCausalConv1dConfig::new(self.dim, self.dim, self.kernel)
            .with_dilation(self.dilation)
            .with_padding(pad)
            .with_groups(self.groups)
            .init(device);
        let s2 = Snake1dConfig::new(self.dim).init(device);
        let c3 = WNCausalConv1dConfig::new(self.dim, self.dim, 1).init(device);
        
        CausalResidualUnit { 
            block: (s0, c1, s2, c3) 
        }
    }
}

#[derive(Module, Debug)]
pub struct CausalResidualUnit<B: Backend> {
    block: (Snake1d<B>, WNCausalConv1d<B>, Snake1d<B>, WNCausalConv1d<B>),
}

impl<B: Backend> CausalResidualUnit<B> {
    pub fn forward(&self, x: Tensor<B, 3>) -> Tensor<B, 3> {
        let mut y = x.clone();
        y = self.block.0.forward(y);
        y = self.block.1.forward(y);
        y = self.block.2.forward(y);
        y = self.block.3.forward(y);

        let pad = (x.dims()[2] - y.dims()[2]) / 2;
        let r = pad..x.dims()[2] - pad;
        assert!(pad == 0);
        let x = x.slice_dim(2, r);
        x + y
    }
}

#[derive(Debug, Config)]
pub struct Snake1dConfig {
    channels: usize,
}

impl Snake1dConfig {
    pub fn init<B: Backend>(&self, device: &B::Device) -> Snake1d<B> {
        Snake1d {
            alpha: Param::from_tensor(Tensor::ones(&vec![1, self.channels, 1], device)),
        }
    }
}

#[derive(Module, Debug)]
pub struct Snake1d<B: Backend> {
    alpha: Param<Tensor<B, 3>>,
}

impl<B: Backend> Snake1d<B> {
    pub fn forward(&self, x: Tensor<B, 3>) -> Tensor<B, 3> {
        let alpha = self.alpha.val();
        x.clone() + (alpha.clone() + 1e-9).recip() * (alpha * x).sin().powi_scalar(2)
    }
}
