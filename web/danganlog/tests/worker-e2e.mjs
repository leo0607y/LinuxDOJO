/* Copyright (c) 2026 leo0607y */
// 実際の Pyodide で public/worker.js を動かし、レッスンを最後まで通す確認。
// 事前に `npm ci && npm run prepare-assets` が必要。無ければ skip する。
import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import vm from 'node:vm';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const pyodideDir = join(root, 'node_modules', 'pyodide');
const sourceFile = join(root, 'public', 'python-source.json');
const skip = !existsSync(join(pyodideDir, 'pyodide.js')) || !existsSync(sourceFile);

function startWorker() {
  const require = createRequire(import.meta.url);
  const replies = new Map();
  const context = { console, URL, JSON, Promise, setTimeout, clearTimeout, TextDecoder, TextEncoder };
  context.self = context;
  context.location = { href: pathToFileURL(join(root, 'public', 'worker.js')).href };
  context.postMessage = (m) => replies.get(m.id)(m);
  context.importScripts = () => { context.loadPyodide = (o) => require(join(pyodideDir, 'pyodide.js')).loadPyodide({ ...o, indexURL: pyodideDir + '/' }); };
  context.fetch = async () => ({ ok: true, json: async () => JSON.parse(readFileSync(sourceFile, 'utf8')) });
  vm.createContext(context);
  vm.runInContext(readFileSync(join(root, 'public', 'worker.js'), 'utf8'), context);
  let seq = 0;
  return (payload) => new Promise((resolve) => {
    const id = ++seq; replies.set(id, resolve);
    context.onmessage({ data: { ...payload, id } });
  });
}

test('worker: init, select, wrong answer, hint, correct answer, export/import', { skip, timeout: 300000 }, async () => {
  const send = startWorker();
  const init = await send({ type: 'init' });
  assert.ok(init.ok, init.error);
  const modes = init.result.catalog.modes;
  assert.deepEqual(modes.map((m) => m.id), ['intro', 'basic', 'advanced', 'expert']);
  assert.ok(init.result.catalog.scenarios.length > 100);

  const sel = await send({ type: 'select', mode: 'intro', index: 0 });
  assert.ok(sel.ok, sel.error);
  assert.ok(sel.result.lesson.task);
  const answer = await send({ type: 'answer' });
  assert.ok(answer.result.output.length > 0);
  const command = answer.result.output.split('\n')[0];

  const wrong = await send({ type: 'execute', line: 'zzz-not-a-command' });
  assert.ok(wrong.ok, wrong.error);
  assert.equal(wrong.result.completed, false);
  assert.ok(wrong.result.lesson.task, 'task stays visible after a wrong answer');

  const hint = await send({ type: 'hint' });
  assert.ok(hint.result.output);

  const right = await send({ type: 'execute', line: command });
  assert.ok(right.ok, right.error);
  assert.equal(right.result.completed, true, JSON.stringify(right.result.output));
  assert.ok(right.result.state.completed.intro.length >= 1);

  const exported = await send({ type: 'export' });
  const imported = await send({ type: 'import', state: exported.result.state });
  assert.ok(imported.ok, imported.error);
  assert.equal(imported.result.lesson.id, sel.result.lesson.id);

  const fest = await send({ type: 'select', mode: 'festival', index: 0 });
  assert.ok(fest.ok, fest.error);
  assert.ok(fest.result.lesson.task);
});


