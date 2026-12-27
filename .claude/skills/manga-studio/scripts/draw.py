#!/usr/bin/env python3
"""Draw pictures on this machine's CPU with FLUX.2 klein 4B (Apache-2.0). No key, no account, no limit.

Usage: draw.py jobs.json
jobs.json: [{"prompt": "...", "out": "a.png", "width": 960, "height": 640, "seed": 7, "refs": ["face.png"]}]
All prompts are read first, then that model is unloaded: both together do not fit in memory.
"""
import gc, json, os, sys, time
import torch
from PIL import Image
from diffusers import Flux2KleinPipeline
from transformers import AutoConfig, AutoModelForCausalLM

MODEL = os.path.join(os.environ.get("MANGA_HOME", "/opt/manga"), "model")
STEPS = int(os.environ.get("MANGA_STEPS", "4"))


def log(*a):
    print(*a, flush=True)


def encode(prompts):
    cfg = AutoConfig.from_pretrained(f"{MODEL}/text_encoder")
    cfg.num_hidden_layers = 28  # FLUX.2 reads layers 9, 18 and 27; the last 8 are not needed
    if getattr(cfg, "layer_types", None):
        cfg.layer_types = cfg.layer_types[:28]
    enc = AutoModelForCausalLM.from_pretrained(f"{MODEL}/text_encoder", config=cfg, dtype=torch.bfloat16)
    pipe = Flux2KleinPipeline.from_pretrained(MODEL, text_encoder=enc, transformer=None, vae=None)
    out = {p: pipe.encode_prompt(p)[0].clone() for p in dict.fromkeys(prompts)}
    del pipe, enc
    gc.collect()
    return out


def ref(path, most=512 * 512):
    """References cost as much time as the picture itself, so shrink them."""
    im = Image.open(path).convert("RGB")
    k = min(1, (most / (im.width * im.height)) ** 0.5)
    return im.resize((round(im.width * k / 16) * 16, round(im.height * k / 16) * 16), Image.LANCZOS)


def main():
    jobs = json.load(open(sys.argv[1], encoding="utf8"))
    torch.set_grad_enabled(False)
    t = time.time()
    text = encode([j["prompt"] for j in jobs])
    log(f"prompts read, {time.time() - t:.0f}s")
    pipe = Flux2KleinPipeline.from_pretrained(MODEL, text_encoder=None, tokenizer=None, torch_dtype=torch.bfloat16)
    pipe.set_progress_bar_config(disable=True)
    for j in jobs:
        t = time.time()
        refs = [ref(r, j.get("refPixels", 512 * 512)) for r in j.get("refs", [])]
        img = pipe(image=refs or None, prompt_embeds=text[j["prompt"]], width=j["width"], height=j["height"],
                   num_inference_steps=STEPS, guidance_scale=1.0,
                   generator=torch.Generator().manual_seed(j["seed"])).images[0]
        img.save(j["out"])
        json.dump(j, open(j["out"] + ".json", "w"), indent=1, ensure_ascii=False)
        log(f"{j['out']}  seed {j['seed']}  {j['width']}x{j['height']}  {time.time() - t:.0f}s")


if __name__ == "__main__":
    main()
