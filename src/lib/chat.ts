// Chatbot eksperimen [EXP-AI]: klien untuk POST /api/chat (backend FastAPI → penyedia AI, saat ini Gemini).
// - Tidak ada API key penyedia AI di frontend. Frontend hanya mengirim X-Class-Key (kunci kelas dari guru,
//   disimpan di localStorage lewat Area guru), sama seperti sinkronisasi log.
// - Percakapan tidak disimpan dan tidak dicatat. Kode siswa dan kode kelas tidak dikirim.
// - Fitur belajar tidak bergantung pada modul ini. Tanpa VITE_API_URL, menu chatbot disembunyikan.
// - Prompt dan alur bimbingan ada di server. Penyesuaian RMT menunggu ringkasan dari dosen.

import { configFromEnv, type SyncConfig } from './sync';

/** Sama dengan batas di backend/app/schemas.py (MAX_CHAT_MESSAGES, MAX_CHAT_CHARS). */
export const MAX_CHAT_MESSAGES = 10;
export const MAX_CHAT_CHARS = 1000;

export type ChatRole = 'user' | 'assistant';

export interface ChatMessage {
  role: ChatRole;
  content: string;
}

export type ChatResult = { ok: true; reply: string } | { ok: false; error: string };

/** Pesan galat yang ditampilkan ke siswa: pendek, tidak menyalahkan, dan memberi alasan. */
export const CHAT_ERRORS = {
  offline: 'Kamu sedang offline. Chatbot butuh internet. Materi lain tetap bisa dipakai.',
  network: 'Server tidak bisa dihubungi. Periksa internet, lalu coba lagi.',
  classKey: 'Kunci kelas belum benar. Minta guru memeriksanya di Area guru.',
  invalid: 'Pertanyaan belum bisa dikirim. Coba tulis lebih singkat.',
  busy: 'Terlalu banyak pertanyaan sekaligus. Tunggu sebentar, lalu coba lagi.',
  notReady: 'Chatbot belum diatur di server. Beri tahu gurumu.',
  timeout: 'Jawaban terlalu lama. Coba kirim lagi.',
  server: 'Chatbot sedang bermasalah. Coba lagi nanti.',
} as const;

/** Server diatur pada build ini (VITE_API_URL)? Menentukan apakah menu chatbot ditampilkan. */
export function chatServerConfigured(): boolean {
  return !!(import.meta.env.VITE_API_URL ?? '').trim();
}

/** Konfigurasi lengkap (URL + kunci kelas). null → belum bisa dipakai. */
export function chatConfig(): SyncConfig | null {
  return configFromEnv();
}

/** Cek isian sebelum dikirim. Mengembalikan pesan galat, atau null bila boleh dikirim. */
export function validateQuestion(text: string): string | null {
  if (!text.trim()) return 'Tulis pertanyaanmu dulu.';
  if (text.length > MAX_CHAT_CHARS) return `Pertanyaan terlalu panjang. Maksimal ${MAX_CHAT_CHARS} huruf.`;
  return null;
}

/**
 * Riwayat yang dikirim ke server: hanya N pesan terakhir (batas backend).
 * Pesan pertama dibuang bila dari asisten, agar konteks dimulai dari pertanyaan siswa.
 */
export function historyForRequest(messages: readonly ChatMessage[]): ChatMessage[] {
  const recent = messages.slice(-MAX_CHAT_MESSAGES).map(({ role, content }) => ({ role, content }));
  while (recent.length > 1 && recent[0].role === 'assistant') recent.shift();
  return recent;
}

export function errorForStatus(status: number): string {
  if (status === 401) return CHAT_ERRORS.classKey;
  if (status === 422) return CHAT_ERRORS.invalid;
  if (status === 429) return CHAT_ERRORS.busy;
  if (status === 503) return CHAT_ERRORS.notReady;
  if (status === 504) return CHAT_ERRORS.timeout;
  return CHAT_ERRORS.server;
}

/**
 * Batas waktu di sisi HP. Lebih lama dari timeout backend (20 detik), dan memberi ruang
 * bagi server hosting gratis yang sedang "tidur" untuk bangun (bisa ±1 menit).
 */
export const CLIENT_TIMEOUT_MS = 75_000;

/**
 * Bangunkan server lebih awal (GET /health) saat halaman chatbot dibuka, agar pertanyaan
 * pertama tidak menunggu lama. Tanpa kunci kelas, tanpa data siswa. Tidak pernah melempar error.
 */
export async function warmUp(apiUrl: string, fetchFn: typeof fetch = globalThis.fetch): Promise<boolean> {
  try {
    const res = await fetchFn(`${apiUrl}/health`, { method: 'GET' });
    return res.ok;
  } catch {
    return false;
  }
}

/** Kirim percakapan ke /api/chat. Tidak pernah melempar error; galat dikembalikan sebagai pesan siap tampil. */
export async function sendChat(
  messages: readonly ChatMessage[],
  cfg: SyncConfig,
  opts: { signal?: AbortSignal; timeoutMs?: number } = {},
): Promise<ChatResult> {
  const doFetch = cfg.fetchFn ?? globalThis.fetch;
  const controller = new AbortController();
  const onAbort = () => controller.abort();
  opts.signal?.addEventListener('abort', onAbort);
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, opts.timeoutMs ?? CLIENT_TIMEOUT_MS);

  try {
    const res = await doFetch(`${cfg.apiUrl}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Class-Key': cfg.classKey },
      body: JSON.stringify({ messages: historyForRequest(messages) }),
      signal: controller.signal,
    });
    if (!res.ok) return { ok: false, error: errorForStatus(res.status) };
    const body: unknown = await res.json();
    const reply = (body as { reply?: unknown } | null)?.reply;
    if (typeof reply !== 'string' || !reply.trim()) return { ok: false, error: CHAT_ERRORS.server };
    return { ok: true, reply: reply.trim() };
  } catch {
    return { ok: false, error: timedOut ? CHAT_ERRORS.timeout : CHAT_ERRORS.network };
  } finally {
    clearTimeout(timer);
    opts.signal?.removeEventListener('abort', onAbort);
  }
}
