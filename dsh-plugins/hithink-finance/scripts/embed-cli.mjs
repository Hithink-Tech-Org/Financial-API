import assert from 'node:assert/strict';
import { cp, mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const cliName = '@hithink-tech/hithink-finance-cli';
const plugin = JSON.parse(await readFile(new URL('../package.json', import.meta.url), 'utf8'));
const manifest = createRequire(import.meta.url).resolve(`${cliName}/package.json`);
const source = dirname(manifest);
const cli = JSON.parse(await readFile(manifest, 'utf8'));
assert.equal(cli.name, cliName);
assert.equal(cli.version, plugin.devDependencies[cliName], 'Install the exact CLI version before building.');
assert.deepEqual(plugin.dependencies, cli.dependencies, 'Align plugin runtime dependencies with the pinned CLI.');
assert.equal(cli.bin['hithink-finance'], './dist/cli/main.js');

// Copy runtime resources only. Native packages are resolved on the target platform.
const target = fileURLToPath(new URL('../dist/cli/', import.meta.url));
await rm(target, { recursive: true, force: true });
await mkdir(target, { recursive: true });
for (const name of ['dist', 'schemas', 'migrations', 'skills', 'LICENSE']) {
  await cp(join(source, name), join(target, name), {
    recursive: true,
    filter: file => !file.endsWith('.d.ts'),
  });
}
const { name, version, type, bin, bugs, license } = cli;
await writeFile(join(target, 'package.json'), JSON.stringify({ name, version, type, bin, bugs, license }, null, 2) + '\n');
