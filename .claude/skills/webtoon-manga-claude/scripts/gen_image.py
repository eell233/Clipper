#!/usr/bin/env python3
"""Generate one image from a prompt with a free or open-source backend. Standard library only.

Backends:
  pollinations  Free, no key, no account. Hosted open models (FLUX). Default.
  hf            Hugging Face Inference, free token in HF_TOKEN. Model via --model
                (default black-forest-labs/FLUX.1-schnell, Apache-2.0).
  a1111         A local open-source server with the AUTOMATIC1111 API (Forge, SD.Next,
                A1111). URL in A1111_URL (default http://127.0.0.1:7860). Best for
                character consistency: it can load LoRAs and ControlNet/IP-Adapter.

Usage:
  gen_image.py --prompt "text" --out page.png [--backend pollinations] [--width 1024]
               [--height 1536] [--seed 7] [--model flux] [--negative "text"]
  gen_image.py --prompt-file p.txt --out page.png --count 3   # page-1.png, page-2.png ... new seeds

The seed and the prompt are written to <out>.json so a page can be redrawn exactly.
"""
import argparse, base64, json, os, sys, time, urllib.parse, urllib.request, urllib.error


TRIM = 64


def http(url, data=None, headers=None, timeout=240):
    req = urllib.request.Request(url, data=data, headers=headers or {"User-Agent": "comic-skill"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.headers.get("content-type", "")


def pollinations(a, seed):
    q = urllib.parse.urlencode({"width": a.width, "height": a.height + TRIM, "seed": seed,
                                "model": a.model or "flux", "nologo": "true"})
    url = "https://image.pollinations.ai/prompt/" + urllib.parse.quote(a.prompt, safe="") + "?" + q
    if len(url) > 7000:
        sys.exit("prompt too long for pollinations GET: shorten it under ~6000 characters or use a1111/hf")
    body, ctype = http(url)
    if not ctype.startswith("image/"):
        raise RuntimeError("not an image: " + body[:200].decode("utf8", "replace"))
    return trim(body)


def trim(body):
    """The free endpoint stamps a logo along the bottom edge: ask for TRIM extra pixels and crop them."""
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(body)).convert("RGB")
    out = io.BytesIO()
    im.crop((0, 0, im.width, im.height - TRIM)).save(out, "PNG")
    return out.getvalue()


def hf(a, seed):
    tok = os.environ.get("HF_TOKEN")
    if not tok:
        sys.exit("set HF_TOKEN (free token from huggingface.co/settings/tokens)")
    model = a.model or "black-forest-labs/FLUX.1-schnell"
    url = f"https://router.huggingface.co/hf-inference/models/{model}"
    payload = {"inputs": a.prompt, "parameters": {"seed": seed, "width": a.width, "height": a.height}}
    body, ctype = http(url, json.dumps(payload).encode(),
                       {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    if not ctype.startswith("image/"):
        raise RuntimeError(body[:300].decode("utf8", "replace"))
    return body


def a1111(a, seed):
    base = os.environ.get("A1111_URL", "http://127.0.0.1:7860")
    payload = {"prompt": a.prompt, "negative_prompt": a.negative or "", "seed": seed,
               "width": a.width, "height": a.height, "steps": a.steps, "cfg_scale": a.cfg}
    body, _ = http(base + "/sdapi/v1/txt2img", json.dumps(payload).encode(),
                   {"Content-Type": "application/json"}, timeout=1800)
    return base64.b64decode(json.loads(body)["images"][0])


BACKENDS = {"pollinations": pollinations, "hf": hf, "a1111": a1111}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--prompt"); p.add_argument("--prompt-file")
    p.add_argument("--out", required=True)
    p.add_argument("--backend", default="pollinations", choices=BACKENDS)
    p.add_argument("--width", type=int, default=1024); p.add_argument("--height", type=int, default=1024)
    p.add_argument("--seed", type=int); p.add_argument("--model"); p.add_argument("--negative")
    p.add_argument("--steps", type=int, default=28); p.add_argument("--cfg", type=float, default=6.0)
    p.add_argument("--count", type=int, default=1)
    a = p.parse_args()
    if a.prompt_file:
        a.prompt = open(a.prompt_file, encoding="utf8").read().strip()
    if not a.prompt:
        sys.exit("give --prompt or --prompt-file")
    base_seed = a.seed if a.seed is not None else int(time.time()) % 100000
    stem, ext = os.path.splitext(a.out)
    for i in range(a.count):
        seed = base_seed + i
        out = a.out if a.count == 1 else f"{stem}-{i + 1}{ext or '.png'}"
        for attempt in range(4):
            try:
                img = BACKENDS[a.backend](a, seed); break
            except (urllib.error.URLError, RuntimeError, TimeoutError) as e:
                print(f"attempt {attempt + 1} failed: {e}", file=sys.stderr); time.sleep(5 * (attempt + 1))
        else:
            sys.exit("giving up")
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        open(out, "wb").write(img)
        json.dump({"backend": a.backend, "model": a.model, "seed": seed, "width": a.width,
                   "height": a.height, "prompt": a.prompt, "negative": a.negative},
                  open(out + ".json", "w"), indent=1, ensure_ascii=False)
        print(out)


if __name__ == "__main__":
    main()
