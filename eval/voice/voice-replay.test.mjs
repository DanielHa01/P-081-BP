import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, rmdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

test('preflight writes pending evidence for every missing recording without opening the demo', () => {
  const folder = mkdtempSync(join(tmpdir(), 'gsm08-replay-'));
  const output = join(folder, 'trace.json');
  try {
    const args = [
      fileURLToPath(new URL('./voice-replay.mjs', import.meta.url)),
      '--preflight', '--case', 'happy-path', '--audio-dir', folder, '--output', output,
    ];
    execFileSync(process.execPath, args);
    const trace = JSON.parse(readFileSync(output, 'utf8'));
    assert.equal(trace.execution_status, 'pending_audio');
    assert.equal(trace.turns.length, 4);
    assert.ok(trace.turns.every(turn => turn.status === 'pending_audio' && turn.observed === null));
    assert.equal(trace.booking, null);
    const retry = spawnSync(process.execPath, args, { encoding: 'utf8' });
    assert.notEqual(retry.status, 0);
    assert.match(retry.stderr, /EEXIST/u);
    assert.deepEqual(JSON.parse(readFileSync(output, 'utf8')), trace);
  } finally {
    rmSync(output, { force: true });
    rmdirSync(folder);
  }
});
