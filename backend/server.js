import Fastify from 'fastify';
import cors from 'fastify-cors';
import { randomUUID } from 'crypto';
import { RateLimiterMemory } from 'rate-limiter-flexible';
import { createWriteStream, promises as fs } from 'fs';
import path from 'path';
import Busboy from 'busboy';
import fetch from 'node-fetch';
import { nanoid } from 'nanoid';

const app = Fastify({ logger: true });
app.register(cors, { origin: true });

const UPLOADS_DIR = path.join(process.cwd(), 'uploads');
await fs.mkdir(UPLOADS_DIR, { recursive: true });
const RESULTS_DIR = path.join(process.cwd(), 'results');
await fs.mkdir(RESULTS_DIR, { recursive: true });

// Rate limit (no auth)
const rateLimiter = new RateLimiterMemory({ points: 50, duration: 60 });
app.addHook('onRequest', async (req, res) => {
  try { await rateLimiter.consume(req.ip); }
  catch { res.code(429); throw new Error('Too Many Requests'); }
});

const jobs = new Map();

app.get('/', async (_, reply) => {
  const html = await fs.readFile(path.join(process.cwd(), '../frontend/index.html'), 'utf-8');
  reply.type('text/html').send(html);
});

app.post('/upload', async (req, reply) => {
  const bb = Busboy({ headers: req.headers });
  const savedFiles = [];
  const done = new Promise((resolve, reject) => {
    bb.on('file', (name, file, info) => {
      const id = `${Date.now()}-${nanoid(6)}-${info.filename}`;
      const outPath = path.join(UPLOADS_DIR, id);
      const stream = createWriteStream(outPath);
      file.pipe(stream);
      stream.on('close', () => savedFiles.push(outPath));
      stream.on('error', reject);
    });
    bb.on('error', reject);
    bb.on('finish', resolve);
  });
  req.raw.pipe(bb);
  await done;
  reply.send({ files: savedFiles });
});

app.post('/jobs', async (req, reply) => {
  const body = await req.body;
  const jobId = randomUUID();
  const { op, inputs = [], options = {} } = body || {};
  jobs.set(jobId, { status: 'queued', op, inputs, options, createdAt: Date.now() });
  reply.send({ jobId });
});

app.post('/jobs/:id/start', async (req, reply) => {
  const id = req.params.id;
  const job = jobs.get(id);
  if (!job) return reply.code(404).send({ error: 'job not found' });
  try {
    const res = await fetch('http://localhost:4000/process', {
      method: 'POST', headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ id, ...job })
    });
    const data = await res.json();
    jobs.set(id, { ...job, ...data });
    reply.send({ ok: true, ...data });
  } catch (e) {
    reply.code(500).send({ error: 'worker not reachable', detail: String(e) });
  }
});

app.get('/jobs/:id', async (req, reply) => {
  const job = jobs.get(req.params.id);
  if (!job) return reply.code(404).send({ error: 'job not found' });
  reply.send(job);
});

app.get('/jobs/:id/result', async (req, reply) => {
  const job = jobs.get(req.params.id);
  if (!job || !job.resultPath) return reply.code(404).send({ error: 'no result' });
  reply.header('Content-Disposition', `attachment; filename="${path.basename(job.resultPath)}"`);
  reply.send(await fs.readFile(job.resultPath));
});

// Optional: simple proxy to worker HF endpoints
app.post('/hf/:task', async (req, reply) => {
  const { task } = req.params;
  const body = await req.body;
  const res = await fetch('http://localhost:4000/hf/' + task, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body)
  });
  const data = await res.json();
  reply.send(data);
});

app.listen({ port: 3000, host: '0.0.0.0' });
console.log('Backend http://localhost:3000');
