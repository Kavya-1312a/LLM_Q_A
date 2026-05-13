import { useEffect, useMemo, useState } from "react";
import { FileText, Loader2, LogOut, Send, Trash2, UploadCloud } from "lucide-react";

import { askQuestion, deleteDocument, getDocuments, uploadFile } from "./api";
import Auth from "./Auth";
import { supabase } from "./supabaseClient";

function App() {
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);

  const [selectedFile, setSelectedFile] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [activeDocumentId, setActiveDocumentId] = useState("");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState([]);
  const [status, setStatus] = useState("");
  const [isUploading, setIsUploading] = useState(false);
  const [isAsking, setIsAsking] = useState(false);

  const activeDocument = useMemo(
    () => documents.find((document) => document.id === activeDocumentId),
    [documents, activeDocumentId]
  );

  useEffect(() => {
    async function loadUser() {
      const {
        data: { user },
      } = await supabase.auth.getUser();

      setUser(user);
      setAuthLoading(false);
    }

    loadUser();

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, session) => {
      setUser(session?.user || null);
      setAuthLoading(false);
    });

    return () => {
      subscription.unsubscribe();
    };
  }, []);

  async function refreshDocuments(currentUserId = user?.id) {
    if (!currentUserId) return;

    const data = await getDocuments(currentUserId);
    setDocuments(data);

    if (!activeDocumentId && data.length > 0) {
      setActiveDocumentId(data[0].id);
    }
  }

  useEffect(() => {
    if (!user?.id) return;

    refreshDocuments(user.id).catch(() => {
      setStatus("Backend is not reachable. Start FastAPI on port 8000.");
    });
  }, [user?.id]);

  async function handleUpload() {
    if (!selectedFile || !user?.id) return;

    setIsUploading(true);
    setStatus("Uploading and indexing file...");
    setAnswer("");
    setSources([]);

    try {
      const uploaded = await uploadFile({
        file: selectedFile,
        userId: user.id,
      });

      await refreshDocuments(user.id);
      setActiveDocumentId(uploaded.document_id);
      setSelectedFile(null);
      setStatus(`Indexed ${uploaded.chunks_created} chunks using ${uploaded.mode} storage.`);
    } catch (error) {
      setStatus(error.response?.data?.detail || "Upload failed.");
    } finally {
      setIsUploading(false);
    }
  }

  async function handleAsk() {
    if (!activeDocumentId || !question.trim() || !user?.id) return;

    setIsAsking(true);
    setStatus("Searching PDF and asking the model...");
    setAnswer("");
    setSources([]);

    try {
      const result = await askQuestion({
        documentId: activeDocumentId,
        question,
        userId: user.id,
      });

      setAnswer(result.answer);
      setSources(result.sources || []);
      setStatus("");
    } catch (error) {
      setStatus(error.response?.data?.detail || "Question failed.");
    } finally {
      setIsAsking(false);
    }
  }

  async function handleDelete(documentId) {
    if (!user?.id) return;

    await deleteDocument({ documentId, userId: user.id });

    setDocuments((current) => current.filter((document) => document.id !== documentId));

    if (activeDocumentId === documentId) {
      setActiveDocumentId("");
      setAnswer("");
      setSources([]);
    }
  }

  async function handleSignOut() {
    await supabase.auth.signOut();

    setUser(null);
    setDocuments([]);
    setActiveDocumentId("");
    setSelectedFile(null);
    setQuestion("");
    setAnswer("");
    setSources([]);
    setStatus("");
  }

  if (authLoading) {
    return (
      <main className="app-shell">
        <section className="chat-panel">
          <p className="status">Loading...</p>
        </section>
      </main>
    );
  }

  if (!user) {
    return <Auth />;
  }

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div>
          <p className="eyebrow">PDF RAG</p>
          <h1>Document Chat</h1>
        </div>

        <div>
          <p className="eyebrow">Signed in</p>
          <p>{user.email}</p>
        </div>

        <button className="primary-button" onClick={handleSignOut}>
          <LogOut size={18} />
          Sign out
        </button>

        <label className="upload-zone">
          <UploadCloud size={28} />
          <span>{selectedFile ? selectedFile.name : "Choose file"}</span>
          <small>PDF, image, CSV, Excel, Word, TXT, Markdown, or JSON</small>
          <input
            type="file"
            accept=".pdf,.png,.jpg,.jpeg,.webp,.txt,.md,.csv,.xlsx,.xls,.docx,.json"
            onChange={(event) => setSelectedFile(event.target.files?.[0] || null)}
          />
        </label>

        <button className="primary-button" disabled={!selectedFile || isUploading} onClick={handleUpload}>
          {isUploading ? <Loader2 className="spin" size={18} /> : <UploadCloud size={18} />}
          Upload
        </button>

        <section className="document-list" aria-label="Uploaded documents">
          {documents.map((document) => (
            <button
              className={`document-item ${document.id === activeDocumentId ? "active" : ""}`}
              key={document.id}
              onClick={() => setActiveDocumentId(document.id)}
            >
              <FileText size={18} />
              <span>{document.file_name}</span>
              <Trash2
                className="delete-icon"
                size={16}
                title="Delete document"
                aria-label="Delete document"
                onClick={(event) => {
                  event.stopPropagation();
                  handleDelete(document.id);
                }}
              />
            </button>
          ))}
        </section>
      </aside>

      <section className="chat-panel">
        <header className="chat-header">
          <div>
            <p className="eyebrow">Active document</p>
            <h2>{activeDocument?.file_name || "Upload a file to start"}</h2>
          </div>
        </header>

        <div className="answer-panel">
          {answer ? (
            <>
              <p>{answer}</p>
              {sources.length > 0 && <small>Sources: {sources.join(", ")}</small>}
            </>
          ) : (
            <p className="empty-state">Ask a question after uploading and selecting a file.</p>
          )}
        </div>

        {status && <p className="status">{status}</p>}

        <div className="question-row">
          <input
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") handleAsk();
            }}
            placeholder="Ask something from the selected file"
          />
          <button
            disabled={!activeDocumentId || !question.trim() || isAsking}
            onClick={handleAsk}
            aria-label="Send question"
            title="Send question"
          >
            {isAsking ? <Loader2 className="spin" size={18} /> : <Send size={18} />}
          </button>
        </div>
      </section>
    </main>
  );
}

export default App;
