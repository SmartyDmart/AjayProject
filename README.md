# iLovePDF + Hugging Face + Agents — No-Auth MVP

This is a minimal starter you can run locally to prototype:
- PDF tools (merge, split, compress)
- Multimodal AI (text→image, image→text, voice→text, text→speech, text generation)
- Simple AI agent that chains tools

**No sign-in:** uses rate limits to prevent abuse. Add CAPTCHA if exposing publicly.

## Quick Start
1) Requirements: Node 18+, Python 3.10+, qpdf, ghostscript (optional), ffmpeg (optional)
2) Backend:
   ```bash
   cd backend
   npm i
   HF_API_TOKEN=your_hf_token npm run dev
   ```
3) Worker (separate terminal):
   ```bash
   cd worker
   python -m venv .venv && . .venv/bin/activate
   pip install -r requirements.txt
   HF_API_TOKEN=your_hf_token python worker.py
   ```
4) Frontend (served by backend at http://localhost:3000).

## Environment
- `HF_API_TOKEN` — Hugging Face Inference API token (for hosted models)
- For local models, replace `hf_infer` with local pipelines.

## Next Steps
- Replace local uploads with S3 presigned multipart
- Add Redis/RabbitMQ queue
- Add virus scanning, CDN, and auto-delete retention
