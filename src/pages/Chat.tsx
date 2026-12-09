// Chatbot eksperimen [EXP-AI]: tanya-jawab lewat backend /api/chat (penyedia AI dipanggil di server).
// Satu tugas di layar ini: bertanya. Percakapan hanya ada di memori halaman (tidak disimpan, tidak dicatat).
// Butuh internet; fitur belajar lain tetap offline. Alur bimbingan RMT menyusul setelah ringkasan dosen tersedia.

import { useEffect, useRef, useState, type FormEvent } from 'react';
import PageHeader from '../components/PageHeader';
import {
  CHAT_ERRORS,
  MAX_CHAT_CHARS,
  chatConfig,
  chatServerConfigured,
  sendChat,
  validateQuestion,
  warmUp,
  type ChatMessage,
} from '../lib/chat';
import '../styles/chat.css';

function useOnline(): boolean {
  const [online, setOnline] = useState(() => (typeof navigator === 'undefined' ? true : navigator.onLine));
  useEffect(() => {
    const on = () => setOnline(true);
    const off = () => setOnline(false);
    window.addEventListener('online', on);
    window.addEventListener('offline', off);
    return () => {
      window.removeEventListener('online', on);
      window.removeEventListener('offline', off);
    };
  }, []);
  return online;
}

export default function Chat() {
  const online = useOnline();
  const [, recheck] = useState(0);
  // Dibaca ulang setiap render (bukan sekali saat halaman dibuka), agar kunci kelas
  // yang baru disimpan di Area guru langsung terpakai.
  const cfg = chatConfig();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const abortRef = useRef<AbortController | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  // Kunci kelas bisa diubah dari tab lain atau saat aplikasi di latar: baca ulang saat kembali ke halaman.
  useEffect(() => {
    const again = () => recheck((n) => n + 1);
    window.addEventListener('storage', again);
    window.addEventListener('focus', again);
    return () => {
      window.removeEventListener('storage', again);
      window.removeEventListener('focus', again);
    };
  }, []);

  // Bangunkan server hosting (bisa "tidur") begitu halaman dibuka, sebelum siswa selesai mengetik.
  const apiUrl = cfg?.apiUrl;
  useEffect(() => {
    if (apiUrl && online) void warmUp(apiUrl);
  }, [apiUrl, online]);

  // Bila jawaban lama (server baru bangun), beri tahu alasannya.
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    if (!loading) return setSlow(false);
    const t = setTimeout(() => setSlow(true), 8000);
    return () => clearTimeout(t);
  }, [loading]);

  // Batalkan permintaan yang masih berjalan saat halaman ditutup.
  useEffect(() => () => abortRef.current?.abort(), []);

  // Tampilkan pesan terbaru tanpa animasi gulir.
  useEffect(() => {
    endRef.current?.scrollIntoView({ block: 'end' });
  }, [messages, loading]);

  if (!chatServerConfigured() || !cfg) {
    return (
      <main className="chat-page">
        <PageHeader title="Tanya Chatbot" />
        <section className="card">
          <p>{chatServerConfigured() ? 'Kunci kelas belum diisi.' : 'Chatbot belum tersedia di versi ini.'}</p>
          <p className="muted">
            {chatServerConfigured()
              ? 'Minta guru mengisi kunci kelas di menu ⋮ → Area guru → Server.'
              : 'Materi, latihan, dan simulasi tetap bisa kamu pakai.'}
          </p>
        </section>
      </main>
    );
  }
  const config = cfg;

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (loading) return;
    if (!online) {
      setError(CHAT_ERRORS.offline);
      return;
    }
    const problem = validateQuestion(draft);
    if (problem) {
      setError(problem);
      return;
    }

    const question: ChatMessage = { role: 'user', content: draft.trim() };
    const next = [...messages, question];
    setMessages(next);
    setDraft('');
    setError('');
    setLoading(true);

    const controller = new AbortController();
    abortRef.current = controller;
    const result = await sendChat(next, config, { signal: controller.signal });
    if (controller.signal.aborted) return; // halaman sudah ditutup
    abortRef.current = null;
    setLoading(false);

    if (result.ok) {
      setMessages([...next, { role: 'assistant', content: result.reply }]);
    } else {
      // Pertanyaan dikembalikan ke kotak isian agar bisa dikirim ulang.
      setMessages(messages);
      setDraft(question.content);
      setError(result.error);
    }
  }

  const remaining = MAX_CHAT_CHARS - draft.length;

  return (
    <main className="chat-page">
      <PageHeader title="Tanya Chatbot" />
      <p className="muted chat-note">Uji coba. Jawaban bisa keliru. Jangan tulis nama atau data pribadi.</p>

      <div className="chat-log" role="log" aria-live="polite" aria-label="Percakapan">
        {messages.length === 0 && !loading && (
          <p className="muted chat-empty">Tulis pertanyaanmu tentang peluang. Contoh: “Apa itu titik sampel?”</p>
        )}
        {messages.map((m, i) => (
          <div key={i} className={m.role === 'user' ? 'chat-msg is-user' : 'chat-msg is-bot'}>
            <span className="chat-who">{m.role === 'user' ? 'Kamu' : 'Chatbot'}</span>
            <p className="chat-text">{m.content}</p>
          </div>
        ))}
        {loading && (
          <p className="muted chat-loading" role="status">
            {slow ? 'Server sedang bersiap. Tunggu sebentar, ya…' : 'Chatbot sedang menulis jawaban…'}
          </p>
        )}
        <div ref={endRef} />
      </div>

      {error && (
        <div className="feedback is-check" role="alert">
          <strong>Perlu dicek</strong>
          <p>{error}</p>
        </div>
      )}

      <form className="chat-form" onSubmit={submit}>
        <label htmlFor="chat-input" className="sr-only">
          Pertanyaanmu
        </label>
        <textarea
          id="chat-input"
          className="chat-input"
          rows={2}
          maxLength={MAX_CHAT_CHARS}
          placeholder="Tulis pertanyaanmu…"
          value={draft}
          disabled={loading}
          onChange={(e) => {
            setDraft(e.target.value);
            if (error) setError('');
          }}
          onKeyDown={(e) => {
            // Enter mengirim (di keyboard fisik); Shift+Enter membuat baris baru.
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              e.currentTarget.form?.requestSubmit();
            }
          }}
        />
        <div className="chat-actions">
          <span className="muted" aria-live="polite">
            {remaining < 100 ? `Sisa ${remaining} huruf` : ''}
          </span>
          <button type="submit" className="btn-primary chat-send" disabled={loading || !draft.trim() || !online}>
            {loading ? 'Menunggu…' : 'Kirim'}
          </button>
        </div>
        {!online && <p className="muted">Kamu sedang offline. Chatbot butuh internet.</p>}
      </form>
    </main>
  );
}
