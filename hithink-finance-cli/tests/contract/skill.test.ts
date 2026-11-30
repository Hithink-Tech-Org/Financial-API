import { readFile, readdir } from 'node:fs/promises';
import path from 'node:path';
import { expect, test } from 'vitest';

async function bundledFiles(): Promise<string[]> {
  const manifest = JSON.parse(await readFile('skills/manifest.json', 'utf8')) as {
    files: Record<string, string>;
  };
  return Object.keys(manifest.files);
}

test('registerable Skill entries match the installed manifest and share usable metadata', async () => {
  const files = await bundledFiles();
  const names = files
    .filter((file) => file.endsWith('/SKILL.md'))
    .map(path.posix.dirname)
    .sort();
  const directories = (await readdir('skills', { withFileTypes: true }))
    .filter((entry) => entry.isDirectory())
    .map(({ name }) => name)
    .sort();
  expect(names).toContain('hithink-finance-shared');
  expect(directories).toEqual(names);

  const shared = await readFile('skills/hithink-finance-shared/SKILL.md', 'utf8');
  const descriptions: string[] = [];
  for (const name of names) {
    const text = await readFile(path.join('skills', name, 'SKILL.md'), 'utf8');
    const metadata = text.match(/^---\r?\n([\s\S]+?)\r?\n---(?:\r?\n|$)/u)?.[1] ?? '';
    expect(metadata.match(/^name:\s*(.+)$/mu)?.[1], name).toBe(name);
    const description = metadata.match(/^description:\s*(.+)$/mu)?.[1]?.trim();
    expect(description, name).toBeTruthy();
    descriptions.push(description!);
    if (name !== 'hithink-finance-shared') {
      expect(shared).toContain(`../${name}/SKILL.md`);
    }
  }
  expect(new Set(descriptions).size).toBe(names.length);
});

test('every advertised remote capability has a reference in the installed Skill manifest', async () => {
  const files = await bundledFiles();
  const catalog = JSON.parse(await readFile('schemas/capabilities.json', 'utf8')) as {
    capabilities: Array<{ id: string; source: string }>;
  };
  const remote = catalog.capabilities.filter((item) => item.source === 'remote');
  expect(remote.length).toBeGreaterThan(0);
  for (const { id } of remote) {
    expect(
      files.some((file) => file.endsWith(`/references/${id.replaceAll('.', '-')}.md`)),
      id,
    ).toBe(true);
  }
});
