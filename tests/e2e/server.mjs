// Starts APEX AI in simulated mode with its own data folder. The five weeks of synthetic history take about
// 25 seconds to build, so they are kept for a few hours and copied for each run.
import { spawn, spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, renameSync, rmSync, statSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const backend = join(here, '..', '..', 'backend');
const python = process.env.APEX_PYTHON ?? ['.venv/Scripts/python.exe', '.venv/bin/python'].map((p) => join(backend, p)).find(existsSync) ?? 'python';
const data = join(here, '.data');
const env = { ...process.env, APEX_DATA_MODE: 'simulated', APEX_SIM_OLLAMA: '1', APEX_DATA_DIR: data, APEX_PORT: process.env.PORT ?? '8799' };
const [live, kept] = [join(data, 'apex-simulated.db'), join(data, 'history.sqlite')];

mkdirSync(data, { recursive: true });
if (!existsSync(kept) || Date.now() - statSync(kept).mtimeMs > 4 * 3600_000) {
  const made = spawnSync(python, ['-m', 'apex.testing.demo'], { cwd: backend, env, stdio: 'inherit' });
  if (made.status !== 0) process.exit(made.status ?? 1);
  renameSync(live, kept);
}
for (const end of ['', '-wal', '-shm']) rmSync(live + end, { force: true });
copyFileSync(kept, live);
const server = spawn(python, ['-m', 'apex'], { cwd: backend, env, stdio: ['ignore', 'inherit', 'inherit'] });
for (const signal of ['SIGINT', 'SIGTERM']) process.on(signal, () => server.kill());
server.on('exit', (code) => process.exit(code ?? 0));
