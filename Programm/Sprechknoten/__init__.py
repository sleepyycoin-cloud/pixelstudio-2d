"""Pixelstudio: Kandinsky 6 mit fester Tonspur und Startbild zugleich.
Der Ordner kandinsky6 stammt von github.com/kandinskylab/kandinsky-6 (MIT). Geändert sind model_base.py, sampling.py und mel_converter.py, jeweils mit „Pixelstudio“ markiert."""
import os
import comfy.model_management as mm
import comfy.nested_tensor
import folder_paths
import torch
from .kandinsky6.nodes import NODE_CLASS_MAPPINGS as _K6, NODE_DISPLAY_NAME_MAPPINGS, _joint_streams, AUDIO_VAE_DIR
from .kandinsky6.mmaudio.features_utils import FeaturesUtils
from .kandinsky6.core_contract import AUDIO_DEFAULTS
from .kandinsky6.register import register
register()
class PixelstudioTonFest:
    """Ersetzt den Ton im gemeinsamen Latent durch eine fertige Aufnahme und hält ihn beim Rechnen fest."""
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"joint_latent": ("LATENT",), "wav": ("STRING", {"default": ""}), "tod_vae": ("STRING", {"default": "v1-44.pth"})}}
    RETURN_TYPES = ("LATENT",)
    FUNCTION = "los"
    CATEGORY = "Pixelstudio"
    @torch.no_grad()
    def los(self, joint_latent, wav, tod_vae):
        import wave
        import numpy as np
        video, leer = _joint_streams(joint_latent)
        with wave.open(wav, "rb") as f:
            if f.getsampwidth() != 2 or f.getframerate() != int(AUDIO_DEFAULTS["sample_rate"]) or f.getnchannels() != 1:
                raise ValueError("Erwartet: WAV, 44100 Hz, mono, 16 Bit.")
            ton = torch.from_numpy(np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype("float32") / 32768)
        faktor = int(AUDIO_DEFAULTS["latent_downsample_factor"])
        soll = leer.shape[1] * faktor
        ton = torch.nn.functional.pad(ton[:soll], (0, max(0, soll - len(ton))))
        geraet = mm.vae_device()
        werk = FeaturesUtils(tod_vae_ckpt=os.path.join(AUDIO_VAE_DIR, tod_vae), mode="44k", need_vae_encoder=True, need_vae_decoder=False, scaling_factor=float(AUDIO_DEFAULTS["scaling_factor"])).to(geraet).eval()
        z = werk.wrapped_encode(ton[None].to(geraet)).transpose(1, 2) * werk.scaling_factor
        del werk
        mm.soft_empty_cache()
        z = z.to(device=video.device, dtype=video.dtype)
        n = leer.shape[1]
        z = z[:, :n] if z.shape[1] >= n else torch.cat((z, z[:, -1:].expand(-1, n - z.shape[1], -1)), 1)
        aus = joint_latent.copy()
        aus["samples"] = comfy.nested_tensor.NestedTensor((video, z))
        aus["ps_ton_fest"] = True
        return (aus,)
NODE_CLASS_MAPPINGS = {**_K6, "PixelstudioTonFest": PixelstudioTonFest}
__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
