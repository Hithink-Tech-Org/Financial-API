import { describe, expect, test } from 'vitest';
import { resolveFuyaoBaseUrl } from '../../src/application/config.js';

describe('fuyao base URL policy', () => {
  test('defaults to the production origin', () => {
    expect(resolveFuyaoBaseUrl({})).toBe('https://fuyao.aicubes.cn');
    expect(resolveFuyaoBaseUrl({ HITHINK_FINANCE_FUYAO_BASE_URL: '  ' })).toBe(
      'https://fuyao.aicubes.cn',
    );
    expect(resolveFuyaoBaseUrl({ HITHINK_FINANCE_FUYAO_BASE_URL: 'https://fuyao.aicubes.cn/' })).toBe(
      'https://fuyao.aicubes.cn',
    );
  });

  test.each([
    'http://127.0.0.1:8000',
    'http://localhost:8000',
    'https://127.0.0.1:8443',
    'http://[::1]:8000',
  ])('allows loopback endpoints for local development: %s', (baseUrl) => {
    expect(resolveFuyaoBaseUrl({ HITHINK_FINANCE_FUYAO_BASE_URL: baseUrl })).toBe(
      baseUrl.replace(/\/+$/u, ''),
    );
  });

  test('requires explicit opt-in for a custom https origin', () => {
    expect(() =>
      resolveFuyaoBaseUrl({ HITHINK_FINANCE_FUYAO_BASE_URL: 'https://staging.example.test' }),
    ).toThrowError(/CONFIG_UNTRUSTED_ENDPOINT/);
    expect(
      resolveFuyaoBaseUrl({
        HITHINK_FINANCE_FUYAO_BASE_URL: 'https://staging.example.test',
        HITHINK_FINANCE_ALLOW_CUSTOM_ENDPOINT: '1',
      }),
    ).toBe('https://staging.example.test');
  });

  test.each([
    'not-a-url',
    'http://evil.example.test',
    'https://user:pass@fuyao.aicubes.cn',
    'https://fuyao.aicubes.cn/api?x=1',
    'https://fuyao.aicubes.cn/#fragment',
  ])('rejects unsafe endpoint value: %s', (baseUrl) => {
    expect(() =>
      resolveFuyaoBaseUrl({
        HITHINK_FINANCE_FUYAO_BASE_URL: baseUrl,
        HITHINK_FINANCE_ALLOW_CUSTOM_ENDPOINT: '1',
      }),
    ).toThrowError(/CONFIG_INVALID_ENDPOINT/);
  });
});
