import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const windows = process.platform === 'win32';
const root = fileURLToPath(new URL('../../', import.meta.url));
const venv = fileURLToPath(new URL(windows ? '../../.venv/Scripts/python.exe' : '../../.venv/bin/python', import.meta.url));
const python = process.env.GSM_VOICE_EVAL_PYTHON || (existsSync(venv) ? venv : windows ? 'python' : 'python3');
const result = spawnSync(python, ['-B', '-m', 'eval.voice.voice_replay', ...process.argv.slice(2)], {
  cwd: root,
  stdio: 'inherit',
});
if (result.error) console.error(result.error.message);
process.exitCode = result.status ?? 1;