test('worker: answer adds review; a fresh independent retry clears it', { skip, timeout: 300000 }, async () => {
  const send = startWorker();
  const init = await send({ type: 'init' });
  assert.ok(init.ok, init.error);
  await send({ type: 'select', mode: 'intro', index: 1 });
  let answer = await send({ type: 'answer' });
  assert.ok(answer.result.state.review['intro:intro-02']);
  const command = answer.result.output.split('\n')[0];
  let right = await send({ type: 'execute', line: command });
  assert.equal(right.result.completed, true);
  assert.ok(right.result.state.review['intro:intro-02']);
  const saved = await send({ type: 'export' });
  assert.ok(saved.result.state.review['intro:intro-02']);
  let retry = await send({ type: 'review', mode: 'intro', lessonId: 'intro-02' });
  assert.equal(retry.result.completed, false);
  answer = await send({ type: 'answer' });
  assert.ok(answer.result.state.review['intro:intro-02']);
  right = await send({ type: 'execute', line: command });
  assert.ok(right.result.state.review['intro:intro-02']);
  retry = await send({ type: 'review', mode: 'intro', lessonId: 'intro-02' });
  right = await send({ type: 'execute', line: command });
  assert.equal(right.result.completed, true);
  assert.equal(right.result.state.review['intro:intro-02'], undefined);
});


test('worker: compound commands and equivalent results complete lessons', { skip, timeout: 300000 }, async () => {
  const send = startWorker();
  assert.ok((await send({ type: 'init' })).ok);
  for (const [mode, index, line, completed] of [
    ['intro', 7, 'mkdir practice && ls', true],
    ['intro', 4, 'false && cat welcome.txt', false],
    ['intro', 4, 'ls; cat < welcome.txt; pwd', true],
    ['advanced', 8, 'sort -u names.txt', true],
    ['advanced', 8, 'sort names.txt', false],
  ]) {
    await send({ type: 'select', mode, index });
    await send({ type: 'reset' });
    const result = await send({ type: 'execute', line });
    assert.ok(result.ok, result.error);
    assert.equal(result.result.completed, completed, `${mode} ${index}: ${result.result.output}`);
  }
});


test('worker: behavior-equivalent script source is judged safely in Pyodide', { skip, timeout: 300000 }, async () => {
  const send = startWorker();
  const init = await send({ type: 'init' });
  assert.ok(init.ok, init.error);
  const expert = init.result.catalog.modes.find((mode) => mode.id === 'expert');
  const index = expert.lessons.findIndex((lesson) => lesson.id === 'ex-scripting-01');
  assert.ok(index >= 0);
  await send({ type: 'select', mode: 'expert', index });
  let result = await send({ type: 'execute', line: "printf '%s\\n' '#!/bin/bash' 'echo ready' > hello.sh" });
  assert.ok(result.ok, result.error);
  assert.equal(result.result.completed, true, result.result.output);
  await send({ type: 'reset' });
  result = await send({ type: 'execute', line: "printf '%s\\n' '#!/bin/bash' 'echo wrong' > hello.sh" });
  assert.ok(result.ok, result.error);
  assert.equal(result.result.completed, false);
});


test('worker: observations accept broader listings and equivalent paths after cd', { skip, timeout: 300000 }, async () => {
  const send = startWorker();
  const init = await send({ type: 'init' });
  assert.ok(init.ok, init.error);
  for (const [mode, id, line, completed] of [
    ['basic', 'basic-17', 'ls -l', true],
    ['basic', 'basic-17', 'ls -l welcome.txt', false],
    ['basic', 'basic-17', 'ls', false],
    ['basic', 'basic-19', 'cd notes; ls', true],
    ['basic', 'basic-19', 'cd notes && ls -al', true],
    ['basic', 'basic-19', 'ls', false],
    ['advanced', 'adv-38', 'cd logs; rm old-*.log', true],
    ['expert', 'ex-users-06', 'w | cat', true],
    ['expert', 'ex-services-34', 'cat badcron | crontab -', true],
  ]) {
    const index = init.result.catalog.modes.find((item) => item.id === mode).lessons.findIndex((lesson) => lesson.id === id);
    assert.ok(index >= 0, id);
    assert.ok((await send({ type: 'select', mode, index })).ok);
    await send({ type: 'reset' });
    const response = await send({ type: 'execute', line });
    assert.ok(response.ok, response.error);
    assert.equal(response.result.completed, completed, `${id}: ${response.result.output}`);
  }
});
