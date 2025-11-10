import os, json, uuid, base64, requests, subprocess
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer

HF_API_TOKEN = os.getenv("HF_API_TOKEN", "")

BACKEND_RESULTS = Path("../backend/results").resolve()
BACKEND_UPLOADS = Path("../backend/uploads").resolve()
BACKEND_RESULTS.mkdir(parents=True, exist_ok=True)

def save_bytes(b: bytes, suffix: str):
    out = BACKEND_RESULTS / f"{uuid.uuid4().hex}{suffix}"
    with open(out, "wb") as f:
        f.write(b)
    return str(out)

def pdf_merge(inputs):
    out = BACKEND_RESULTS / f"{uuid.uuid4().hex}.pdf"
    try:
        cmd = ["qpdf", "--empty", "--pages", *inputs, "--", str(out)]
        subprocess.check_call(cmd)
    except Exception:
        with open(inputs[0], "rb") as src, open(out, "wb") as dst:
            dst.write(src.read())
    return str(out)

def pdf_compress(inputs, quality="screen"):
    src = inputs[0]
    out = BACKEND_RESULTS / f"{uuid.uuid4().hex}.pdf"
    try:
        cmd = ["gs", "-sDEVICE=pdfwrite", f"-dPDFSETTINGS=/{quality}", "-dNOPAUSE", "-dQUIET", "-dBATCH",
               f"-sOutputFile={out}", src]
        subprocess.check_call(cmd)
    except Exception:
        with open(src, "rb") as s, open(out, "wb") as d:
            d.write(s.read())
    return str(out)

def hf_infer(model, payload):
    headers = {"Authorization": f"Bearer {HF_API_TOKEN}", "Content-Type": "application/json"}
    url = f"https://api-inference.huggingface.co/models/{model}"
    r = requests.post(url, headers=headers, data=json.dumps(payload), timeout=120)
    r.raise_for_status()
    return r

def text2img(prompt):
    model = "stabilityai/stable-diffusion-2"
    r = hf_infer(model, {"inputs": prompt})
    return save_bytes(r.content, ".png")

def img2txt(image_path):
    model = "nlpconnect/vit-gpt2-image-captioning"
    with open(image_path, "rb") as f:
        img_b64 = base64.b64encode(f.read()).decode("utf-8")
    r = hf_infer(model, {"inputs": img_b64})
    text = r.json()[0]["generated_text"]
    return save_bytes(text.encode("utf-8"), ".txt")

def asr(audio_path):
    model = "openai/whisper-base"
    with open(audio_path, "rb") as f:
        audio_b64 = base64.b64encode(f.read()).decode("utf-8")
    r = hf_infer(model, {"inputs": audio_b64})
    text = r.json().get("text","")
    return save_bytes(text.encode("utf-8"), ".txt")

def tts(text):
    return save_bytes(b"TTS placeholder\\n"+text.encode("utf-8"), ".txt")

def textgen(prompt):
    model = "mistralai/Mistral-7B-Instruct-v0.2"
    r = hf_infer(model, {"inputs": prompt, "parameters": {"max_new_tokens": 200}})
    out = r.json()[0]["generated_text"]
    return save_bytes(out.encode("utf-8"), ".txt")

def agent_summarize_then_tts(inputs):
    path = inputs[0]
    try:
        text = Path(path).read_text(encoding="utf-8", errors="ignore")[:4000]
    except Exception:
        text = "Agent placeholder summary."
    summary = f"Summary:\\n{text[:800]} ..."
    return tts(summary)

class Handler(BaseHTTPRequestHandler):
    def _json(self, code, obj):
        self.send_response(code); self.send_header("content-type","application/json"); self.end_headers()
        self.wfile.write(json.dumps(obj).encode("utf-8"))

    def do_POST(self):
        if self.path == "/process":
            length = int(self.headers.get("content-length","0"))
            payload = json.loads(self.rfile.read(length) or "{}")
            op = payload.get("op"); inputs = payload.get("inputs", []); options = payload.get("options", {})
            try:
                if op == "pdf_merge":
                    result = pdf_merge(inputs)
                elif op == "pdf_compress":
                    result = pdf_compress(inputs, options.get("quality","screen"))
                elif op in ("ocr","img2txt"):
                    result = img2txt(inputs[0])
                elif op == "txt2img":
                    result = text2img(options.get("prompt","a cat"))
                elif op == "asr":
                    result = asr(inputs[0])
                elif op == "tts":
                    result = tts(options.get("text","Hello from TTS placeholder"))
                elif op == "textgen":
                    result = textgen(options.get("prompt","Write a tagline for my site."))
                elif op == "agent_summarize_then_tts":
                    result = agent_summarize_then_tts(inputs)
                else:
                    raise ValueError("Unknown op")
                self._json(200, {"status":"done", "resultPath": result})
            except Exception as e:
                self._json(500, {"status":"error", "error": str(e)})
            return

        if self.path.startswith("/hf/"):
            task = self.path.split("/")[-1]
            length = int(self.headers.get("content-length","0"))
            payload = json.loads(self.rfile.read(length) or "{}")
            try:
                if task == "txt2img":
                    path = text2img(payload.get("prompt","a cat"))
                elif task == "img2txt":
                    path = img2txt(payload["image_path"])
                elif task == "textgen":
                    path = textgen(payload.get("prompt","Hello"))
                else:
                    raise ValueError("unknown task")
                self._json(200, {"resultPath": path})
            except Exception as e:
                self._json(500, {"error": str(e)})
            return

        self._json(404, {"error":"not found"})

def main():
    server = HTTPServer(("0.0.0.0", 4000), Handler)
    print("Worker http://localhost:4000")
    server.serve_forever()

if __name__ == "__main__":
    main()
