import { describe, expect, it, vi } from 'vitest';
import {
  CHAT_ERRORS,
  MAX_CHAT_CHARS,
  MAX_CHAT_MESSAGES,
  errorForStatus,
  historyForRequest,
  sendChat,
  validateQuestion,
  warmUp,
  type ChatMessage,
} from './chat';

const cfg = (fetchFn: typeof fetch) => ({ apiUrl: 'http://api.test/api', classKey: 'kunci-8a', fetchFn });
const ask: ChatMessage[] = [{ role: 'user', content: 'Apa itu ruang sampel?' }];

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

describe('validateQuestion', () => {
  it('menolak isian kosong atau hanya spasi', () => {
    expect(validateQuestion('')).not.toBeNull();
    expect(validateQuestion('   ')).not.toBeNull();
  });
  it('menolak isian lebih dari batas', () => {
    expect(validateQuestion('a'.repeat(MAX_CHAT_CHARS))).toBeNull();
    expect(validateQuestion('a'.repeat(MAX_CHAT_CHARS + 1))).not.toBeNull();
  });
});

describe('historyForRequest', () => {
  it('hanya mengirim pesan terakhir sesuai batas backend', () => {
    const many: ChatMessage[] = Array.from({ length: 25 }, (_, i) => ({
      role: i % 2 === 0 ? 'user' : 'assistant',
      content: `pesan ${i}`,
    }));
    const h = historyForRequest(many);
    expect(h.length).toBeLessThanOrEqual(MAX_CHAT_MESSAGES);
    expect(h[0].role).toBe('user');
    expect(h.at(-1)).toEqual({ role: 'user', content: 'pesan 24' });
  });
  it('membuang field tambahan', () => {
    const withExtra = [{ role: 'user', content: 'hai', id: 'x' }] as unknown as ChatMessage[];
    expect(historyForRequest(withExtra)).toEqual([{ role: 'user', content: 'hai' }]);
  });
});

describe('errorForStatus', () => {
  it.each([
    [401, CHAT_ERRORS.classKey],
    [422, CHAT_ERRORS.invalid],
    [429, CHAT_ERRORS.busy],
    [503, CHAT_ERRORS.notReady],
    [504, CHAT_ERRORS.timeout],
    [502, CHAT_ERRORS.server],
    [500, CHAT_ERRORS.server],
  ])('status %i → pesan yang sesuai', (status, msg) => {
    expect(errorForStatus(status)).toBe(msg);
  });
});

describe('warmUp', () => {
  it('memanggil /health tanpa kunci kelas', async () => {
    const fetchFn = vi.fn(async () => jsonResponse(200, { status: 'ok' }));
    expect(await warmUp('http://api.test/api', fetchFn as unknown as typeof fetch)).toBe(true);
    const [url, init] = fetchFn.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('http://api.test/api/health');
    expect(init.headers).toBeUndefined();
  });

  it('gagal jaringan → false, tidak melempar', async () => {
    const fetchFn = vi.fn(async () => {
      throw new TypeError('Failed to fetch');
    });
    expect(await warmUp('http://api.test/api', fetchFn as unknown as typeof fetch)).toBe(false);
  });
});

describe('sendChat', () => {
  it('mengirim ke /chat dengan X-Class-Key dan tanpa data siswa', async () => {
    const fetchFn = vi.fn(async () => jsonResponse(200, { reply: '  Coba daftar semua hasilnya.  ', model: 'm' }));
    const r = await sendChat(ask, cfg(fetchFn as unknown as typeof fetch));

    expect(r).toEqual({ ok: true, reply: 'Coba daftar semua hasilnya.' });
    const [url, init] = fetchFn.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('http://api.test/api/chat');
    expect(init.method).toBe('POST');
    expect((init.headers as Record<string, string>)['X-Class-Key']).toBe('kunci-8a');
    expect(JSON.parse(init.body as string)).toEqual({ messages: ask });
    // Tidak ada key penyedia AI atau header Authorization dari frontend
    expect(init.headers).not.toHaveProperty('Authorization');
  });

  it('galat HTTP diubah menjadi pesan untuk siswa', async () => {
    const fetchFn = vi.fn(async () => jsonResponse(401, { detail: 'Kunci kelas salah' }));
    expect(await sendChat(ask, cfg(fetchFn as unknown as typeof fetch))).toEqual({
      ok: false,
      error: CHAT_ERRORS.classKey,
    });
  });

  it('balasan rusak atau kosong → galat server', async () => {
    for (const body of [{}, { reply: '' }, { reply: 5 }, null]) {
      const fetchFn = vi.fn(async () => jsonResponse(200, body));
      expect(await sendChat(ask, cfg(fetchFn as unknown as typeof fetch))).toEqual({
        ok: false,
        error: CHAT_ERRORS.server,
      });
    }
  });

  it('jaringan gagal → pesan jaringan, tidak melempar', async () => {
    const fetchFn = vi.fn(async () => {
      throw new TypeError('Failed to fetch');
    });
    expect(await sendChat(ask, cfg(fetchFn as unknown as typeof fetch))).toEqual({
      ok: false,
      error: CHAT_ERRORS.network,
    });
  });

  it('terlalu lama → dibatalkan dengan pesan timeout', async () => {
    const fetchFn = vi.fn(
      (_url: string, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')));
        }),
    );
    const r = await sendChat(ask, cfg(fetchFn as unknown as typeof fetch), { timeoutMs: 10 });
    expect(r).toEqual({ ok: false, error: CHAT_ERRORS.timeout });
  });
});
